"""Client HTTP du backend Django REST Framework."""
from __future__ import annotations

import os

import requests
import streamlit as st

API_URL = os.getenv("OGT_API_URL", "http://127.0.0.1:8080").rstrip("/")


class ApiError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.message, self.status = message, status


def _flatten(data) -> str:
    """Transforme une erreur DRF ({'champ': ['msg']} / {'detail': ...}) en phrase lisible."""
    if isinstance(data, dict):
        if "detail" in data and len(data) == 1:
            return _flatten(data["detail"])
        parts = []
        for key, value in data.items():
            msg = _flatten(value)
            parts.append(msg if key in ("detail", "non_field_errors") else f"{key} : {msg}")
        return " · ".join(parts)
    if isinstance(data, list):
        return " ".join(_flatten(v) for v in data if not isinstance(v, dict) or v)
    return str(data)


def _request(method: str, path: str, timeout: float = 60, **kwargs):
    try:
        response = requests.request(method, f"{API_URL}{path}", timeout=timeout, **kwargs)
    except requests.ConnectionError:
        raise ApiError(f"Le backend est injoignable ({API_URL}). Vérifiez que le serveur Django est démarré.")
    except requests.Timeout:
        raise ApiError("Le backend a mis trop de temps à répondre. Réessayez dans un instant.")
    except requests.RequestException as exc:      # connexion coupée en cours de réponse, etc.
        raise ApiError(f"La communication avec le backend a échoué ({type(exc).__name__}). Réessayez.")
    if response.status_code >= 400:
        try:
            message = _flatten(response.json())
        except ValueError:
            message = f"Erreur HTTP {response.status_code} sur {path}."
        raise ApiError(message, response.status_code)
    try:
        return response.json()
    except ValueError:
        raise ApiError(f"Réponse inattendue du backend sur {path} (pas du JSON).", response.status_code)


def _clean(fields: dict) -> dict:
    return {k: v for k, v in fields.items() if v not in (None, "")}


# ---------------------------------------------------------------------- #
# Système
# ---------------------------------------------------------------------- #
@st.cache_data(ttl=15, show_spinner=False)
def health() -> dict:
    return _request("GET", "/api/health/", timeout=10)


# ---------------------------------------------------------------------- #
# RiceScan
# ---------------------------------------------------------------------- #
@st.cache_data(ttl=600, show_spinner=False)
def rice_models() -> dict:
    return _request("GET", "/api/rice/models/")


@st.cache_data(ttl=3600, show_spinner=False)
def varieties() -> list[dict]:
    return _request("GET", "/api/rice/varieties/")


@st.cache_data(ttl=20, show_spinner=False)
def rice_stats() -> dict:
    return _request("GET", "/api/rice/stats/")


@st.cache_data(ttl=20, show_spinner=False)
def inspections(**params) -> dict:
    return _request("GET", "/api/rice/inspections/", params=_clean(params))


@st.cache_data(ttl=60, show_spinner=False)
def inspection(inspection_id: str) -> dict:
    return _request("GET", f"/api/rice/inspections/{inspection_id}/")


def _upload(f) -> tuple:
    return (f.name, f.getvalue(), f.type or "application/octet-stream")


def predict_single(image, **fields) -> dict:
    data = _clean({**fields, "explain": "true" if fields.get("explain") else "false"})
    result = _request("POST", "/api/rice/predict/", timeout=120, files={"image": _upload(image)}, data=data)
    _invalidate_history()
    return result


def predict_batch(images, archive, **fields) -> dict:
    files = [("images", _upload(f)) for f in images or []]
    if archive is not None:
        files.append(("archive", _upload(archive)))
    result = _request("POST", "/api/rice/predict/batch/", timeout=900, files=files, data=_clean(fields))
    _invalidate_history()
    return result


def _invalidate_history():
    rice_stats.clear()
    inspections.clear()


# ---------------------------------------------------------------------- #
# Market Desk
# ---------------------------------------------------------------------- #
@st.cache_data(ttl=300, show_spinner=False)
def nvda_forecast(history_days: int = 120) -> dict:
    return _request("GET", "/api/trading/nvda/forecast/", timeout=300, params={"history_days": history_days})


def nvda_refresh_actuals(history_days: int = 120) -> dict:
    """Retélécharge les derniers cours réels (Yahoo Finance, sans cache) pour la comparaison prévu / réalisé."""
    result = _request("POST", "/api/trading/nvda/actuals/refresh/", timeout=300,
                      params={"history_days": history_days})
    nvda_forecast.clear()
    nvda_cycles.clear()
    return result


def nvda_refresh(history_days: int = 120) -> dict:
    result = _request("POST", "/api/trading/nvda/forecast/refresh/", timeout=300,
                      params={"history_days": history_days})
    nvda_forecast.clear()
    nvda_cycles.clear()
    return result


@st.cache_data(ttl=120, show_spinner=False)
def nvda_cycles(**params) -> dict:
    return _request("GET", "/api/trading/nvda/cycles/", params=_clean(params))

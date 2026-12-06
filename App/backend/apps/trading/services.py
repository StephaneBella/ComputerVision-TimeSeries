"""
Cycle de prévision glissant du Market Desk.

  1. On émet une prévision des 20 prochains jours de bourse à partir des derniers cours réels.
  2. À chaque consultation, on compte les séances réelles écoulées depuis l'origine du cycle.
  3. Dès que les 20 séances sont connues : le cycle est clôturé (erreurs réalisées calculées),
     le contexte est rafraîchi depuis Yahoo Finance et une nouvelle prévision de 20 jours est émise.

Le renouvellement se fait « paresseusement » à la consultation de l'API, et peut aussi être
déclenché par une tâche planifiée (`python manage.py refresh_forecast`).
"""
from __future__ import annotations

import threading

import numpy as np
import pandas as pd
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import MarketDataUnavailable

from .forecaster import get_forecaster
from .market_data import fetch_adjusted_close, last_fetched_at
from .models import ForecastCycle

_cycle_lock = threading.Lock()

DISCLAIMER = ("Indication issue d'un modèle statistique, à usage interne du desk. "
              "Ne constitue pas un conseil en investissement.")


# ---------------------------------------------------------------------- #
# Outils
# ---------------------------------------------------------------------- #
def _sessions_after(series: pd.Series, origin_date) -> pd.Series:
    return series[series.index > pd.Timestamp(origin_date)]


def realized_prices(series: pd.Series, cycle: ForecastCycle) -> pd.Series:
    """Cours réels des séances couvertes par le cycle (au plus `horizon`)."""
    return _sessions_after(series, cycle.origin_date).iloc[:cycle.horizon]


def compute_metrics(predicted: list[float], actual: list[float], origin_price: float) -> dict | None:
    n = min(len(predicted), len(actual))
    if n == 0:
        return None
    pred, act = np.asarray(predicted[:n], float), np.asarray(actual[:n], float)
    err = pred - act
    rmse = float(np.sqrt(np.mean(err ** 2)))
    naive_rmse = float(np.sqrt(np.mean((origin_price - act) ** 2)))   # référence : prix figé à l'origine
    return {
        "n_realized": n,
        "rmse": round(rmse, 4),
        "mae": round(float(np.mean(np.abs(err))), 4),
        "mape_pct": round(float(np.mean(np.abs(err / act)) * 100), 4),
        "naive_rmse": round(naive_rmse, 4),
        "rrmse": round(rmse / naive_rmse, 4) if naive_rmse > 0 else None,
        "direction_correct": bool(np.sign(pred[-1] - origin_price) == np.sign(act[-1] - origin_price)),
    }


# ---------------------------------------------------------------------- #
# Cycle de vie
# ---------------------------------------------------------------------- #
def _close(cycle: ForecastCycle, series: pd.Series) -> None:
    actual = realized_prices(series, cycle)
    m = compute_metrics([p["price"] for p in cycle.predictions], actual.tolist(), cycle.origin_price) or {}
    cycle.status = ForecastCycle.Status.CLOSED
    cycle.closed_at = timezone.now()
    cycle.n_realized = m.get("n_realized", 0)
    cycle.realized_rmse = m.get("rmse")
    cycle.realized_mae = m.get("mae")
    cycle.realized_mape = m.get("mape_pct")
    cycle.naive_rmse = m.get("naive_rmse")
    cycle.realized_rrmse = m.get("rrmse")
    cycle.direction_correct = m.get("direction_correct")
    cycle.save()


def _context_until(series: pd.Series, origin) -> pd.Series:
    """Historique arrêté à la date d'origine demandée (dernière séance <= origin)."""
    context = series[series.index <= pd.Timestamp(origin)]
    if context.empty:
        raise MarketDataUnavailable(f"Aucune donnée de marché disponible au {origin} ou avant.")
    return context


def get_current_cycle(force: bool = False, trigger: str = ForecastCycle.Trigger.AUTO, origin=None,
                      fresh: bool = False):
    """
    Renvoie (cycle_actif, série_de_marché, renouvelé_maintenant).
    `force=True` clôture le cycle courant et en émet un nouveau même s'il n'a pas expiré.
    `fresh=True` ignore le cache et retélécharge les cours réels depuis Yahoo Finance (actualisation
    des valeurs réelles) ; la prévision en cours est conservée, sauf si ses 20 séances sont désormais écoulées.
    `origin` (date) : émet la prévision comme si l'on était à cette date ; les cours réels déjà connus
    après l'origine servent ensuite à la comparaison prévu / réalisé.
    Le tout premier cycle utilise TRADING["INITIAL_ORIGIN"] (fin de la période testée dans le notebook).
    """
    ticker = settings.TRADING["TICKER"]
    series = fetch_adjusted_close(ticker, use_cache=not (force or origin or fresh))

    with _cycle_lock:
        active = ForecastCycle.objects.filter(ticker=ticker, status=ForecastCycle.Status.ACTIVE).first()
        if active and not force and origin is None \
                and len(_sessions_after(series, active.origin_date)) < active.horizon:
            return active, series, False

        if active and not force and not fresh:
            # Cycle expiré : on rafraîchit le contexte (données fraîches) avant de reprévoir.
            series = fetch_adjusted_close(ticker, use_cache=False)

        if origin is None and not ForecastCycle.objects.filter(ticker=ticker).exists():
            origin = settings.TRADING.get("INITIAL_ORIGIN") or None
        context = _context_until(series, origin) if origin else series

        forecaster = get_forecaster()
        predictions = forecaster.forecast(context)         # calcul hors transaction (quelques secondes)

        with transaction.atomic():
            for cycle in ForecastCycle.objects.select_for_update().filter(
                    ticker=ticker, status=ForecastCycle.Status.ACTIVE):
                _close(cycle, series)
            new = ForecastCycle.objects.create(
                ticker=ticker,
                model_name=forecaster.model_name,
                lookback=forecaster.lookback,
                horizon=forecaster.horizon,
                origin_date=context.index[-1].date(),
                origin_price=round(float(context.iloc[-1]), 4),
                predictions=predictions,
                trigger=trigger,
            )
        return new, series, True


# ---------------------------------------------------------------------- #
# Réponse API
# ---------------------------------------------------------------------- #
def build_forecast_payload(cycle: ForecastCycle, series: pd.Series, history_days: int, refreshed: bool) -> dict:
    actual = realized_prices(series, cycle)
    rows = []
    for p in cycle.predictions:
        k = p["step"]
        row = {"step": k, "date": p["date"], "predicted_price": p["price"],
               "actual_date": None, "actual_price": None, "error": None, "error_pct": None}
        if k <= len(actual):
            a = float(actual.iloc[k - 1])
            row.update(actual_date=actual.index[k - 1].date().isoformat(), actual_price=round(a, 4),
                       error=round(p["price"] - a, 4), error_pct=round((p["price"] - a) / a * 100, 3))
        rows.append(row)

    last_date, last_price = series.index[-1], float(series.iloc[-1])
    prev_price = float(series.iloc[-2]) if len(series) > 1 else None
    prices = [p["price"] for p in cycle.predictions]
    target = cycle.predictions[-1]
    from_last = (target["price"] / last_price - 1) * 100
    band = settings.TRADING["NEUTRAL_BAND_PCT"]
    elapsed = len(actual)
    i_max, i_min = int(np.argmax(prices)), int(np.argmin(prices))

    return {
        "ticker": cycle.ticker,
        "model": get_forecaster().info(),
        "market": {
            "data_source": "Yahoo Finance — Adj Close (quotidien)",
            "last_close_date": last_date.date().isoformat(),
            "last_close_price": round(last_price, 4),
            "previous_close_price": round(prev_price, 4) if prev_price else None,
            "change_1d_pct": round((last_price / prev_price - 1) * 100, 3) if prev_price else None,
            "fetched_at": last_fetched_at(cycle.ticker),
        },
        "cycle": {
            "id": cycle.id,
            "status": cycle.status,
            "trigger": cycle.trigger,
            "created_at": cycle.created_at.isoformat(),
            "origin_date": cycle.origin_date.isoformat(),
            "origin_price": cycle.origin_price,
            "lookback": cycle.lookback,
            "horizon": cycle.horizon,
            "trading_days_elapsed": elapsed,
            "trading_days_remaining": max(cycle.horizon - elapsed, 0),
            "progress_pct": round(elapsed / cycle.horizon * 100, 1),
            "expected_refresh_after": target["date"],   # estimation (jours ouvrés, hors jours fériés US)
            "refreshed_now": refreshed,
        },
        "forecast": rows,
        "signal": {
            "target_date": target["date"],
            "target_price": target["price"],
            "expected_return_from_origin_pct": round((target["price"] / cycle.origin_price - 1) * 100, 3),
            "expected_return_from_last_close_pct": round(from_last, 3),
            "direction": "HAUSSE" if from_last > band else "BAISSE" if from_last < -band else "NEUTRE",
            "neutral_band_pct": band,
            "predicted_max": {"date": cycle.predictions[i_max]["date"], "price": prices[i_max]},
            "predicted_min": {"date": cycle.predictions[i_min]["date"], "price": prices[i_min]},
            "disclaimer": DISCLAIMER,
        },
        "realized_performance": compute_metrics(prices, actual.tolist(), cycle.origin_price),
        "history": [{"date": d.date().isoformat(), "price": round(float(v), 4)}
                    for d, v in series.iloc[-history_days:].items()],
    }

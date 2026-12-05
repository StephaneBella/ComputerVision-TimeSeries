"""
Chargement du modèle NeuralProphet entraîné dans `02_Preprocessing_Modeling_corrige.ipynb`
et prévision à H jours de bourse, à l'identique de `NPModel.forecast` du notebook.
"""
from __future__ import annotations

import contextlib
import functools
import json
import logging
import threading
from pathlib import Path

import numpy as np
import pandas as pd
from django.conf import settings

from apps.core.exceptions import ModelUnavailable

logger = logging.getLogger(__name__)


@contextlib.contextmanager
def _torch_load_full_pickle():
    """
    PyTorch >= 2.6 charge par défaut avec weights_only=True, ce qui bloque `neuralprophet.load`.
    Le fichier .np est un artefact produit en interne par l'équipe : on désactive l'option
    le temps du chargement uniquement (même correctif que dans le notebook).
    """
    import torch

    original = torch.load

    @functools.wraps(original)
    def patched(*args, **kwargs):
        kwargs["weights_only"] = False
        return original(*args, **kwargs)

    torch.load = patched
    try:
        yield
    finally:
        torch.load = original


class NeuralProphetForecaster:
    def __init__(self, models_dir: Path, model_file: str):
        self.models_dir = Path(models_dir)
        self.model_path = self.models_dir / model_file
        meta_path = self.models_dir / "meta.json"
        self.meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        self.model_name = self.meta.get("best_model", "NeuralProphet")
        self.lookback = int(self.meta.get("lookback", 20))
        self.horizon = int(self.meta.get("horizon", 20))
        self._model = None
        self._lock = threading.Lock()

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def _get_model(self):
        if self._model is None:
            if not self.model_path.exists():
                raise ModelUnavailable(f"Modèle de prévision introuvable : {self.model_path}")
            try:
                from neuralprophet import load, set_log_level

                set_log_level("ERROR")
                with _torch_load_full_pickle():
                    model = load(str(self.model_path))
                if hasattr(model, "restore_trainer"):     # requis par certaines versions après rechargement
                    try:
                        model.restore_trainer()
                    except Exception:
                        logger.debug("restore_trainer() non applicable", exc_info=True)
            except ModelUnavailable:
                raise
            except Exception as exc:
                logger.exception("Chargement NeuralProphet impossible")
                raise ModelUnavailable(f"Chargement du modèle NeuralProphet impossible : {exc}") from exc
            self._model = model
            logger.info("NeuralProphet chargé (lookback=%s, horizon=%s)", self.lookback, self.horizon)
        return self._model

    def forecast(self, series: pd.Series) -> list[dict]:
        """Prévision des `horizon` prochains jours de bourse à partir de la fin de `series`."""
        if len(series) < self.lookback + 1:
            raise ModelUnavailable(f"Historique insuffisant : {len(series)} points pour un lookback de {self.lookback}.")

        context = series.iloc[-(self.lookback + 20):]
        hist = pd.DataFrame({"ds": context.index, "y": context.values})
        with self._lock:                                   # NeuralProphet n'est pas thread-safe
            model = self._get_model()
            future = model.make_future_dataframe(hist, periods=self.horizon, n_historic_predictions=False)
            fc = model.predict(future).tail(self.horizon).reset_index(drop=True)

        # Sur la k-ième date future, yhat{k} est la prévision faite depuis la dernière date réelle.
        prices = np.array([fc[f"yhat{k}"].iloc[k - 1] for k in range(1, self.horizon + 1)], dtype=float)
        if not np.all(np.isfinite(prices)):
            raise ModelUnavailable("Le modèle a renvoyé des valeurs non numériques.")
        return [{"step": k, "date": pd.Timestamp(fc["ds"].iloc[k - 1]).date().isoformat(), "price": round(float(p), 4)}
                for k, p in enumerate(prices, start=1)]

    def info(self) -> dict:
        return {
            "name": self.model_name,
            "lookback": self.lookback,
            "horizon": self.horizon,
            "trained_until": self.meta.get("last_date"),
            "val_rRMSE": self.meta.get("val_rRMSE"),
            "test_rRMSE": self.meta.get("test_rRMSE"),
            "target": "Adj Close",
        }


_forecaster: NeuralProphetForecaster | None = None
_forecaster_lock = threading.Lock()


def get_forecaster() -> NeuralProphetForecaster:
    global _forecaster
    if _forecaster is None:
        with _forecaster_lock:
            if _forecaster is None:
                cfg = settings.TRADING
                _forecaster = NeuralProphetForecaster(cfg["MODELS_DIR"], cfg["MODEL_FILE"])
    return _forecaster


def forecaster_is_ready() -> bool:
    return _forecaster is not None and _forecaster.loaded

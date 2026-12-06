"""Récupération des cours depuis Yahoo Finance (même source et même colonne que le notebook : Adj Close)."""
from __future__ import annotations

import logging

import pandas as pd
from django.conf import settings
from django.core.cache import cache

from apps.core.exceptions import MarketDataUnavailable

logger = logging.getLogger(__name__)

MARKET_TZ = "America/New_York"
MARKET_CLOSE = pd.Timedelta(hours=16, minutes=30)   # 16h00 + marge pour que le cours de clôture soit publié


def _drop_unfinished_session(series: pd.Series) -> pd.Series:
    """Pendant une séance, Yahoo renvoie une barre du jour provisoire : on ne la compte pas comme un jour réel."""
    if series.empty:
        return series
    now = pd.Timestamp.now(tz=MARKET_TZ)
    if series.index[-1].date() == now.date() and now < now.normalize() + MARKET_CLOSE:
        return series.iloc[:-1]
    return series


def _cache_key(ticker: str) -> str:
    return f"market:{ticker}:{settings.TRADING['HISTORY_START']}"


def last_fetched_at(ticker: str | None = None) -> str | None:
    """Date/heure (UTC, ISO 8601) du dernier téléchargement Yahoo Finance encore en cache."""
    return cache.get(f"{_cache_key(ticker or settings.TRADING['TICKER'])}:fetched_at")


def fetch_adjusted_close(ticker: str | None = None, use_cache: bool = True) -> pd.Series:
    """Série quotidienne des cours de clôture ajustés, indexée par date (sans fuseau), triée."""
    cfg = settings.TRADING
    ticker = ticker or cfg["TICKER"]
    key = _cache_key(ticker)
    if use_cache:
        cached = cache.get(key)
        if cached is not None:
            return cached

    try:
        import yfinance as yf

        raw = yf.Ticker(ticker).history(start=cfg["HISTORY_START"], interval="1d", auto_adjust=False)
    except Exception as exc:
        logger.exception("Échec du téléchargement Yahoo Finance pour %s", ticker)
        raise MarketDataUnavailable(f"Yahoo Finance indisponible : {exc}") from exc

    if raw is None or raw.empty or "Adj Close" not in raw:
        raise MarketDataUnavailable(f"Aucune donnée 'Adj Close' renvoyée par Yahoo Finance pour {ticker}.")

    index = raw.index.tz_localize(None) if raw.index.tz is not None else raw.index
    series = pd.Series(raw["Adj Close"].astype(float).values, index=index.normalize(), name="y")
    series = series[~series.index.duplicated(keep="last")].sort_index().ffill().dropna()
    series = _drop_unfinished_session(series)

    cache.set(key, series, cfg["MARKET_CACHE_SECONDS"])
    cache.set(f"{key}:fetched_at", pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
              cfg["MARKET_CACHE_SECONDS"])
    return series

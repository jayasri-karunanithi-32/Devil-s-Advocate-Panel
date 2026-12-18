"""Reliable USD-to-INR exchange rate lookup with TTL caching."""

from __future__ import annotations

import json
import logging
import time
from typing import Optional
from urllib.error import URLError
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)

FX_API_URL = "https://open.er-api.com/v6/latest/USD"
FX_CACHE_TTL_SECONDS = 6 * 3600
FX_REQUEST_TIMEOUT_SECONDS = 3.0

_rate_cache: dict[str, Optional[float] | float] = {
    "rate": None,
    "fetched_at": 0.0,
}


def _fetch_live_usd_inr_rate() -> Optional[float]:
    """Fetch live USD->INR exchange rate from open.er-api.com, or return None."""
    req = Request(FX_API_URL, headers={"Accept": "application/json"})
    try:
        with urlopen(req, timeout=FX_REQUEST_TIMEOUT_SECONDS) as response:
            if getattr(response, "status", 200) != 200:
                return None
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, ValueError, OSError) as exc:
        logger.warning("USD-to-INR exchange rate unavailable: %s", exc)
        return None

    rates = payload.get("rates") if isinstance(payload, dict) else None
    inr = rates.get("INR") if isinstance(rates, dict) else None
    if isinstance(inr, (int, float)) and inr > 0:
        return round(float(inr), 2)
    return None


def get_usd_to_inr_rate(force_refresh: bool = False) -> Optional[float]:
    """Return cached USD->INR rate if fresh, otherwise fetch; None if unavailable."""
    now = time.time()
    cached_rate = _rate_cache.get("rate")
    fetched_at = float(_rate_cache.get("fetched_at") or 0.0)

    if not force_refresh and cached_rate is not None and (now - fetched_at) < FX_CACHE_TTL_SECONDS:
        return float(cached_rate)

    rate = _fetch_live_usd_inr_rate()
    if rate is not None:
        _rate_cache["rate"] = rate
        _rate_cache["fetched_at"] = now
        return rate

    return None


def get_currency_instruction(rate: Optional[float] = None) -> str:
    """Build a prompt instruction for INR formatting without inventing rates."""
    resolved_rate = rate if rate is not None else get_usd_to_inr_rate()
    if resolved_rate is not None:
        return (
            f"Currency Rule: Present financial figures in INR (₹). "
            f"Use the live exchange rate 1 USD = ₹{resolved_rate:.2f} when converting USD amounts."
        )
    return (
        "Currency Rule: Present financial figures in INR (₹) where possible. "
        "The live USD-to-INR exchange rate is currently unavailable; if a figure is in USD, "
        "keep the original USD amount and never invent a conversion rate."
    )

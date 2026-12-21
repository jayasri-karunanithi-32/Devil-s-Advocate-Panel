"""Tests for live USD-to-INR currency lookup and prompt instructions."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch
from urllib.error import URLError

from fastapi.testclient import TestClient

from main import app
from services.currency import _rate_cache, get_currency_instruction, get_usd_to_inr_rate

client = TestClient(app)


def test_currency_rate_endpoint_and_instruction_with_live_rate() -> None:
    """Positive: /currency/rate returns rounded INR rate and builds conversion instruction."""
    _rate_cache["rate"] = None
    _rate_cache["fetched_at"] = 0.0

    mock_response = MagicMock()
    mock_response.status = 200
    mock_response.read.return_value = json.dumps({"rates": {"INR": 84.567}}).encode("utf-8")
    mock_response.__enter__.return_value = mock_response

    with patch("services.currency.urlopen", return_value=mock_response):
        res = client.get("/currency/rate")
        instruction = get_currency_instruction()

    assert res.status_code == 200
    assert res.json() == {"base": "USD", "target": "INR", "rate": 84.57}
    assert "1 USD = ₹84.57" in instruction


def test_currency_rate_returns_null_when_fx_api_unavailable() -> None:
    """Negative: network failure returns None and instructs agents never to invent a rate."""
    _rate_cache["rate"] = None
    _rate_cache["fetched_at"] = 0.0

    with patch("services.currency.urlopen", side_effect=URLError("timeout")):
        rate = get_usd_to_inr_rate(force_refresh=True)
        instruction = get_currency_instruction()

    assert rate is None
    assert "never invent a conversion rate" in instruction

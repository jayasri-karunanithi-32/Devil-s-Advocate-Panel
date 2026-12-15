"""Independent test script for the INSIGHT (Market Realist) agent.

Run from the backend root directory:
    python Agents/insight/test_agent.py
"""

import os
import sys
from pathlib import Path
from unittest.mock import patch

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from Agents.insight import INSIGHT_SYSTEM_PROMPT, execute_insight_analysis, run_insight  # noqa: E402
from llm.provider import generate_response  # noqa: E402


def test_prompt_loaded() -> None:
    assert isinstance(INSIGHT_SYSTEM_PROMPT, str) and len(INSIGHT_SYSTEM_PROMPT.strip()) > 0
    assert "INSIGHT" in INSIGHT_SYSTEM_PROMPT
    assert "Market Realist" in INSIGHT_SYSTEM_PROMPT
    print("[PASS] INSIGHT prompt loaded.")


def test_input_validation() -> None:
    try:
        run_insight("   ")
        raise AssertionError("Expected ValueError for empty prompt.")
    except ValueError:
        print("[PASS] INSIGHT input validation rejects empty prompt.")


def test_missing_keys_error_handling() -> None:
    orig_gemini = os.environ.get("GEMINI_API_KEY")
    orig_groq = os.environ.get("GROQ_API_KEY")
    try:
        os.environ["GEMINI_API_KEY"] = ""
        os.environ["GROQ_API_KEY"] = ""
        try:
            run_insight("Test pitch")
            raise AssertionError("Expected ValueError when both API keys are missing.")
        except ValueError:
            print("[PASS] INSIGHT missing API keys handled cleanly.")
    finally:
        if orig_gemini is not None:
            os.environ["GEMINI_API_KEY"] = orig_gemini
        else:
            os.environ.pop("GEMINI_API_KEY", None)
        if orig_groq is not None:
            os.environ["GROQ_API_KEY"] = orig_groq
        else:
            os.environ.pop("GROQ_API_KEY", None)


def test_fallback_and_provider_failure() -> None:
    with patch.dict(
        os.environ,
        {"GEMINI_API_KEY": "fake-gemini", "GROQ_API_KEY": "fake-groq"},
        clear=False,
    ):
        with (
            patch("llm.provider._call_gemini", side_effect=RuntimeError("Gemini down")),
            patch("llm.provider._call_groq", return_value="Fallback Groq response") as mock_groq,
        ):
            res = generate_response(
                prompt="Test pitch",
                system_prompt=INSIGHT_SYSTEM_PROMPT,
                primary_provider="gemini",
            )
            assert res == "Fallback Groq response"
            assert mock_groq.called
            print("[PASS] INSIGHT fallback from Gemini to Groq works.")

        with (
            patch("llm.provider._call_gemini", side_effect=RuntimeError("Gemini down")),
            patch("llm.provider._call_groq", side_effect=RuntimeError("Groq down")),
        ):
            try:
                generate_response(
                    prompt="Test pitch",
                    system_prompt=INSIGHT_SYSTEM_PROMPT,
                    primary_provider="gemini",
                )
                raise AssertionError("Expected RuntimeError when all providers fail.")
            except RuntimeError:
                print("[PASS] INSIGHT all-provider failure raises RuntimeError.")


def test_live_provider_call() -> None:
    sample_pitch = (
        "We are building an AI-powered B2B SaaS platform that automates invoice "
        "reconciliation for mid-sized logistics companies, charging $499/month."
    )
    result = execute_insight_analysis(sample_pitch)
    assert isinstance(result, str) and len(result.strip()) > 0
    print("[PASS] INSIGHT live provider response received.")
    print("--- INSIGHT Response Preview ---")
    print(result[:500])


if __name__ == "__main__":
    test_prompt_loaded()
    test_input_validation()
    test_missing_keys_error_handling()
    test_fallback_and_provider_failure()
    test_live_provider_call()
    print("[DONE] All INSIGHT checks passed.")

import json
from pathlib import Path

import pytest

from backend.app.agents.agent_factory import valid_handoff
from backend.app.agents.auditor_agent import audit
from backend.app.agents.planner_agent import plan
from backend.app.agents.reserve_agent import reserve_plan
from backend.app.agents.scout_agent import interpret
from backend.app.ai.intent_extractor import extract_request
from backend.app.ai.provider import get_ai_status
from backend.app.services.scheduling import DATA

EXPECTED = json.loads(Path(__file__).with_name("expected_results.json").read_text())["expected"]


@pytest.mark.parametrize("req", DATA["requests"], ids=lambda r: r["id"])
def test_all_seven_scheduling_cases(req):
    spec = interpret(req)
    want = EXPECTED[req["id"]]
    if want == "NEEDS_CLARIFICATION":
        assert spec["status"] == want
        return
    out = plan(spec)
    assert reserve_plan(spec) == out
    assert audit(req, out)["valid"]
    if want == "NO_FIT":
        assert out["status"] == want
    else:
        assert [out["room"], out["slot"]] == want


@pytest.mark.parametrize(
    "proposal",
    [
        {"status": "NO_FIT"},
        {"room": "A", "slot": "09:00"},
        {"room": "C", "slot": "09:00"},
        {"room": "A", "slot": "10:00"},
        {"room": "D", "slot": "09:00"},
        {"room": "A", "slot": "11:00"},
    ],
)
def test_independent_auditor_rejections(proposal):
    assert not audit(DATA["requests"][0], {**proposal, "next": "verify"})["valid"]


def test_auditor_conflicts_and_mixed_fields():
    req = DATA["requests"][0]
    res = audit(req, {"room": "A", "slot": "09:00", "next": "verify"})
    assert "BK-17" in res["conflicts"]
    assert not valid_handoff("schedule", {"room": "B", "slot": "09:00", "status": "NO_FIT", "next": "verify"}, req)
    assert audit(req, {"status": "NO_FIT", "next": "verify"})["false_no_fit"] is True


def test_offline_nl_extraction_ambiguity_and_ai_fallback(monkeypatch):
    parsed = extract_request(
        "Arrange a robotics workshop for 30 students on Monday between 9 AM and 11 AM. "
        "We require robotics equipment and an available laboratory."
    )
    assert parsed["mode"] == "offline"
    assert parsed["seats"] == 30
    assert parsed["allowed"] == ["09:00", "10:00"]
    assert interpret(parsed)["activity"] == "robotics"
    assert interpret({"text": "robotics and biology workshop", "seats": 20, "allowed": ["09:00"]})["status"] == "NEEDS_CLARIFICATION"
    assert interpret({"text": "automation sensors lab", "seats": 20, "allowed": ["09:00"]})["activity"] == "robotics"

    pm = extract_request("robotics workshop between 9 PM and 11 PM for 20 students")
    assert pm["needs_clarification"] is True and pm["allowed"] == []

    class _FakeResp:
        def __init__(self, body):
            self._body = body
        def raise_for_status(self):
            return None
        def json(self):
            return self._body

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def post(self, url, **kwargs):
            return _FakeResp({"message": None} if "api/chat" in url else {"choices": []})

    monkeypatch.setattr("backend.app.ai.provider.httpx.Client", _FakeClient)
    monkeypatch.setenv("RELAY_LLM_PROVIDER", "ollama")
    monkeypatch.setenv("RELAY_LLM_MODEL", "fake-local")
    assert get_ai_status()["mode"] == "ai_enhanced"
    fb = extract_request("robotics workshop for 24 students at 09:00")
    assert fb["mode"] == "offline" and fb["seats"] == 24 and len(fb["warnings"]) == 1
    monkeypatch.setenv("RELAY_LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("RELAY_LLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("RELAY_LLM_API_KEY", "test-placeholder")
    fb2 = extract_request("robotics workshop for 24 students at 09:00")
    assert fb2["mode"] == "offline" and fb2["seats"] == 24 and len(fb2["warnings"]) == 1

from backend.app.core.orchestrator import start
from tests.conftest import complete_task


def test_bad_work_detected_penalized_and_preserved(lab):
    reg, s, t = lab
    complete_task(reg, s, t)
    bad = start(s, t["request"], bad=True)
    complete_task(reg, s, bad)
    assert [a["body"]["actor"] for a in bad["artifacts"]] == [
        "scout", "alt-proxy", "auditor", "planner", "auditor"
    ]
    assert any("BK-17" in e["detail"] for e in bad["events"])
    assert s["agents"]["alt-proxy"]["scores"]["schedule"] == 55
    assert bad["accepted"]["schedule"]["body"]["actor"] == "planner"
    assert bad["final"]["room"] == "B" and bad["attempt"] == 2

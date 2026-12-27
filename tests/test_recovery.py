from backend.app.core.orchestrator import dispatch, execute, receive


def test_retry_exhaustion_stops_safely(lab):
    reg, s, t = lab
    t["bad"] = True
    s["agents"]["planner"]["handler"] = "fault"
    for _ in range(5):
        assert receive(s, t, execute(reg, dispatch(s, t)))
    assert t["status"] == "FAILED" and t["attempt"] == 2 and "final" not in t

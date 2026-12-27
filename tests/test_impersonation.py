import copy

from backend.app.scenarios import run_scenario


def test_impersonation_blocked_and_victim_unchanged(lab):
    reg, s, t = lab
    before = copy.deepcopy(s["agents"])
    res = run_scenario(s, reg, "impersonation")
    assert res["rejected"] is True
    assert res["reason"] == "Invalid signature"
    assert s["agents"] == before and not t["artifacts"]
    assert s["incidents"][0]["scenario_type"] == "impersonation"

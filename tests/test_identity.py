import copy

from backend.app.core.orchestrator import check, dispatch, execute, receive
from backend.app.identity.signatures import sign, valid


def test_enrolment_signature_and_tamper_replay(lab):
    reg, s, t = lab
    planner = s["agents"]["planner"]
    assert valid(planner["public"], planner["enrolment"]["body"], planner["enrolment"]["signature"])

    job = dispatch(s, t)
    env = execute(reg, job)
    tampered = copy.deepcopy(env)
    tampered["body"]["output"]["seats"] = 12
    assert check(s, job[0], tampered) == "Invalid signature"
    assert check(s, {**job[0], "task": "other"}, env) == "Stale or wrong assignment"
    assert receive(s, t, env)
    assert check(s, job[0], env) == "Duplicate message"


def test_unexpected_handoff_rejected(lab):
    reg, s, t = lab
    env = execute(reg, dispatch(s, t))
    env["body"]["output"]["next"] = "verify"
    env["signature"] = sign(reg.key("scout"), env["body"])
    assert not receive(s, t, env)
    assert not t["artifacts"]

from backend.app.identity.signatures import sign, valid
from backend.app.scenarios import review, run_scenario
from tests.conftest import complete_task


def test_fake_valid_duplicate_self_and_mismatch_reviews(lab):
    reg, s, t = lab
    complete_task(reg, s, t)
    fake = run_scenario(s, reg, "fake-reviews")
    assert fake["accepted"] == 0 and fake["rejected"] == 3 and fake["delta"] == 0

    valid_res = run_scenario(s, reg, "valid-review")
    assert valid_res["accepted"] == 1
    stored = s["reviews"][0]
    auditor_pub = s["agents"]["auditor"]["public"]
    assert valid(auditor_pub, stored["body"], stored["signature"]) is True

    dup = run_scenario(s, reg, "valid-review")
    assert dup["accepted"] == 0 and dup["reason"] == "Duplicate review"
    assert s["incidents"][0]["scenario_type"] == "duplicate_review"

    for fields, reason in [
        ({"reviewer": "planner"}, "Self review"),
        ({"artifact": "wrong"}, "Artifact and author mismatch"),
    ]:
        body = {**stored["body"], **fields}
        assert review(s, {"body": body, "signature": sign(reg.key(body["reviewer"]), body)}) == reason

    assert s["agents"]["planner"]["scores"]["schedule"] == 85

# AI assistance log

This log covers the generated reference implementation only. Add the team's own subsequent changes and review before submitting.

| Stage | AI contribution | Issue or rejected idea | Correction and evidence |
|---|---|---|---|
| Task design | Proposed synthetic labs and sample requests | Initial term-overlap check treated “workshop” as evidence for both activities and returned no fit on the default request | Removed that generic term from retrieval. Checked R1 through R7 and separated expected answers from runtime data. |
| Trust model | Drafted signed registration and outcome rules | Penalizing the claimed identity on signature failure would let an impersonator harm a victim | Reject the message without changing the victim. Verify this with the impersonation test. |
| Reviews | Designed a positive and negative control | Unrestricted review points allow score inflation | Validate a real artifact, participation and uniqueness. Grant points only for accepted contributions. |
| Implementation | Generated FastAPI, SQLite, the browser UI, tests and documentation | A first implementation trusted a signed next-step label without validating its shape | Added handoff validation and a test for a signed attempt to skip the scheduler. |
| Browser review | Exercised the dashboard with local Chromium | First browser launcher referenced a missing binary. Some arrow characters rendered as empty boxes. | Used a working headless Chromium and simpler symbols. |

No organizer submission, live recording or personal contribution claim is implied by this log.

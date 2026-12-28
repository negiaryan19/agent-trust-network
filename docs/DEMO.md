# Three-Minute Demonstration Script

Open `http://127.0.0.1:8000` at a `1536px` or wider browser window and sign in with `operator` / `relay-demo`. Prepare a fresh session (`Fresh demo session` in sidebar). Rehearse once before recording. The walkthrough below follows the repository's Dumroo Problem 2 checklist; it does not replace the organizer's current submission instructions.

> **Fastest guided path:** Click **Judge Mode (0/9)** on the Overview page (or in the sidebar) to walk through all 9 persisted steps — Trust Passport inspection, normal task, autonomous discovery, signed handoffs, mandatory human approval, impersonation, fake reviews, bad-work recovery (including inline approval of the recovered proposal), and the Ed25519-signed evidence bundle (with the copyable `scripts/verify_evidence.py` offline verification command) — alongside the live competition scorecard.

| Time | Page | Action & Narration |
|---|---|---|
| **0:00–0:20** | **Overview** | Introduce Relay: *"AI agents can collaborate, but how do we know which agents to trust? Relay gives agents verifiable identities, evidence-based reputations, and a way to recover when a collaborator fails."* Point to **Understand → Plan → Verify**, **Offline · TF-IDF**, and **Synthetic Data Only**. |
| **0:20–0:40** | **Agent Directory** | Show **Scout**, **Planner**, **Auditor**, and **Reserve**. Click **Open Trust Passport** on **Planner** to highlight Ed25519 key fingerprint, local owner approval, permissions (`read_calendar`, `comment`), capability trust (`80`), and signed registration proof. |
| **0:40–1:05** | **Overview -> Task Workspace** | Click **Launch agents** for the pre-filled robotics workshop request (*30 students, Monday 9–11 AM*). Watch automatic discovery (`Scout -> Planner -> Auditor`) produce **Lab B at 09:00** (show the green `✓ Fit` cell on the Lab Schedule Matrix and 5/5 passed Auditor checks). Click **Approve Recommendation** — show `Planner 80 -> 85 (+5)`, `Scout 84 -> 89 (+5)`, `Auditor 91 -> 96 (+5)`. |
| **1:05–1:25** | **Attack Lab** | Click **Run Impersonation Attack**: `Copy` claiming `Scout` fails Ed25519 verification (`Invalid signature`), Scout stays unchanged (`89`). |
| **1:25–1:45** | **Attack Lab** | Click **Run Fake Reviews (3)** (`0/3 accepted`, `Reviewer did not participate`, `+0 pts`). Click **Run Valid Review** (`1/1 accepted`), then click **Run Valid Review** again to demonstrate **Duplicate review** rejection (`0/1 accepted`). |
| **1:45–2:30** | **Attack Lab -> Task Workspace -> Live Network** | Click **Run Bad Work + Recovery**. Watch **Proxy** (valid key, trust `85`) submit **Lab A at 09:00**, **Auditor** catch **BK-17** (red cell on matrix), trust drop **85 -> 55**, and Relay automatically rediscover **Planner** for **Attempt 2 -> Lab B at 09:00**. **Approve this recovered task before starting the next demo.** Open **Live Network**, select `[bad-work]` in the dropdown, and point out the red `rejected` edge, amber `recovery retry` edge, and emerald `schedule -> verify` edge. |
| **2:30–2:50** | **Task Workspace** | Check **Step mode**, load **R4 (`biology slides`, 36 seats)**, click **Start run**. Click **Next Step** once (Scout completes). Click **Stop Task**, then **refresh the browser**. Show status remains `STOPPED` and Planner never ran. |
| **2:50–3:00** | **Audit & Trust** | Conclude: *"Relay allows agents to earn trust through verified work, recover from unreliable collaborators, and remain accountable to humans."* |

For a longer bonus recording, reset to a fresh session after the core three attacks. In Attack Lab, click **Prepare Late-Cheat Baseline**, open the verified task, and approve it. Return to Attack Lab and click **Continue After Baseline Approval**. Show the capability-only penalty, key rotation, revoked-key rejection, and recovered task awaiting a second human decision; then approve the recovered recommendation. Describe this as a controlled replay.

---

## Live Change Rehearsal (Final-Round Interview)

Edit `MIN_SCORE = 60` -> `81` in `backend/app/core/policy.py`, restart `bash run.sh`, click **Fresh demo session**, and run the default 30-seat task: **Planner** (`80`) and **Reserve** (`72`) both fail eligibility and the task stops safely with `No eligible worker`. Restore `MIN_SCORE = 60` afterwards. (See `docs/INTERVIEW-PREP.md` for two more live changes.)

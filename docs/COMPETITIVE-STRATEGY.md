# Relay Competition Review

**Review date:** 28 December 2026<br>
**Scope:** Public Dumroo Problem 2 repositories found on GitHub. Private submissions and unindexed updates were unavailable.

## What judges score

The brief assigns 25% to teamwork/discovery, 25% to trust/safety, 20% to code quality, 15% to original thinking, and 15% to the demo/explanation including the AI usage log. Bonus work is a tie-breaker, so the submission must lead with the required three-agent task and three mandatory attacks.

## Public comparison

| Entry | Public strength | Relay response |
|---|---|---|
| [Invigilator](https://github.com/RanadeChaitanya/Dumroo-AI-) | Bring-your-own agents, capability trials, repair/recall, broad attack set | Relay presents a tighter evidence trail, human approval, capability trust, recovery graph, and offline verifier |
| [AgentNet](https://github.com/hafiznaveedchuhan-ctrl/agentnet-trust) | Hosted demo, short video, owner vouching, process-separated HTTP demo | Relay has deeper signed artifacts, deterministic independent checks, Trust Passports, and automatic fallback |
| [Dumroo Agent Network](https://github.com/nilakshi09/dumroo-agent-network) | Hosted visitor demos, surprise tests, stop/replace flow | Relay has richer approval and audit controls plus independently verifiable export |
| [Argus](https://github.com/nishanroy561/Argus--Dumroo-AI-hackathon) | EigenTrust and model-based quality gates | Relay's key demo checks are deterministic, offline, reproducible, and capability-specific |

These observations come from public repository documentation; competitor code and live demo uptime were not fully revalidated in this review.

## Submission position

Present Relay as **trust infrastructure for teams of agents**. The strongest three-minute sequence is:

1. Open a Trust Passport and show owner, capability, permission, key fingerprint, and trust.
2. Launch the robotics request and show automatic Scout -> Planner -> Auditor discovery.
3. Inspect independent checks and approve; show +5 trust only after the decision.
4. Run impersonation and fake reviews; show 0 fake trust gained.
5. Run bad work; show BK-17, Proxy 85 -> 55, and Planner recovery.
6. Export the signed bundle and show the 10/10 offline verifier result.

The highest submission risks are presentation logistics: the latest code must be on the default GitHub branch, the proposal and resume must be attached, and the video link must be shareable. A public live URL is optional.

## Claims to keep precise

- Relay uses discovery metadata plus a custom HTTP agent protocol; it is not a complete A2A implementation.
- External responses are signed and verified; outbound assignment requests are not signed.
- Collusion and late-cheat routes are controlled replays, not proof of general collusion prevention.
- Public demo isolation is prepared and tested locally; no hosted deployment is claimed until a public URL is verified.
- Docker Compose configuration passes; the Docker image was not executed because the daemon was unavailable.

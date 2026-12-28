#!/usr/bin/env python3
"""Offline cryptographic verifier for Relay signed evidence bundles.

Zero server connection required. Verifies:
  1. bundle_structure          — canonical v1.0 schema and manifest fields
  2. no_private_material       — rejects private keys, secrets, passwords, tokens
  3. network_fingerprint       — public key hash matches manifest (and --expected-fingerprint)
  4. manifest_signature        — Ed25519 signature over canonical manifest JSON
  5. payload_digest_and_counts — SHA-256 of canonical payload + exact manifest counts
  6. agent_enrolments          — every agent fingerprint and Ed25519 enrolment proof
  7. task_artifacts            — every task artifact Ed25519 signature & task binding
  8. message_uniqueness        — no duplicate/replayed message IDs or duplicate reviews
  9. trust_event_consistency   — unique event keys, valid score math, final scores match
 10. recovery_chain            — retries blocked bad actors, no self-audit, valid recovery

Usage:
    python3 scripts/verify_evidence.py relay-evidence-<session>.json
    python3 scripts/verify_evidence.py relay-evidence-<session>.json --expected-fingerprint <fp>
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

FORBIDDEN_KEY_NAMES = frozenset(
    {
        "private",
        "private_key",
        "privatekey",
        "secret",
        "password",
        "relay_session",
        "session_token",
        "api_key",
        "apikey",
        "access_token",
    }
)
FORBIDDEN_VALUE_RE = re.compile(
    r"(-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----|\bsk-[A-Za-z0-9]{20,}|\bghp_[A-Za-z0-9]{20,})"
)


def canonical_bytes(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha256_hex(obj: object) -> str:
    return hashlib.sha256(canonical_bytes(obj)).hexdigest()


def verify_sig(public_hex: str, body: object, signature: str) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_hex)).verify(
            base64.b64decode(signature, validate=True), canonical_bytes(body)
        )
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def _valid_for_agent_history(agent: dict, body: object, sig: str, key_version: int | None = None) -> bool:
    if verify_sig(agent["public"], body, sig):
        return True
    # Pre-rotation artifacts signed under an archived key version remain historically verifiable.
    if key_version is not None:
        for rev in agent.get("revoked_keys", []):
            if rev.get("version") == key_version and verify_sig(rev.get("public_key", ""), body, sig):
                return True
    return False


def _scan_secrets(obj: object, path: str = "$") -> list[str]:
    issues: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and k.lower() in FORBIDDEN_KEY_NAMES:
                issues.append(f"forbidden key '{k}' at {path}")
            issues.extend(_scan_secrets(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            issues.extend(_scan_secrets(item, f"{path}[{idx}]"))
    elif isinstance(obj, str):
        if FORBIDDEN_VALUE_RE.search(obj):
            issues.append(f"forbidden secret/private-key pattern at {path}")
    return issues


def verify_bundle(bundle: object, expected_fingerprint: str | None = None) -> list[tuple[str, bool, str]]:
    results: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        results.append((name, ok, detail))

    # 1. Structure
    if not isinstance(bundle, dict):
        add("bundle_structure", False, "Bundle root must be a JSON object")
        return results
    manifest = bundle.get("manifest")
    manifest_sig = bundle.get("manifest_signature")
    payload = bundle.get("payload")
    ok_struct = (
        bundle.get("bundle_version") == "1.0"
        and isinstance(manifest, dict)
        and manifest.get("format") == "relay-signed-evidence"
        and manifest.get("bundle_version") == "1.0"
        and isinstance(manifest.get("payload_sha256"), str)
        and isinstance(manifest.get("network_identity"), dict)
        and isinstance(manifest.get("counts"), dict)
        and isinstance(manifest_sig, str)
        and isinstance(payload, dict)
        and isinstance(payload.get("agents"), dict)
        and isinstance(payload.get("enrolment_proofs"), dict)
        and isinstance(payload.get("tasks"), list)
        and isinstance(payload.get("trust_events"), list)
    )
    add(
        "bundle_structure",
        ok_struct,
        "Canonical v1.0 manifest, signature, and payload present"
        if ok_struct
        else "Missing or invalid top-level bundle/manifest/payload fields",
    )
    if not ok_struct:
        return results

    # 2. No private key material or secrets
    secret_issues = _scan_secrets(bundle)
    add(
        "no_private_material",
        not secret_issues,
        "No private keys, passwords, or tokens detected"
        if not secret_issues
        else "; ".join(secret_issues[:3]),
    )

    # 3. Network identity fingerprint
    net = manifest["network_identity"]
    net_pub = net.get("public_key", "")
    net_fp = net.get("fingerprint", "")
    computed_fp = sha256_hex(net_pub)[:14] if isinstance(net_pub, str) and len(net_pub) == 64 else ""
    fp_ok = bool(computed_fp) and computed_fp == net_fp
    fp_detail = f"fingerprint={net_fp}"
    if not fp_ok:
        fp_detail = f"manifest fingerprint '{net_fp}' does not match public key hash '{computed_fp}'"
    elif expected_fingerprint is not None:
        exp_clean = expected_fingerprint.strip().lower()
        if net_fp.lower() != exp_clean:
            fp_ok = False
            fp_detail = f"fingerprint '{net_fp}' != expected '{exp_clean}'"
        else:
            fp_detail = f"matches expected fingerprint {net_fp}"
    add("network_fingerprint", fp_ok, fp_detail)

    # 4. Manifest signature
    sig_ok = isinstance(net_pub, str) and verify_sig(net_pub, manifest, manifest_sig)
    add(
        "manifest_signature",
        sig_ok,
        f"Ed25519 manifest signature verified ({manifest_sig[:12]}…)"
        if sig_ok
        else "Manifest Ed25519 signature verification FAILED",
    )

    # 5. Payload digest & manifest counts
    actual_sha = sha256_hex(payload)
    expected_sha = manifest["payload_sha256"]
    actual_counts = {
        "agents": len(payload["agents"]),
        "enrolment_proofs": len(payload["enrolment_proofs"]),
        "tasks": len(payload["tasks"]),
        "artifacts": sum(len(t.get("artifacts", [])) for t in payload["tasks"]),
        "reviews": len(payload.get("reviews", [])),
        "review_attempts": len(payload.get("review_attempts", [])),
        "trust_events": len(payload["trust_events"]),
        "incidents": len(payload.get("incidents", [])),
        "audit_events": len(payload.get("audit_events", [])),
    }
    digest_ok = actual_sha == expected_sha and actual_counts == manifest["counts"]
    if actual_sha != expected_sha:
        d_detail = f"payload SHA-256 mismatch (got {actual_sha[:12]}…, manifest {expected_sha[:12]}…)"
    elif actual_counts != manifest["counts"]:
        d_detail = "manifest counts do not match payload lengths"
    else:
        d_detail = f"SHA-256 {actual_sha[:16]}… and all {len(actual_counts)} counts match"
    add("payload_digest_and_counts", digest_ok, d_detail)

    # 6. Agent enrolment proofs
    agents = payload["agents"]
    proofs = payload["enrolment_proofs"]
    enrol_issues: list[str] = []
    for aid, agent in agents.items():
        pub = agent.get("public", "")
        if not isinstance(pub, str) or len(pub) != 64:
            enrol_issues.append(f"{aid}: invalid public key")
            continue
        if sha256_hex(pub)[:14] != agent.get("fingerprint"):
            enrol_issues.append(f"{aid}: fingerprint mismatch")
            continue
        proof = proofs.get(aid)
        if not isinstance(proof, dict) or not isinstance(proof.get("body"), dict) or not isinstance(proof.get("signature"), str):
            enrol_issues.append(f"{aid}: missing enrolment proof")
            continue
        if proof["body"].get("profile", {}).get("public") != pub:
            enrol_issues.append(f"{aid}: proof public key mismatch")
            continue
        if not verify_sig(pub, proof["body"], proof["signature"]):
            enrol_issues.append(f"{aid}: invalid enrolment signature")
    add(
        "agent_enrolments",
        not enrol_issues,
        f"Verified {len(agents)} Ed25519 agent enrolment proof(s)"
        if not enrol_issues
        else "; ".join(enrol_issues[:3]),
    )

    # 7 & 8. Task artifact signatures & message uniqueness / replay protection
    art_issues: list[str] = []
    seen_msgs: set[str] = set()
    replay_issues: list[str] = []
    artifact_owners: dict[tuple[str, str], str] = {}
    task_map: dict[str, dict] = {}
    total_arts = 0
    for task in payload["tasks"]:
        tid = task.get("id")
        task_map[tid] = task
        for env in task.get("artifacts", []):
            total_arts += 1
            body = env.get("body") if isinstance(env, dict) else None
            sig = env.get("signature") if isinstance(env, dict) else None
            if not isinstance(body, dict) or not isinstance(sig, str):
                art_issues.append(f"task {str(tid)[:8]}: malformed artifact envelope")
                continue
            actor = body.get("actor")
            msg_id = body.get("message")
            if not isinstance(msg_id, str) or not msg_id:
                replay_issues.append(f"task {str(tid)[:8]}: empty message ID")
            elif msg_id in seen_msgs:
                replay_issues.append(f"replayed/duplicate message ID '{msg_id}'")
            else:
                seen_msgs.add(msg_id)
                if actor in agents:
                    artifact_owners[(tid, msg_id)] = actor
            if actor not in agents:
                art_issues.append(f"task {str(tid)[:8]}: unknown actor '{actor}'")
                continue
            if body.get("task") != tid:
                art_issues.append(f"msg {str(msg_id)[:8]}: task binding mismatch")
                continue
            if not _valid_for_agent_history(agents[actor], body, sig, env.get("key_version")):
                art_issues.append(f"msg {str(msg_id)[:8]} ({actor}): invalid Ed25519 signature")

    seen_reviews: set[tuple[str, str]] = set()
    for rev in payload.get("reviews", []):
        b = rev.get("body") if isinstance(rev, dict) else None
        if not isinstance(b, dict):
            replay_issues.append("malformed accepted review")
            continue
        rkey = (str(b.get("artifact")), str(b.get("reviewer")))
        if rkey in seen_reviews:
            replay_issues.append(f"duplicate review for artifact {rkey[0][:8]} by {rkey[1]}")
        else:
            seen_reviews.add(rkey)
        reviewer = b.get("reviewer")
        if reviewer not in agents or not _valid_for_agent_history(agents[reviewer], b, rev.get("signature", ""), rev.get("key_version")):
            art_issues.append(f"review by {reviewer}: invalid Ed25519 signature")

    add(
        "task_artifacts",
        not art_issues,
        f"Verified {total_arts} artifact signature(s) and {len(payload.get('reviews', []))} accepted review signature(s)"
        if not art_issues
        else "; ".join(art_issues[:3]),
    )
    add(
        "message_uniqueness",
        not replay_issues,
        f"{len(seen_msgs)} unique message ID(s), zero replays, zero duplicate reviews"
        if not replay_issues
        else "; ".join(replay_issues[:3]),
    )

    # 9. Trust-event consistency & idempotency
    te_issues: list[str] = []
    seen_keys: set[str] = set()
    latest_score: dict[tuple[str, str], int] = {}
    trust_events = payload["trust_events"]
    for te in trust_events:
        ekey = te.get("event_key")
        if not isinstance(ekey, str) or not ekey:
            te_issues.append("trust event missing event_key")
            continue
        if ekey in seen_keys:
            te_issues.append(f"duplicate trust event_key '{ekey}'")
            continue
        seen_keys.add(ekey)
        prev_s = te.get("previous_score")
        delta = te.get("delta")
        new_s = te.get("new_score")
        if not all(isinstance(v, int) for v in (prev_s, delta, new_s)):
            te_issues.append(f"{ekey}: non-integer scores")
            continue
        if not (0 <= prev_s <= 100 and 0 <= new_s <= 100 and prev_s + delta == new_s):
            te_issues.append(f"{ekey}: invalid score math ({prev_s} + {delta} != {new_s})")
            continue
        tid = te.get("task_id")
        aid = te.get("agent_id")
        art_id = te.get("artifact_id")
        if tid not in task_map:
            te_issues.append(f"{ekey}: references missing task {tid}")
        elif artifact_owners.get((tid, art_id)) != aid:
            te_issues.append(f"{ekey}: artifact {str(art_id)[:8]} does not belong to {aid}")
        pair = (aid, te.get("capability"))
        # trust_events are ordered newest-first; first seen is the latest score.
        if pair not in latest_score:
            latest_score[pair] = new_s

    for (aid, cap), expected_score in latest_score.items():
        actual_score = agents.get(aid, {}).get("scores", {}).get(cap)
        if actual_score != expected_score:
            te_issues.append(
                f"agent {aid} ({cap}) score {actual_score} != latest trust_event {expected_score}"
            )
    add(
        "trust_event_consistency",
        not te_issues,
        f"Verified {len(trust_events)} trust event(s): unique keys, valid math, matching agent scores"
        if not te_issues
        else "; ".join(te_issues[:3]),
    )

    # 10. Recovery-chain consistency
    rec_issues: list[str] = []
    incidents = payload.get("incidents", [])
    retries_checked = 0
    for task in payload["tasks"]:
        tid = task.get("id")
        attempt = int(task.get("attempt", 1))
        blocked = set(task.get("blocked", []))
        accepted = task.get("accepted", {})
        sched_actor = accepted.get("schedule", {}).get("body", {}).get("actor")
        ver_actor = accepted.get("verify", {}).get("body", {}).get("actor")
        if sched_actor and ver_actor and sched_actor == ver_actor:
            rec_issues.append(f"task {tid[:8]}: self-verification by {sched_actor}")
        if attempt > 1:
            retries_checked += 1
            if not blocked:
                rec_issues.append(f"task {tid[:8]}: attempt {attempt} has no blocked actor")
            if sched_actor and sched_actor in blocked:
                rec_issues.append(f"task {tid[:8]}: blocked actor {sched_actor} used in accepted schedule")
            for b_actor in blocked:
                has_penalty = any(
                    te.get("task_id") == tid and te.get("agent_id") == b_actor and te.get("delta", 0) < 0
                    for te in trust_events
                )
                has_timeout = any(
                    inc.get("scenario_type") == "external_timeout"
                    and inc.get("verified_actor") == b_actor
                    for inc in incidents
                )
                if task.get("bad") and not has_penalty and not has_timeout:
                    rec_issues.append(f"task {tid[:8]}: blocked bad actor {b_actor} lacks penalty or timeout incident")
    add(
        "recovery_chain",
        not rec_issues,
        f"Verified {retries_checked} recovery chain(s); no blocked actor accepted and no self-verification"
        if not rec_issues
        else "; ".join(rec_issues[:3]),
    )

    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify a Relay signed evidence bundle offline.")
    parser.add_argument("bundle", help="Path to relay-evidence-*.json")
    parser.add_argument(
        "--expected-fingerprint",
        default=None,
        help="Optional expected Relay network Ed25519 fingerprint (14 hex chars)",
    )
    args = parser.parse_args(argv)

    path = Path(args.bundle)
    if not path.is_file():
        print(f"[FAIL] file_read: bundle file not found: {path}")
        return 1
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"[FAIL] file_parse: could not parse JSON bundle: {exc}")
        return 1

    checks = verify_bundle(data, expected_fingerprint=args.expected_fingerprint)
    passed = 0
    for name, ok, detail in checks:
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        print(f"[{status}] {name:<26} {detail}")

    total = len(checks)
    if passed == total:
        print(f"\nPASS: {passed}/{total} offline verification checks passed.")
        return 0
    print(f"\nFAIL: {total - passed}/{total} verification check(s) failed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

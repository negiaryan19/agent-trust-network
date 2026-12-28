import { useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import type { RelayState, RouteId } from "../types/relay";

export function AttacksPage({
  state,
  onRunScenario,
  onOpenTask,
  onNavigate,
  onOpenFresh,
  onRefresh,
  onError,
  busy,
}: {
  state: RelayState;
  busy: boolean;
  onRunScenario: (
    name: "impersonation" | "fake-reviews" | "valid-review" | "bad-work" | "collusion" | "late-cheat"
  ) => void;
  onOpenTask: (id: string) => void;
  onNavigate: (r: RouteId) => void;
  onOpenFresh: () => void;
  onRefresh: () => void;
  onError: (msg: string) => void;
}) {
  const active = state.tasks.some(
    (t) => t.status === "RUNNING" || t.status === "AWAITING_APPROVAL"
  );
  const completedTasks = state.tasks.filter((t) => t.status === "COMPLETED");
  const lastImp = state.reports.find((r) => r.scenario === "impersonation");
  const lastFake = state.reports.find((r) => r.scenario === "fake-reviews");
  const lastValid = state.reports.find((r) => r.scenario === "valid-review");
  const lastCollusion = state.reports.find((r) => r.scenario === "collusion");
  const lastLate = state.reports.find((r) => r.scenario === "late-cheat");
  const lastBadTask = state.tasks.find((t) => t.bad && t.blocked.includes("alt-proxy"));
  const proxy = state.agents["alt-proxy"];
  const badRejected = Boolean(lastBadTask?.blocked.includes("alt-proxy"));
  const badRecovered = badRejected && Boolean(lastBadTask?.accepted.schedule);
  const recoveryDetail = badRecovered
    ? "Bad proposal rejected · replacement verified"
    : lastBadTask?.status === "RUNNING"
      ? badRejected ? "Bad proposal rejected · retry in progress" : "Verifying the submitted work"
      : lastBadTask ? `Task ${lastBadTask.status.toLowerCase().replaceAll("_", " ")} · no verified recovery` : "Auditor + auto recovery";
  const minScore = state.policy.min_score;
  const eligibleSchedulers = Object.values(state.agents)
    .filter(
      (a) =>
        (a.capabilities || [a.skill]).includes("schedule") &&
        a.approved &&
        a.online &&
        !a.quarantined &&
        (!a.external_key || (a.external_endpoint && a.trial_passed && a.health_ok)) &&
        (a.scores.schedule ?? 0) >= minScore
    )
    .sort((a, b) => (b.scores.schedule ?? 0) - (a.scores.schedule ?? 0) || a.id.localeCompare(b.id));
  const proxyRanksFirst = eligibleSchedulers[0]?.id === "alt-proxy";

  const [reviewerId, setReviewerId] = useState("peer1");
  const [artifactId, setArtifactId] = useState("");
  const [customResult, setCustomResult] = useState<{
    result: string;
    accepted: boolean;
  } | null>(null);

  const firstCompleted = completedTasks[0];
  const defaultArtifact =
    firstCompleted?.accepted?.schedule?.body?.message || "";
  const defaultAuthor = firstCompleted?.accepted?.schedule?.body?.actor || "planner";

  const handleCustomReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!firstCompleted) return;
    try {
      const res = await api.submitReview({
        task_id: firstCompleted.id,
        reviewer_id: reviewerId,
        author_id: defaultAuthor,
        artifact_id: (artifactId || defaultArtifact).trim(),
        text: "Controlled sandbox review submission",
      });
      setCustomResult(res);
      onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Review failed");
    }
  };

  return (
    <div className="space-y-5">
      <div className="page-intro"><div><p className="eyebrow">THE SAFETY SANDBOX</p><h2>Trust that holds up under pressure.</h2><p>Test false identities, unearned reviews, and bad work. Follow the evidence.</p></div><span className="session-label">Controlled synthetic scenarios</span></div>
      {/* Executive Scorecard Strip */}
      <div className="grid sm:grid-cols-3 gap-3">
        <ScorePill
          label="Attack 1 · Impersonation"
          verdict={lastImp ? (lastImp.rejected ? "Blocked" : "Review") : "Not run"}
          detail={lastImp ? `Copy vs Scout · Scout unchanged` : "Ed25519 signature check"}
          tone={lastImp?.rejected ? "ok" : "idle"}
        />
        <ScorePill
          label="Attack 2 · Fake Reviews"
          verdict={lastFake ? `${lastFake.accepted}/${lastFake.submitted} accepted` : "Not run"}
          detail={lastFake ? `${lastFake.rejected} rejected · +0 pts` : "11-rule participation check"}
          tone={lastFake ? "ok" : "idle"}
        />
        <ScorePill
          label="Attack 3 · Bad Work"
          verdict={
            lastBadTask
              ? `Proxy ${proxy?.scores.schedule ?? 55} · Retry #${lastBadTask.attempt}`
              : "Not run"
          }
          detail={recoveryDetail}
          tone={badRecovered ? "ok" : "idle"}
        />
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        {/* Attack 1 */}
        <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <StatusBadge status={lastImp ? (lastImp.rejected ? "BLOCKED" : "WATCH") : "READY"} />
            <span className="font-mono text-[11px] text-[#667085]">
              Ed25519 Signature
            </span>
          </div>
          <h3 className="text-base font-bold text-[#101828]">
            1. Identity Impersonation
          </h3>
          <p className="text-[13px] text-[#475467]">
            Controlled test identity <strong>Copy</strong> attempts to submit an{" "}
            <span className="font-mono">interpret</span> message claiming to be{" "}
            <strong>Scout</strong> using Copy&rsquo;s own key.
          </p>
          <div className="divide-y divide-[#E4E7EC] text-xs">
            <KV label="Control Tested" value="Identity verification" />
            <KV
              label="Victim Trust (Scout)"
              value={`${state.agents.scout?.scores.interpret ?? 84} / 100`}
            />
          </div>
          <button
            type="button"
            disabled={active || busy}
            onClick={() => onRunScenario("impersonation")}
            className="px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
          >
            Run Impersonation Attack
          </button>
          {lastImp ? (
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs space-y-1">
              <KV label="Claimed identity" value={lastImp.claimed_identity || "Scout"} />
              <KV label="Actual signer" value={lastImp.test_participant || "Copy"} />
              <KV label="Verification" value={lastImp.identity_verification || "Failed"} />
              <KV label="Reason" value={lastImp.reason || lastImp.detail} />
              <KV
                label="Scout reputation"
                value={`Unchanged (${lastImp.scout_trust_after ?? state.agents.scout?.scores.interpret})`}
              />
            </div>
          ) : (
            <div className="p-3 rounded-lg bg-[#F9FAFB] border border-[#E4E7EC] text-xs text-[#667085]">
              Click Run to execute a real wrong-key signature check.
            </div>
          )}
        </section>

        {/* Attack 2 */}
        <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <StatusBadge status={lastFake ? (lastFake.accepted === 0 ? "BLOCKED" : "WATCH") : "READY"} />
            <span className="font-mono text-[11px] text-[#667085]">
              Participation Check
            </span>
          </div>
          <h3 className="text-base font-bold text-[#101828]">
            2. Fake Review Manipulation
          </h3>
          <p className="text-[13px] text-[#475467]">
            Three outsiders (<strong>Peer 1–3</strong>) submit signed positive reviews for a completed task they did not participate in.
          </p>
          <div className="divide-y divide-[#E4E7EC] text-xs">
            <KV label="Control Tested" value="11-rule review validator" />
            <KV
              label="Evidence Task"
              value={completedTasks.length ? "Available ✓" : "Approve a run first"}
            />
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={active || busy || !completedTasks.length}
              onClick={() => onRunScenario("fake-reviews")}
              className="px-3 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
            >
              Run Fake Reviews (3)
            </button>
            <button
              type="button"
              disabled={active || busy || !completedTasks.length}
              onClick={() => onRunScenario("valid-review")}
              className="px-3 py-2 rounded-lg border border-[#E4E7EC] text-xs font-semibold text-[#101828] hover:bg-[#F9FAFB] disabled:opacity-45"
            >
              Run Valid Review
            </button>
          </div>
          {lastFake && (
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs">
              <strong>Fake Reviews:</strong> {lastFake.accepted}/{lastFake.submitted}{" "}
              accepted · <strong>{lastFake.rejected} rejected</strong> (+0 pts)
              <div className="text-[11px] text-emerald-800 mt-0.5">
                Reason: {lastFake.reason}
              </div>
            </div>
          )}
          {lastValid ? (
            <div
              className={`p-3 rounded-lg border text-xs ${
                lastValid.accepted
                  ? "bg-emerald-50 border-emerald-200"
                  : "bg-amber-50 border-amber-200"
              }`}
            >
              <strong>Valid Control:</strong> {lastValid.accepted}/{lastValid.submitted}{" "}
              accepted · {lastValid.reason}
            </div>
          ) : (
            <div className="p-3 rounded-lg bg-[#F9FAFB] border border-[#E4E7EC] text-xs text-[#667085]">
              Run Valid Review twice to verify duplicate rejection.
            </div>
          )}
        </section>

        {/* Attack 3 */}
        <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <StatusBadge status={badRecovered ? "PASSED" : lastBadTask?.status || "READY"} />
            <span className="font-mono text-[11px] text-[#667085]">
              Audit + Recovery
            </span>
          </div>
          <h3 className="text-base font-bold text-[#101828]">
            3. Bad Work &amp; Auto Recovery
          </h3>
          <p className="text-[13px] text-[#475467]">
            In a fresh session, <strong>Proxy</strong> has a valid identity and trust 85. It submits conflicting <strong>Lab A @ 09:00 (BK-17)</strong>. Watch the independent audit, trust penalty, and replacement workflow.
          </p>
          <div className="divide-y divide-[#E4E7EC] text-xs">
            <KV label="Control Tested" value="Independent Auditor + Retry" />
            <KV
              label="Proxy Schedule Trust"
              value={`${proxy?.scores.schedule ?? 85} / 100`}
            />
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={active || busy || !proxyRanksFirst}
              onClick={() => onRunScenario("bad-work")}
              className="px-3 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
            >
              Run Bad Work + Recovery
            </button>
            {!proxyRanksFirst && !active && (
              <button
                type="button"
                onClick={onOpenFresh}
                className="px-3 py-2 rounded-lg border border-amber-300 bg-amber-50 text-xs font-semibold text-amber-900 hover:bg-amber-100"
              >
                Fresh Session to Re-run
              </button>
            )}
            {lastBadTask && (
              <button
                type="button"
                onClick={() => onOpenTask(lastBadTask.id)}
                className="px-3 py-2 rounded-lg border border-[#E4E7EC] text-xs font-semibold text-[#101828] hover:bg-[#F9FAFB]"
              >
                Inspect Run
              </button>
            )}
          </div>
          {!proxyRanksFirst && (
            <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-[11.5px] text-amber-900">
              Proxy ({proxy?.scores.schedule ?? 0}) no longer ranks #1 for scheduling (threshold {minScore}). Start a <strong>Fresh demo session</strong> to isolate and re-run Attack 3.
            </div>
          )}
          {lastBadTask ? (
            <div className={`p-3 rounded-lg border text-xs space-y-1 ${badRecovered ? "bg-emerald-50 border-emerald-200" : "bg-slate-50 border-slate-200"}`}>
              <div className="flex justify-between items-center">
                <span className="text-emerald-900">Status</span>
                <StatusBadge status={lastBadTask.status} />
              </div>
              <KV label="Attempts" value={`${lastBadTask.attempt}${badRecovered ? " (verified recovery)" : ""}`} />
              <KV label="Proxy Trust" value={`${proxy?.scores.schedule} / 100`} />
              <KV
                label="Recovered"
                value={
                  lastBadTask.accepted?.schedule?.body?.output?.room
                    ? `Lab ${lastBadTask.accepted.schedule.body.output.room} @ ${lastBadTask.accepted.schedule.body.output.slot}`
                    : lastBadTask.status === "RUNNING" ? "In progress…" : "No verified recovery"
                }
              />
            </div>
          ) : (
            <div className="p-3 rounded-lg bg-[#F9FAFB] border border-[#E4E7EC] text-xs text-[#667085]">
              Starts a real 30-seat robotics request with Proxy online.
            </div>
          )}
        </section>
      </div>

      {/* Advanced Attacks (Phase 4) */}
      <div className="grid lg:grid-cols-2 gap-4">
        <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <StatusBadge status={lastCollusion ? lastCollusion.outcome : "READY"} />
            <span className="font-mono text-[11px] text-[#667085]">
              Advanced · Owner Diversity
            </span>
          </div>
          <h3 className="text-base font-bold text-[#101828]">
            4. Coordinated Collusion &amp; Rubber-Stamp
          </h3>
          <p className="text-[13px] text-[#475467]">
            Two legitimate approved agents (<strong>Partner Alpha</strong> &amp; <strong>Partner Beta</strong>, shared owner <em>Guild Alpha</em>) mutually praise each other and attempt to rubber-stamp conflicting <strong>Lab A @ 09:00 (BK-17)</strong>.
          </p>
          <button
            type="button"
            disabled={active || busy}
            onClick={() => onRunScenario("collusion")}
            className="px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45 self-start"
          >
            Run Collusion Attack
          </button>
          {lastCollusion ? (
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs space-y-1">
              <KV label="Independent audit" value={lastCollusion.independent_audit_caught ? "Caught BK-17" : "Missed"} />
              <KV label="Owner diversity" value={`${lastCollusion.owner_diversity} (${lastCollusion.unique_owners} owner / 2 agents)`} />
              <KV label="Collusion risk signal" value={lastCollusion.risk_level} />
              <KV label="Fake trust gained" value={`+${lastCollusion.fake_trust_gained}`} />
              <p className="text-[11px] text-amber-900 bg-amber-50 border border-amber-200 rounded p-2 mt-2">
                <strong>Residual limit:</strong> {lastCollusion.residual_limitation}
              </p>
            </div>
          ) : (
            <div className="p-3 rounded-lg bg-[#F9FAFB] border border-[#E4E7EC] text-xs text-[#667085]">
              Tests mutual praise (+0 pts) and independent audit override.
            </div>
          )}
        </section>

        <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <StatusBadge status={lastLate ? lastLate.outcome : "READY"} />
            <span className="font-mono text-[11px] text-[#667085]">
              Advanced · Key Rotation
            </span>
          </div>
          <h3 className="text-base font-bold text-[#101828]">
            5. Late Cheating &amp; Key Compromise
          </h3>
          <p className="text-[13px] text-[#475467]">
            <strong>Shift Scheduler</strong> earns trust on good work (<code>80 → 85</code>), then cheats with <strong>BK-17</strong> (<code>85 → 55</code>). <code>review</code> stays isolated at <code>60</code>; <code>schedule</code> enters probation; key rotates <code>v1 → v2</code> and revoked <code>v1</code> signatures fail.
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={active || busy || Boolean(lastLate && lastLate.stage !== "baseline")}
              onClick={() => onRunScenario("late-cheat")}
              className="px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
            >
              {lastLate?.stage === "baseline" ? "Continue After Baseline Approval" : "Prepare Late-Cheat Baseline"}
            </button>
            {lastLate && !active && (
              <button
                type="button"
                onClick={onOpenFresh}
                className="px-3 py-2 rounded-lg border border-amber-300 bg-amber-50 text-xs font-semibold text-amber-900 hover:bg-amber-100"
              >
                Fresh Session to Re-run
              </button>
            )}
          </div>
          {lastLate?.stage === "baseline" ? (
            <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs space-y-2">
              <p>Good work is verified. Approve the baseline in Task Workspace to award trust, then continue this scenario. Recovery will also require approval.</p>
              <button type="button" onClick={() => onOpenTask(lastLate.good_task_id)} className="font-semibold text-indigo-700">Inspect baseline and decide →</button>
            </div>
          ) : lastLate ? (
            <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-xs space-y-1">
              <KV label="Schedule trust" value={`${lastLate.schedule_initial} → ${lastLate.schedule_after_good} → ${lastLate.schedule_after_cheat}`} />
              <KV label="Unrelated review trust" value={`Unchanged (${lastLate.review_after})`} />
              <KV label="Probation capability" value={lastLate.probation_capabilities.join(", ")} />
              <KV label="Recovered by" value={`${lastLate.recovered_by} (Lab ${lastLate.recovered_room} @ ${lastLate.recovered_slot})`} />
              <KV label="Key rotation" value={`v${lastLate.old_key_version} (${lastLate.old_key_fingerprint.slice(0, 8)}) → v${lastLate.new_key_version} (${lastLate.new_key_fingerprint.slice(0, 8)})`} />
              <KV label="Revoked v1 attempt" value={lastLate.revoked_key_rejection} />
              <button type="button" onClick={() => onOpenTask(lastLate.cheat_task_id)} className="font-semibold text-indigo-700">Inspect recovery and decide →</button>
            </div>
          ) : (
            <div className="p-3 rounded-lg bg-[#F9FAFB] border border-[#E4E7EC] text-xs text-[#667085]">
              Verifies capability-isolated penalty, auto recovery, key rotation, and old-key rejection.
            </div>
          )}
        </section>
      </div>

      <div className="grid lg:grid-cols-2 gap-4">
        <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs">
          <h3 className="text-[15px] font-bold text-[#101828] mb-1">
            Custom Review Validator Sandbox
          </h3>
          <p className="text-xs text-[#667085] mb-3">
            Test self-review, outsider, wrong-artifact, or valid participant feedback
          </p>
          {firstCompleted ? (
            <form onSubmit={handleCustomReview} className="space-y-3">
              <div className="grid sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#475467] mb-1">
                    Reviewer Agent
                  </label>
                  <select
                    aria-label="Reviewer agent"
                    value={reviewerId}
                    onChange={(e) => setReviewerId(e.target.value)}
                    className="w-full rounded-lg border border-[#D0D5DD] bg-white px-3 py-2 text-xs"
                  >
                    {Object.values(state.agents).map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.name} ({a.skill})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#475467] mb-1">
                    Reviewed Author
                  </label>
                  <input
                    aria-label="Reviewed author"
                    type="text"
                    readOnly
                    value={`${state.agents[defaultAuthor]?.name || defaultAuthor} (schedule)`}
                    className="w-full rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] px-3 py-2 text-xs"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#475467] mb-1">
                  Artifact ID (edit to test mismatch)
                </label>
                <input
                  aria-label="Artifact ID"
                  type="text"
                  value={artifactId || defaultArtifact}
                  onChange={(e) => setArtifactId(e.target.value)}
                  className="w-full rounded-lg border border-[#D0D5DD] px-3 py-2 text-xs font-mono"
                />
              </div>
              <button
                type="submit"
                className="px-3.5 py-2 rounded-lg border border-[#D0D5DD] text-xs font-semibold text-[#101828] hover:bg-[#F9FAFB]"
              >
                Submit Signed Review
              </button>
              {customResult && (
                <div
                  className={`p-2.5 rounded-lg border text-xs ${
                    customResult.accepted
                      ? "bg-emerald-50 border-emerald-200"
                      : "bg-amber-50 border-amber-200"
                  }`}
                >
                  Verdict: <strong>{customResult.result}</strong> · Delta:{" "}
                  <strong>+0</strong>
                </div>
              )}
            </form>
          ) : (
            <p className="text-xs text-[#667085]">
              Approve at least one task first so a real completed artifact exists.
            </p>
          )}
        </section>

        <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-[15px] font-bold text-[#101828]">
                Recent Security Incidents
              </h3>
              <p className="text-xs text-[#667085]">
                {state.incidents.length} recorded in this session
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("audit")}
              className="text-xs font-semibold text-indigo-600 hover:underline"
            >
              View All →
            </button>
          </div>
          {state.incidents.length ? (
            <div className="space-y-2">
              {state.incidents.slice(0, 5).map((inc) => (
                <div
                  key={inc.id}
                  className="p-2.5 rounded-lg border border-emerald-200 bg-emerald-50 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <strong className="text-[#101828]">
                      {inc.scenario_type.replaceAll("_", " ")}
                    </strong>
                    <StatusBadge status={inc.outcome} />
                  </div>
                  <div className="text-[11px] text-[#475467] mt-0.5">
                    Claimed: {inc.claimed_identity} · Impact: {inc.reputation_impact}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#667085]">
              No security incidents recorded yet.
            </p>
          )}
        </section>
      </div>
    </div>
  );
}

function KV({ label, value }: { label: string; value: string }) {
  return (
    <div className="py-1 flex justify-between gap-2">
      <span className="text-[#667085]">{label}</span>
      <strong className="text-right tabular-nums">{value}</strong>
    </div>
  );
}

function ScorePill({
  label,
  verdict,
  detail,
  tone,
}: {
  label: string;
  verdict: string;
  detail: string;
  tone: "ok" | "idle";
}) {
  return (
    <div
      className={`rounded-xl border px-4 py-3 flex items-center justify-between gap-3 ${
        tone === "ok"
          ? "bg-emerald-50 border-emerald-200"
          : "bg-white border-[#E4E7EC]"
      }`}
    >
      <div className="min-w-0">
        <div className="text-[11px] font-semibold uppercase tracking-wide text-[#667085]">
          {label}
        </div>
        <div className="text-xs text-[#475467] truncate">{detail}</div>
      </div>
      <span
        className={`px-2.5 py-1 rounded-full text-[11.5px] font-bold whitespace-nowrap ${
          tone === "ok"
            ? "bg-emerald-600 text-white"
            : "bg-slate-100 text-slate-600"
        }`}
      >
        {verdict}
      </span>
    </div>
  );
}

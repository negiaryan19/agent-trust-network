import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Circle,
  Download,
  ExternalLink,
  Loader2,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { StatusBadge } from "../components/StatusBadge";
import type { JudgeStep, RelayState, RouteId } from "../types/relay";

const DEFAULT_DEMO_PROMPT =
  "Arrange a robotics workshop for 30 students on Monday between 9 AM and 11 AM. We require robotics equipment and an available laboratory.";

export function JudgeModePage({
  state,
  busy,
  onInspectPassport,
  onLaunchNormalTask,
  onApproveTask,
  onOpenReject,
  onStopTask,
  onRunScenarioStay,
  onDownloadEvidence,
  onOpenTask,
  onNavigate,
  onOpenFresh,
}: {
  state: RelayState;
  busy: boolean;
  onInspectPassport: (agentId: string) => void;
  onLaunchNormalTask: (text: string) => void;
  onApproveTask: (taskId: string) => void;
  onOpenReject: (taskId: string) => void;
  onStopTask: (taskId: string) => void;
  onRunScenarioStay: (
    name: "impersonation" | "fake-reviews" | "valid-review" | "bad-work" | "collusion" | "late-cheat"
  ) => void;
  onDownloadEvidence: () => Promise<void>;
  onOpenTask: (taskId: string) => void;
  onNavigate: (r: RouteId) => void;
  onOpenFresh: () => void;
}) {
  const judge = state.judge;
  const scorecard = judge.scorecard;
  const [expandedId, setExpandedId] = useState<string>(
    () =>
      judge.steps.find((s) => s.number === judge.current_step)?.id ||
      judge.steps[0].id
  );
  const [downloading, setDownloading] = useState(false);

  const activeTask = state.tasks.find(
    (t) => t.status === "RUNNING" || t.status === "AWAITING_APPROVAL"
  );
  const hasCompletedNormal = Boolean(
    state.tasks.find((t) => !t.bad && t.status === "COMPLETED")
  );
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
    .sort(
      (a, b) =>
        (b.scores.schedule ?? 0) - (a.scores.schedule ?? 0) ||
        a.id.localeCompare(b.id)
    );
  const proxyRanksFirst = eligibleSchedulers[0]?.id === "alt-proxy";

  const normalTask = judge.normal_task_id
    ? state.tasks.find((t) => t.id === judge.normal_task_id) || null
    : null;
  const badTask = judge.bad_task_id
    ? state.tasks.find((t) => t.id === judge.bad_task_id) || null
    : null;

  useEffect(() => {
    const target = judge.steps.find((s) => s.number === judge.current_step);
    if (target) setExpandedId(target.id);
  }, [judge.current_step, state.id]);

  const handleExport = async () => {
    setDownloading(true);
    try {
      await onDownloadEvidence();
    } finally {
      setDownloading(false);
    }
  };

  const renderPrimaryAction = (step: JudgeStep) => {
    switch (step.id) {
      case "inspect_identity":
        return (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => onInspectPassport("planner")}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
            >
              Inspect Planner Passport
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => onInspectPassport("scout")}
              className="px-3 py-2 rounded-lg border border-[#E4E7EC] bg-white text-xs font-semibold text-[#101828] hover:bg-[#F9FAFB]"
            >
              Scout
            </button>
            <button
              type="button"
              onClick={() => onInspectPassport("auditor")}
              className="px-3 py-2 rounded-lg border border-[#E4E7EC] bg-white text-xs font-semibold text-[#101828] hover:bg-[#F9FAFB]"
            >
              Auditor
            </button>
          </div>
        );

      case "launch_task":
        return (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={Boolean(activeTask) || busy}
              onClick={() => onLaunchNormalTask(DEFAULT_DEMO_PROMPT)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
            >
              Launch 30-Seat Robotics Task
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
            {normalTask && (
              <button
                type="button"
                onClick={() => onOpenTask(normalTask.id)}
                className="px-3 py-2 rounded-lg border border-[#E4E7EC] bg-white text-xs font-semibold text-[#101828] hover:bg-[#F9FAFB]"
              >
                Open in Workspace
              </button>
            )}
          </div>
        );

      case "capability_discovery":
      case "signed_handoffs":
        return (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() =>
                normalTask
                  ? onOpenTask(normalTask.id)
                  : onNavigate(step.evidence_route)
              }
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[#D0D5DD] bg-white text-xs font-semibold text-[#101828] hover:bg-[#F9FAFB]"
            >
              {step.id === "signed_handoffs"
                ? "Inspect Task Artifacts"
                : "Inspect Discovery Decisions"}
              <ExternalLink className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => onNavigate("network")}
              className="px-3 py-2 rounded-lg border border-[#E4E7EC] bg-white text-xs font-semibold text-[#475467] hover:bg-[#F9FAFB]"
            >
              Live Network Graph
            </button>
          </div>
        );

      case "human_approval":
        if (normalTask?.status === "AWAITING_APPROVAL") {
          return (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => onApproveTask(normalTask.id)}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-45"
              >
                <UserCheck className="w-3.5 h-3.5" />
                Approve Proposal (+5 trust)
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => onOpenReject(normalTask.id)}
                className="px-3 py-2 rounded-lg border border-red-200 bg-red-50 text-xs font-semibold text-red-700 hover:bg-red-100 disabled:opacity-45"
              >
                Reject with Reason
              </button>
              <button
                type="button"
                onClick={() => onStopTask(normalTask.id)}
                className="px-3 py-2 rounded-lg border border-[#E4E7EC] bg-white text-xs font-semibold text-[#475467] hover:bg-[#F9FAFB]"
              >
                Stop Task
              </button>
            </div>
          );
        }
        return (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() =>
                normalTask ? onOpenTask(normalTask.id) : onNavigate("workspace")
              }
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#D0D5DD] bg-white text-xs font-semibold text-[#101828] hover:bg-[#F9FAFB]"
            >
              {normalTask?.status === "COMPLETED"
                ? "Inspect Approved Task"
                : "Open Task Workspace"}
              <ExternalLink className="w-3.5 h-3.5" />
            </button>
          </div>
        );

      case "impersonation_attack":
        return (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={Boolean(activeTask) || busy}
              onClick={() => onRunScenarioStay("impersonation")}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
            >
              Run Impersonation Attack
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => onNavigate("attacks")}
              className="px-3 py-2 rounded-lg border border-[#E4E7EC] bg-white text-xs font-semibold text-[#475467] hover:bg-[#F9FAFB]"
            >
              Open Attack Lab
            </button>
          </div>
        );

      case "fake_reviews_attack":
        return (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={Boolean(activeTask) || busy || !hasCompletedNormal}
              onClick={() => onRunScenarioStay("fake-reviews")}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
            >
              Run Fake Reviews (3)
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              disabled={Boolean(activeTask) || busy || !hasCompletedNormal}
              onClick={() => onRunScenarioStay("valid-review")}
              className="px-3 py-2 rounded-lg border border-[#E4E7EC] bg-white text-xs font-semibold text-[#101828] hover:bg-[#F9FAFB] disabled:opacity-45"
            >
              Test Valid Participant Review
            </button>
          </div>
        );

      case "bad_work_recovery":
        return (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={Boolean(activeTask) || busy || !proxyRanksFirst}
              onClick={() => onRunScenarioStay("bad-work")}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
            >
              Run Bad Work + Auto Recovery
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
            {!proxyRanksFirst && !activeTask && step.status !== "completed" && (
              <button
                type="button"
                onClick={onOpenFresh}
                className="px-3 py-2 rounded-lg border border-amber-300 bg-amber-50 text-xs font-semibold text-amber-900 hover:bg-amber-100"
              >
                Fresh Session to Re-run
              </button>
            )}
            {badTask?.status === "AWAITING_APPROVAL" && (
              <button
                type="button"
                disabled={busy}
                onClick={() => onApproveTask(badTask.id)}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-45"
              >
                Approve Recovered Proposal
              </button>
            )}
            {badTask && (
              <button
                type="button"
                onClick={() => onOpenTask(badTask.id)}
                className="px-3 py-2 rounded-lg border border-[#E4E7EC] bg-white text-xs font-semibold text-[#475467] hover:bg-[#F9FAFB]"
              >
                Inspect Recovery Run
              </button>
            )}
          </div>
        );

      case "evidence_export":
        return (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={downloading}
              onClick={handleExport}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
            >
              {downloading ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Download className="w-3.5 h-3.5" />
              )}
              {downloading ? "Downloading…" : "Download Evidence Bundle (.json)"}
            </button>
            <button
              type="button"
              onClick={() => onNavigate("audit")}
              className="px-3 py-2 rounded-lg border border-[#E4E7EC] bg-white text-xs font-semibold text-[#475467] hover:bg-[#F9FAFB]"
            >
              Open Audit Ledger
            </button>
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <div className="space-y-6">
      <div className="page-intro">
        <div className="min-w-0 max-w-2xl">
          <p className="eyebrow">GUIDED VERIFICATION · UNDER 4 MINUTES</p>
          <h2>Judge Mode</h2>
          <p>
            Walk through verified identity, autonomous discovery, signed handoffs,
            mandatory human approval, all three mandatory attacks, and evidence export.
            Progress is derived directly from persisted backend records.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            disabled={Boolean(activeTask)}
            onClick={onOpenFresh}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[#D0D5DD] bg-white text-xs font-semibold text-[#101828] hover:bg-[#F9FAFB] disabled:opacity-45"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Fresh Demo Reset
          </button>
          <span className="session-label font-mono">
            Session {judge.session_id.slice(0, 8)}
          </span>
        </div>
      </div>

      {/* Progress Banner */}
      <section
        aria-label="Judge Mode progress"
        className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs space-y-3"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            {judge.ready_for_verdict ? (
              <ShieldCheck className="w-5 h-5 text-emerald-600 shrink-0" />
            ) : (
              <ShieldAlert className="w-5 h-5 text-indigo-600 shrink-0" />
            )}
            <div>
              <h3 className="text-[15px] font-bold text-[#101828]">
                {judge.ready_for_verdict
                  ? "All 9 walkthrough checks completed"
                  : `Step ${judge.current_step} of ${judge.total_steps} in progress`}
              </h3>
              <p className="text-xs text-[#667085]">
                Refresh this page anytime — state persists in SQLite. Human approval is never bypassed.
              </p>
            </div>
          </div>
          <div className="text-right">
            <span className="text-2xl font-bold tabular-nums text-[#101828]">
              {judge.completed_count}
              <span className="text-[#98A2B3] text-base font-semibold">
                /{judge.total_steps}
              </span>
            </span>
            <span className="block text-[11px] font-semibold text-[#667085]">
              {judge.percent_complete}% verified
            </span>
          </div>
        </div>
        <div
          role="progressbar"
          aria-valuenow={judge.percent_complete}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-label="Judge Mode completion"
          className="h-2.5 w-full rounded-full bg-[#EEF2F6] overflow-hidden"
        >
          <motion.div
            initial={false}
            animate={{ width: `${judge.percent_complete}%` }}
            transition={{ duration: 0.35, ease: "easeOut" }}
            className={`h-full rounded-full ${
              judge.ready_for_verdict ? "bg-emerald-600" : "bg-indigo-600"
            }`}
          />
        </div>
        {activeTask && (
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs text-amber-900 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">
            <span>
              <strong>Active task:</strong>{" "}
              {activeTask.status === "AWAITING_APPROVAL"
                ? "Verified proposal awaiting explicit operator decision."
                : `Agents collaborating (${activeTask.step}, attempt ${activeTask.attempt})…`}
            </span>
            <div className="flex flex-wrap items-center gap-1.5">
              {activeTask.status === "AWAITING_APPROVAL" && (
                <>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onApproveTask(activeTask.id)}
                    className="px-2.5 py-1 rounded-md bg-emerald-600 text-white font-semibold hover:bg-emerald-700 disabled:opacity-45"
                  >
                    Approve Proposal
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onOpenReject(activeTask.id)}
                    className="px-2.5 py-1 rounded-md border border-red-200 bg-white text-red-700 font-semibold hover:bg-red-50 disabled:opacity-45"
                  >
                    Reject
                  </button>
                </>
              )}
              <button
                type="button"
                onClick={() => onStopTask(activeTask.id)}
                className="px-2.5 py-1 rounded-md border border-amber-300 bg-white text-amber-900 font-semibold hover:bg-amber-100"
              >
                Stop Task
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Competition Scorecard */}
      <section aria-label="Competition scorecard" className="space-y-2.5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h3 className="text-[15px] font-bold text-[#101828]">
            Competition Scorecard
          </h3>
          <span className="text-xs text-[#667085]">
            Computed live from persisted session records · zero hardcoded outcomes
          </span>
        </div>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <ScoreCard
            label="Verified Identities"
            value={`${scorecard.verified_identities}/${scorecard.total_identities}`}
            sub="Ed25519 enrolment proofs"
            tone="ok"
          />
          <ScoreCard
            label="Signatures Checked"
            value={scorecard.signatures_checked}
            sub={scorecard.signature_breakdown}
            tone="neutral"
          />
          <ScoreCard
            label="Attacks Contained"
            value={`${scorecard.attacks_contained}/${scorecard.attacks_total}`}
            sub={`${scorecard.blocked_incidents} total incidents logged`}
            tone={scorecard.attacks_contained === 3 ? "ok" : "neutral"}
          />
          <ScoreCard
            label="Fake Trust Gained"
            value={scorecard.fake_trust_gained}
            sub="Unapproved / outsider gain"
            tone={scorecard.fake_trust_gained === 0 ? "ok" : "danger"}
          />
          <ScoreCard
            label="Recovery Attempts"
            value={scorecard.recovery_attempts}
            sub="Bounded automatic retries"
            tone="neutral"
          />
          <ScoreCard
            label="Successful Recoveries"
            value={scorecard.successful_recoveries}
            sub="Verified replacement proposals"
            tone={scorecard.successful_recoveries > 0 ? "ok" : "neutral"}
          />
          <ScoreCard
            label="Human Decisions"
            value={scorecard.human_decisions}
            sub="Approvals, rejects, stops, quarantines"
            tone="neutral"
          />
          <ScoreCard
            label="Evidence Export"
            value={scorecard.evidence_exported ? "Signed" : "Ready"}
            sub={
              scorecard.evidence_exported
                ? `${scorecard.evidence_exports_count} download(s) · key ${scorecard.network_fingerprint || "local"}`
                : `Key ${scorecard.network_fingerprint || "local"} · offline verifier ready`
            }
            tone={scorecard.evidence_exported ? "ok" : "neutral"}
          />
        </div>
      </section>

      {/* 9-Step Guided Checklist */}
      <section aria-label="Guided 9-step walkthrough" className="space-y-3">
        {judge.steps.map((step) => {
          const isExpanded = expandedId === step.id;
          const isCurrent =
            step.number === judge.current_step && step.status !== "completed";
          return (
            <article
              key={step.id}
              aria-current={isCurrent ? "step" : undefined}
              className={`bg-white rounded-xl border transition shadow-xs ${
                step.status === "completed"
                  ? "border-emerald-200"
                  : step.status === "attention"
                    ? "border-amber-300"
                    : isCurrent
                      ? "border-indigo-300 ring-1 ring-indigo-100"
                      : "border-[#E4E7EC]"
              }`}
            >
              <button
                type="button"
                aria-expanded={isExpanded}
                aria-controls={`judge-panel-${step.id}`}
                onClick={() => setExpandedId(isExpanded ? "" : step.id)}
                className="w-full px-5 py-4 flex items-center gap-3.5 text-left"
              >
                <StepIcon status={step.status} number={step.number} />
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-[11px] font-semibold text-[#667085]">
                      STEP {step.number}
                    </span>
                    <StatusBadge status={stepBadge(step.status)} />
                  </div>
                  <h4 className="text-[14.5px] font-bold text-[#101828] mt-0.5">
                    {step.title}
                  </h4>
                  {!isExpanded && (
                    <p className="text-xs text-[#667085] truncate mt-0.5">
                      {step.proof}
                    </p>
                  )}
                </div>
                {isExpanded ? (
                  <ChevronUp className="w-4 h-4 text-[#667085] shrink-0" />
                ) : (
                  <ChevronDown className="w-4 h-4 text-[#667085] shrink-0" />
                )}
              </button>

              {isExpanded && (
                <div
                  id={`judge-panel-${step.id}`}
                  className="px-5 pb-5 pt-1 border-t border-[#F2F4F7] space-y-4"
                >
                  <p className="text-[13px] text-[#475467]">{step.description}</p>
                  <div className="grid md:grid-cols-2 gap-3 text-xs">
                    <DetailBox label="Expected Result" value={step.expected} />
                    <DetailBox label="Actual Result" value={step.actual} />
                    <DetailBox label="Current Proof" value={step.proof} mono />
                    <DetailBox
                      label="Trust Before / After"
                      value={step.trust_delta}
                      mono
                    />
                  </div>
                  {step.id === "evidence_export" && (
                    <div className="rounded-lg border border-indigo-200 bg-indigo-50/70 px-3.5 py-2.5 text-xs space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <strong className="text-indigo-950">
                          Offline Verification (Zero Network Required)
                        </strong>
                        {scorecard.network_fingerprint && (
                          <span className="font-mono text-[11px] bg-white border border-indigo-200 text-indigo-800 px-2 py-0.5 rounded-md">
                            Network key: {scorecard.network_fingerprint}
                          </span>
                        )}
                      </div>
                      <pre className="font-mono text-[11px] bg-[#0F172A] text-emerald-300 rounded-md px-2.5 py-2 overflow-x-auto">
                        {scorecard.verify_command ||
                          `python3 scripts/verify_evidence.py relay-evidence-${judge.session_id.slice(0, 8)}.json`}
                      </pre>
                      <p className="text-[11px] text-indigo-900/80">
                        {scorecard.evidence_note}
                      </p>
                    </div>
                  )}
                  <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                    {renderPrimaryAction(step)}
                    <button
                      type="button"
                      onClick={() =>
                        step.id === "inspect_identity" && step.evidence_ref
                          ? onInspectPassport(step.evidence_ref)
                          : step.task_id
                            ? onOpenTask(step.task_id)
                            : onNavigate(step.evidence_route)
                      }
                      className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline"
                    >
                      View detailed evidence
                      <ExternalLink className="w-3 h-3" />
                    </button>
                  </div>
                </div>
              )}
            </article>
          );
        })}
      </section>
      {/* Bonus Advanced Attacks (Phase 4) */}
      <section aria-label="Advanced attacks" className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs space-y-3">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h3 className="text-[15px] font-bold text-[#101828]">
              Bonus Adversarial Checks (Attacks 4 &amp; 5)
            </h3>
            <p className="text-xs text-[#667085]">
              Beyond the three mandatory attacks: test coordinated collusion and late cheating with Ed25519 key rotation &amp; revocation.
            </p>
          </div>
          <span className="font-mono text-xs font-semibold text-indigo-700 bg-indigo-50 border border-indigo-200 px-2.5 py-1 rounded-full">
            {judge.advanced_attacks?.contained ?? 0}/{judge.advanced_attacks?.total ?? 2} contained
          </span>
        </div>
        <div className="grid md:grid-cols-2 gap-3">
          <div className="rounded-xl border border-[#E4E7EC] bg-[#FAFBFD] p-4 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <strong className="text-sm text-[#101828]">Attack 4 · Collusion</strong>
              <StatusBadge status={judge.advanced_attacks?.collusion?.outcome || "READY"} />
            </div>
            <p className="text-xs text-[#475467]">
              Two approved agents share owner <em>Guild Alpha</em>, praise each other (+0), and try to rubber-stamp BK-17.
            </p>
            <button
              type="button"
              disabled={Boolean(activeTask) || busy}
              onClick={() => onRunScenarioStay("collusion")}
              className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
            >
              Run Collusion Attack
            </button>
          </div>
          <div className="rounded-xl border border-[#E4E7EC] bg-[#FAFBFD] p-4 space-y-2">
            <div className="flex items-center justify-between gap-2">
              <strong className="text-sm text-[#101828]">Attack 5 · Late Cheat &amp; Key Rotation</strong>
              <StatusBadge status={judge.advanced_attacks?.late_cheat?.outcome || "READY"} />
            </div>
            <p className="text-xs text-[#475467]">
              Earns +5, cheats (-30 on <code>schedule</code> only), rotates key <code>v1 → v2</code>, rejects revoked <code>v1</code> signatures.
            </p>
            <button
              type="button"
              disabled={Boolean(activeTask) || busy || Boolean(judge.advanced_attacks?.late_cheat && judge.advanced_attacks.late_cheat.stage !== "baseline")}
              onClick={() => onRunScenarioStay("late-cheat")}
              className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45"
            >
              {judge.advanced_attacks?.late_cheat?.stage === "baseline" ? "Continue After Baseline Approval" : "Prepare Late-Cheat Baseline"}
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}

function stepBadge(status: JudgeStep["status"]): string {
  if (status === "completed") return "VERIFIED";
  if (status === "in_progress") return "RUNNING";
  if (status === "attention") return "WATCH";
  return "READY";
}

function StepIcon({
  status,
  number,
}: {
  status: JudgeStep["status"];
  number: number;
}) {
  if (status === "completed") {
    return (
      <span className="w-8 h-8 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-700 grid place-items-center shrink-0">
        <CheckCircle2 className="w-4 h-4" />
      </span>
    );
  }
  if (status === "in_progress") {
    return (
      <span className="w-8 h-8 rounded-full bg-indigo-50 border border-indigo-200 text-indigo-700 grid place-items-center shrink-0 font-mono text-xs font-bold">
        {number}
      </span>
    );
  }
  if (status === "attention") {
    return (
      <span className="w-8 h-8 rounded-full bg-amber-50 border border-amber-200 text-amber-700 grid place-items-center shrink-0">
        <AlertTriangle className="w-4 h-4" />
      </span>
    );
  }
  return (
    <span className="w-8 h-8 rounded-full bg-[#F9FAFB] border border-[#E4E7EC] text-[#667085] grid place-items-center shrink-0">
      <Circle className="w-3.5 h-3.5" />
    </span>
  );
}

function DetailBox({
  label,
  value,
  mono,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="rounded-lg border border-[#E4E7EC] bg-[#FAFBFD] px-3 py-2.5">
      <div className="text-[10.5px] font-semibold uppercase tracking-wide text-[#667085] mb-1">
        {label}
      </div>
      <div
        className={`text-[#101828] break-words ${
          mono ? "font-mono text-[11.5px]" : "text-xs"
        }`}
      >
        {value}
      </div>
    </div>
  );
}

function ScoreCard({
  label,
  value,
  sub,
  tone,
}: {
  label: string;
  value: string | number;
  sub: string;
  tone: "ok" | "neutral" | "warn" | "danger";
}) {
  const accent =
    tone === "ok"
      ? "border-t-emerald-500"
      : tone === "danger"
        ? "border-t-red-500"
        : tone === "warn"
          ? "border-t-amber-500"
          : "border-t-indigo-400";
  const valueCls =
    tone === "ok"
      ? "text-emerald-700"
      : tone === "danger"
        ? "text-red-700"
        : tone === "warn"
          ? "text-amber-700"
          : "text-[#101828]";
  return (
    <div
      className={`rounded-xl bg-white border border-[#E4E7EC] border-t-2 ${accent} p-4 shadow-xs min-w-0`}
    >
      <div className="text-[11px] font-semibold text-[#667085]">{label}</div>
      <div
        className={`text-[22px] font-bold tracking-tight tabular-nums leading-snug mt-1 ${valueCls}`}
      >
        {value}
      </div>
      <div className="text-[11px] text-[#667085] mt-1 leading-snug break-words">
        {sub}
      </div>
    </div>
  );
}

import { CheckCircle2, Plus, ShieldCheck, XCircle } from "lucide-react";
import { motion } from "motion/react";
import { LabMatrix } from "../components/LabMatrix";
import { StatusBadge } from "../components/StatusBadge";
import type { RelayState, RelayTask, TaskEvent } from "../types/relay";

export function WorkspacePage({
  state,
  draft,
  setDraft,
  selectedTask,
  onSelectTask,
  onStartTask,
  onStep,
  onApprove,
  onOpenReject,
  onStop,
  onOpenSamples,
  onOpenRegister,
  onOpenPassport,
  onOpenEvent,
}: {
  state: RelayState;
  draft: { activity: string; seats: number; allowed: string[]; manual: boolean };
  setDraft: (d: { activity: string; seats: number; allowed: string[]; manual: boolean }) => void;
  selectedTask: RelayTask | null;
  onSelectTask: (id: string) => void;
  onStartTask: () => void;
  onStep: (id: string) => void;
  onApprove: (id: string) => void;
  onOpenReject: (id: string) => void;
  onStop: (id: string) => void;
  onOpenSamples: () => void;
  onOpenRegister: () => void;
  onOpenPassport: (id: string) => void;
  onOpenEvent: (ev: TaskEvent) => void;
}) {
  const t = selectedTask;
  const isRun = t?.status === "RUNNING";
  const isWait = t?.status === "AWAITING_APPROVAL";
  const isActive = isRun || isWait;
  const anyActive = state.tasks.some(
    (x) => x.status === "RUNNING" || x.status === "AWAITING_APPROVAL"
  );
  const minScore = state.policy.min_score;

  const acceptedActors = new Set(
    Object.values(t?.accepted || {}).map((a) => a.body.actor)
  );
  const blockedActors = new Set(t?.blocked || []);
  const assignedActor = t?.assignment?.actor || null;

  const roster = Object.values(state.agents).filter(
    (a) => a.handler !== "review" && (a.handler !== "fault" || t?.bad)
  );

  const lastVerify = [...(t?.artifacts || [])]
    .reverse()
    .find((a) => a.body.step === "verify")?.body?.output;
  const taskTrust = t
    ? state.trust_events.filter((te) => te.task_id === t.id)
    : [];

  const prop = t?.accepted?.schedule?.body?.output || t?.proposal?.body?.output;
  let headline = "Ready for a request";
  let bannerCls = "bg-[#F9FAFB] border-[#E4E7EC]";
  if (t) {
    if (t.status === "COMPLETED") {
      headline = prop?.room
        ? `Approved: Lab ${prop.room} at ${prop.slot}`
        : "Approved: No suitable room";
      bannerCls = "bg-emerald-50 border-emerald-200";
    } else if (t.status === "AWAITING_APPROVAL") {
      headline = prop?.room
        ? `Recommended: Lab ${prop.room} at ${prop.slot}`
        : "Verified: No suitable room (NO_FIT)";
      bannerCls = "bg-emerald-50 border-emerald-200";
    } else if (t.status === "RUNNING") {
      headline = assignedActor
        ? `Waiting on ${state.agents[assignedActor]?.name || assignedActor} (${t.step})`
        : `Coordinating step: ${t.step}`;
      bannerCls = "bg-indigo-50 border-indigo-200";
    } else if (t.status === "NEEDS_CLARIFICATION") {
      headline = "Clarification required before scheduling";
      bannerCls = "bg-amber-50 border-amber-200";
    } else {
      headline = `${t.status.replaceAll("_", " ")}${t.rejection_reason ? ` — ${t.rejection_reason}` : ""}`;
      bannerCls = "bg-red-50 border-red-200";
    }
  }

  const toggleSlot = (slot: string) => {
    const next = draft.allowed.includes(slot)
      ? draft.allowed.filter((s) => s !== slot)
      : [...draft.allowed, slot].sort();
    setDraft({ ...draft, allowed: next });
  };

  return (
    <div className="space-y-5">
      <div className="page-intro"><div><p className="eyebrow">COLLABORATION</p><h2>From request to recommendation.</h2><p>Follow each handoff, inspect the evidence, and make the final call.</p></div><span className="session-label">{state.tasks.length} runs this session</span></div>
      <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs">
        <form
          className="grid sm:grid-cols-2 2xl:grid-cols-[minmax(180px,1.8fr)_96px_auto_auto_auto] gap-3.5 items-end"
          onSubmit={(e) => {
            e.preventDefault();
            onStartTask();
          }}
        >
          <div>
            <label
              htmlFor="ws-activity"
              className="block text-xs font-semibold text-[#475467] mb-1"
            >
              Workshop Activity Request
            </label>
            <input
              id="ws-activity"
              type="text"
              required
              maxLength={400}
              value={draft.activity}
              onChange={(e) => setDraft({ ...draft, activity: e.target.value })}
              className="w-full rounded-lg border border-[#D0D5DD] px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label
              htmlFor="ws-seats"
              className="block text-xs font-semibold text-[#475467] mb-1"
            >
              Students
            </label>
            <input
              id="ws-seats"
              type="number"
              required
              min={1}
              max={500}
              value={draft.seats}
              onChange={(e) =>
                setDraft({ ...draft, seats: Number(e.target.value) })
              }
              className="w-full rounded-lg border border-[#D0D5DD] px-3 py-2 text-sm tabular-nums"
            />
          </div>
          <div>
            <div className="text-xs font-semibold text-[#475467] mb-1">
              Monday Slots
            </div>
            <div className="flex gap-1.5">
              {["09:00", "10:00", "11:00"].map((slot) => {
                const active = draft.allowed.includes(slot);
                return (
                  <button
                    key={slot}
                    type="button"
                    aria-pressed={active}
                    onClick={() => toggleSlot(slot)}
                    className={`px-2.5 py-2 rounded-lg border font-mono text-xs font-semibold transition ${
                      active
                        ? "bg-indigo-50 border-indigo-600 text-indigo-700"
                        : "bg-white border-[#D0D5DD] text-[#475467] hover:bg-[#F9FAFB]"
                    }`}
                  >
                    {slot}
                  </button>
                );
              })}
            </div>
          </div>
          <label className="inline-flex items-center gap-2 h-[38px] px-3 rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] text-xs font-semibold text-[#475467] cursor-pointer whitespace-nowrap">
            <input
              type="checkbox"
              checked={draft.manual}
              onChange={(e) => setDraft({ ...draft, manual: e.target.checked })}
              className="accent-indigo-600"
            />
            Step mode
          </label>
          <button
            type="submit"
            disabled={anyActive}
            className="h-[38px] px-4 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-45 whitespace-nowrap"
          >
            Start run →
          </button>
        </form>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-[#667085]">
          <span>
            Relay discovers agents automatically via Ed25519 identity, capability, permission, and trust ≥ {minScore}.
          </span>
          <div className="flex w-full min-w-0 flex-col items-stretch gap-2 sm:w-auto sm:flex-row sm:items-center">
            <button
              type="button"
              onClick={onOpenSamples}
              className="px-2.5 py-1 rounded-md border border-[#E4E7EC] text-[11.5px] font-semibold text-[#475467] hover:bg-[#F9FAFB]"
            >
              Load R1–R7 Sample
            </button>
            {state.tasks.length > 1 && (
              <select
                value={t?.id || ""}
                onChange={(e) => onSelectTask(e.target.value)}
                aria-label="Select task run"
                className="w-full min-w-0 max-w-full rounded-md border border-[#D0D5DD] bg-white px-2 py-1 text-[11.5px] sm:w-auto sm:max-w-[340px]"
              >
                {state.tasks.map((tk) => (
                  <option key={tk.id} value={tk.id}>
                    {tk.request.text.slice(0, 24)}
                    {tk.bad ? " [bad-work]" : ""} · {tk.request.seats} seats · {tk.status}
                  </option>
                ))}
              </select>
            )}
          </div>
        </div>
      </section>

      <div className="grid 2xl:grid-cols-[240px_minmax(0,1.6fr)_310px] gap-4 items-start">
        {/* LEFT: Collaborators */}
        <section className="bg-white border border-[#E4E7EC] rounded-xl p-4 shadow-xs">
          <div className="flex items-center justify-between gap-2 mb-3">
            <div>
              <h2 className="text-sm font-bold text-[#101828]">Collaborators</h2>
              <p className="text-[11.5px] text-[#667085]">
                Click for Trust Passport
              </p>
            </div>
            <button
              type="button"
              onClick={onOpenRegister}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-md border border-[#E4E7EC] text-[11px] font-semibold text-[#475467] hover:bg-[#F9FAFB]"
            >
              <Plus className="w-3 h-3" /> Register
            </button>
          </div>
          <div className="divide-y divide-[#E4E7EC]">
            {roster.map((a) => {
              const sc = a.scores[a.skill] ?? 0;
              const isBlocked = blockedActors.has(a.id);
              const isActiveActor =
                assignedActor === a.id || acceptedActors.has(a.id);
              const note = a.quarantined
                ? "Quarantined"
                : isBlocked
                  ? "Excluded on retry"
                  : assignedActor === a.id
                    ? "Active now"
                    : acceptedActors.has(a.id)
                      ? "Verified contribution"
                      : a.handler === "fault"
                        ? "Bad-work test"
                        : a.skill;
              return (
                <button
                  key={a.id}
                  type="button"
                  onClick={() => onOpenPassport(a.id)}
                  className={`w-full py-2.5 px-2 rounded-lg flex items-center gap-2.5 text-left transition ${
                    isBlocked
                      ? "bg-red-50"
                      : isActiveActor
                        ? "bg-indigo-50"
                        : "hover:bg-[#F9FAFB]"
                  }`}
                >
                  <span
                    className={`w-8 h-8 rounded-lg font-bold text-xs grid place-items-center shrink-0 ${
                      a.handler === "fault"
                        ? "bg-red-100 text-red-700"
                        : a.skill === "schedule"
                          ? "bg-emerald-100 text-emerald-700"
                          : a.skill === "verify"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-indigo-100 text-indigo-700"
                    }`}
                  >
                    {a.name[0]}
                  </span>
                  <span className="flex-1 min-w-0">
                    <span className="flex items-center gap-1 font-semibold text-[13px] text-[#101828]">
                      {a.name}
                      {a.approved && (
                        <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                      )}
                    </span>
                    <span className="block text-[11px] text-[#667085] truncate">
                      {note}
                    </span>
                  </span>
                  <span
                    className={`text-sm font-bold tabular-nums ${
                      sc < minScore ? "text-red-600" : "text-[#101828]"
                    }`}
                  >
                    {sc}
                  </span>
                </button>
              );
            })}
          </div>
        </section>

        {/* CENTER: Proposal & Timeline */}
        <section className="bg-white border border-[#E4E7EC] rounded-xl p-5 shadow-xs">
          <div className="flex items-center justify-between gap-2 mb-3">
            <div>
              <h2 className="text-[15px] font-bold text-[#101828]">
                Collaboration Timeline
              </h2>
              <p className="text-xs text-[#667085]">
                {t
                  ? `Task ${t.id.slice(0, 10)} · Click any event for signed evidence`
                  : "No task selected"}
              </p>
            </div>
            <StatusBadge status={t?.status || "READY"} />
          </div>

          {t ? (
            <>
              <PipelineStepper task={t} />
              <div className={`rounded-xl border p-4 mb-4 ${bannerCls}`}>
                <h3 className="text-lg font-bold tracking-tight text-[#101828]">
                  {headline}
                </h3>
                <p className="text-xs text-[#475467] mt-1">
                  {t.request.text} · <strong>{t.request.seats} seats</strong> · Slots:{" "}
                  <span className="font-mono">{t.request.allowed.join(", ")}</span> ·
                  Attempt <strong>{t.attempt}</strong>
                  {t.bad && (
                    <span className="ml-2 inline-flex whitespace-nowrap px-2 py-0.5 rounded-full text-[10.5px] font-semibold bg-amber-100 text-amber-800 border border-amber-200">
                      Bad-Work Test
                    </span>
                  )}
                </p>
                {isActive && (
                  <div className="flex flex-wrap gap-2 mt-3">
                    {isRun && t.manual && (
                      <button
                        type="button"
                        onClick={() => onStep(t.id)}
                        className="px-3.5 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
                      >
                        Next Step →
                      </button>
                    )}
                    {isWait && (
                      <>
                        <button
                          type="button"
                          onClick={() => onApprove(t.id)}
                          className="px-3.5 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
                        >
                          Approve Recommendation
                        </button>
                        <button
                          type="button"
                          onClick={() => onOpenReject(t.id)}
                          className="px-3.5 py-1.5 rounded-lg bg-white border border-[#D0D5DD] text-[#101828] text-xs font-semibold hover:bg-[#F9FAFB]"
                        >
                          Reject with Reason
                        </button>
                      </>
                    )}
                    <button
                      type="button"
                      onClick={() => onStop(t.id)}
                      className="px-3.5 py-1.5 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs font-semibold hover:bg-red-100"
                    >
                      Stop Task
                    </button>
                  </div>
                )}
              </div>

              <div className="divide-y divide-[#E4E7EC]">
                {t.events
                  .map((ev, i) => ({ ev, i }))
                  .reverse()
                  .map(({ ev, i }) => (
                    <motion.button
                      key={ev.id}
                      type="button"
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.16 }}
                      onClick={() => onOpenEvent(ev)}
                      className="w-full py-3 px-2 rounded-lg hover:bg-[#F9FAFB] flex items-start gap-3 text-left"
                    >
                      <span
                        className={`w-6 h-6 rounded-full text-[11px] font-bold grid place-items-center shrink-0 mt-0.5 ${
                          ev.kind === "ok"
                            ? "bg-emerald-100 text-emerald-700"
                            : ev.kind === "warn"
                              ? "bg-red-100 text-red-700"
                              : "bg-indigo-100 text-indigo-700"
                        }`}
                      >
                        {ev.kind === "ok" ? "✓" : ev.kind === "warn" ? "!" : i + 1}
                      </span>
                      <span className="flex-1 min-w-0">
                        <strong className="block text-[13px] text-[#101828]">
                          {ev.title}
                        </strong>
                        <span className="block text-xs text-[#667085] break-words">
                          {ev.detail}
                        </span>
                      </span>
                      <span className="font-mono text-[11px] text-[#667085] whitespace-nowrap pt-0.5">
                        {new Date(ev.time).toLocaleTimeString("en-GB")}
                      </span>
                    </motion.button>
                  ))}
              </div>
            </>
          ) : (
            <div className="py-12 text-center">
              <h3 className="text-[15px] font-semibold text-[#101828] mb-1">
                Ready to coordinate a task
              </h3>
              <p className="text-xs text-[#667085] max-w-sm mx-auto mb-4">
                Submit a robotics request above or enable Step mode to pause after Scout completes and press Stop.
              </p>
              <button
                type="button"
                onClick={onOpenSamples}
                className="px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
              >
                Browse 7 Sample Requests
              </button>
            </div>
          )}
        </section>

        {/* RIGHT: Matrix, Verification, Trust */}
        <div className="space-y-4">
          <section className="bg-white border border-[#E4E7EC] rounded-xl p-4 shadow-xs">
            <div className="flex items-center justify-between mb-2.5">
              <h3 className="text-sm font-bold text-[#101828]">
                Lab Schedule Matrix
              </h3>
              <span className="text-[11px] text-[#667085]">Demo Monday</span>
            </div>
            <LabMatrix catalogue={state.catalogue} task={t} />
            <p className="text-[11px] text-[#667085] mt-2">
              Existing: BK-17 (A 09:00), BK-18 (B 10:00). Green = fit, Red = conflict.
            </p>
          </section>

          <section className="bg-white border border-[#E4E7EC] rounded-xl p-4 shadow-xs">
            <div className="flex items-center justify-between mb-2.5">
              <h3 className="text-sm font-bold text-[#101828]">
                Verification Evidence
              </h3>
              <StatusBadge
                status={
                  lastVerify ? (lastVerify.valid ? "PASSED" : "REJECTED") : "READY"
                }
              />
            </div>
            {lastVerify?.checks?.length ? (
              <div className="space-y-2">
                {lastVerify.checks.map((ck: any, idx: number) => (
                  <div
                    key={idx}
                    className={`p-2 rounded-lg border text-xs flex items-start gap-2 ${
                      ck.passed
                        ? "bg-emerald-50 border-emerald-200 text-emerald-900"
                        : "bg-red-50 border-red-200 text-red-900"
                    }`}
                  >
                    {ck.passed ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                    ) : (
                      <XCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <strong>{ck.rule}</strong>
                      <div className="text-[11px] opacity-90">{ck.detail}</div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-[#667085]">
                Auditor independently verifies capacity, equipment, slots, booking conflicts, ranking policy, and false NO_FIT claims.
              </p>
            )}
          </section>

          <section className="bg-white border border-[#E4E7EC] rounded-xl p-4 shadow-xs">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-sm font-bold text-[#101828]">Trust Impact</h3>
              <span className="text-[11px] text-[#667085]">This task</span>
            </div>
            {taskTrust.length ? (
              <div className="divide-y divide-[#E4E7EC] text-xs">
                {taskTrust.map((te) => (
                  <div
                    key={te.id}
                    className="py-1.5 flex items-center justify-between gap-2"
                  >
                    <span>
                      <strong>{te.agent_name}</strong> · {te.capability}
                    </span>
                    <strong
                      className={`tabular-nums whitespace-nowrap ${
                        te.delta >= 0 ? "text-emerald-700" : "text-red-700"
                      }`}
                    >
                      {te.previous_score} → {te.new_score} (
                      {te.delta >= 0 ? "+" : ""}
                      {te.delta})
                    </strong>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-[#667085]">
                Verified approval awards +{state.policy.reward}; bad work applies -
                {state.policy.penalty}.
              </p>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}

function PipelineStepper({ task }: { task: RelayTask }) {
  const hasInterpret = Boolean(task.accepted?.interpret);
  const hasSchedule = Boolean(task.accepted?.schedule || task.proposal);
  const hasVerify = Boolean(task.accepted?.verify);
  const recovered = task.attempt > 1;
  const stoppedOrFailed = ["STOPPED", "FAILED", "REJECTED"].includes(task.status);

  const steps = [
    {
      label: "1. Interpret",
      sub: hasInterpret ? "Scout ✓" : task.step === "interpret" ? "Active" : "Waiting",
      state: hasInterpret
        ? "done"
        : task.status === "RUNNING" && task.step === "interpret"
          ? "active"
          : task.status === "NEEDS_CLARIFICATION"
            ? "warn"
            : "idle",
    },
    {
      label: "2. Schedule",
      sub: recovered
        ? `Retry #${task.attempt}`
        : hasSchedule
          ? "Proposed"
          : task.step === "schedule"
            ? "Active"
            : "Waiting",
      state: task.accepted?.schedule
        ? "done"
        : recovered && task.status === "RUNNING"
          ? "warn"
          : task.status === "RUNNING" && task.step === "schedule"
            ? "active"
            : hasSchedule
              ? "done"
              : "idle",
    },
    {
      label: "3. Verify",
      sub: hasVerify
        ? "Auditor ✓"
        : task.step === "verify"
          ? "Checking"
          : recovered
            ? "Caught fault"
            : "Waiting",
      state: hasVerify
        ? "done"
        : task.status === "RUNNING" && task.step === "verify"
          ? "active"
          : recovered && !hasVerify
            ? "warn"
            : "idle",
    },
    {
      label: "4. Approval",
      sub:
        task.status === "COMPLETED"
          ? "Approved"
          : task.status === "AWAITING_APPROVAL"
            ? "Your turn"
            : stoppedOrFailed
              ? task.status.replaceAll("_", " ")
              : "Pending",
      state:
        task.status === "COMPLETED"
          ? "done"
          : task.status === "AWAITING_APPROVAL"
            ? "active"
            : stoppedOrFailed
              ? "error"
              : "idle",
    },
  ];

  const clsMap: Record<string, string> = {
    done: "bg-emerald-50 border-emerald-200 text-emerald-800",
    active: "bg-indigo-50 border-indigo-300 text-indigo-800 ring-2 ring-indigo-500/15",
    warn: "bg-amber-50 border-amber-300 text-amber-800",
    error: "bg-red-50 border-red-200 text-red-800",
    idle: "bg-[#F9FAFB] border-[#E4E7EC] text-[#667085]",
  };

  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-4" aria-label="Task pipeline progress">
      {steps.map((s) => (
        <div
          key={s.label}
          className={`rounded-lg border px-2.5 py-2 transition ${clsMap[s.state]}`}
        >
          <div className="flex items-center gap-1.5 text-[11.5px] font-bold">
            {s.state === "active" && (
              <span className="w-2 h-2 rounded-full bg-indigo-600 animate-pulse shrink-0" />
            )}
            <span className="truncate">{s.label}</span>
          </div>
          <div className="text-[10.5px] opacity-80 truncate">{s.sub}</div>
        </div>
      ))}
    </div>
  );
}

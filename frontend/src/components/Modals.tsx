import { X } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import type { Catalogue, RelayState, RelayTask, TaskEvent } from "../types/relay";
import { LabMatrix } from "./LabMatrix";
import { StatusBadge } from "./StatusBadge";
import { useDialog } from "../hooks/useDialog";

function ModalFrame({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const dialogRef = useDialog(true, onClose);
  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.15 }}
      onClick={onClose}
      className="fixed inset-0 z-70 flex items-center justify-center p-4 bg-[#101828]/50 backdrop-blur-[2px]"
    >
      <motion.div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        ref={dialogRef}
        initial={{ opacity: 0, scale: 0.96, y: 10 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.18, ease: "easeOut" }}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[640px] max-h-[86vh] bg-white rounded-2xl border border-[#E4E7EC] shadow-2xl flex flex-col overflow-hidden"
      >
        <div className="px-5 py-4 border-b border-[#E4E7EC] flex items-center justify-between gap-3">
          <h2 className="text-[15.5px] font-bold text-[#101828]">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="w-8 h-8 rounded-lg border border-[#E4E7EC] grid place-items-center text-[#475467] hover:bg-[#F9FAFB]"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-5 overflow-y-auto">{children}</div>
      </motion.div>
    </motion.div>
  );
}

export function RegisterAgentModal({
  minScore,
  onClose,
  onSubmit,
}: {
  minScore: number;
  onClose: () => void;
  onSubmit: (body: {
    name: string;
    owner: string;
    capability: string;
    description: string | null;
  }) => Promise<boolean>;
}) {
  const [name, setName] = useState("");
  const [owner, setOwner] = useState("");
  const [capability, setCapability] = useState("schedule");
  const [description, setDescription] = useState("");
  const [pending, setPending] = useState(false);
  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; };
  }, []);

  return (
    <ModalFrame title="Register a Local AI Agent" onClose={onClose}>
      <form
        className="space-y-3.5"
        onSubmit={async (e) => {
          e.preventDefault();
          if (pending) return;
          setPending(true);
          const saved = await onSubmit({
            name: name.trim(),
            owner: owner.trim(),
            capability,
            description: description.trim() || null,
          });
          if (!mountedRef.current) return;
          setPending(false);
          if (saved) onClose();
        }}
      >
        <div>
          <label htmlFor="register-name" className="block text-xs font-semibold text-[#475467] mb-1">
            Agent Display Name
          </label>
          <input
            id="register-name"
            type="text"
            required
            minLength={2}
            maxLength={35}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="e.g. Lab Planner 2"
            className="w-full rounded-lg border border-[#D0D5DD] px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="register-owner" className="block text-xs font-semibold text-[#475467] mb-1">
            Owner / Operator (simulated local approval)
          </label>
          <input
            id="register-owner"
            type="text"
            required
            minLength={2}
            maxLength={35}
            value={owner}
            onChange={(e) => setOwner(e.target.value)}
            placeholder="e.g. Robotics Dept"
            className="w-full rounded-lg border border-[#D0D5DD] px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label htmlFor="register-capability" className="block text-xs font-semibold text-[#475467] mb-1">
            Capability
          </label>
          <select
            id="register-capability"
            value={capability}
            onChange={(e) => setCapability(e.target.value)}
            className="w-full rounded-lg border border-[#D0D5DD] px-3 py-2 text-sm bg-white"
          >
            <option value="schedule">schedule — Room &amp; timetable planning</option>
            <option value="interpret">interpret — Request understanding</option>
            <option value="verify">verify — Independent proposal auditing</option>
            <option value="review">review — Evidence comments only</option>
          </select>
        </div>
        <div>
          <label htmlFor="register-description" className="block text-xs font-semibold text-[#475467] mb-1">
            Description (optional)
          </label>
          <textarea
            id="register-description"
            maxLength={180}
            rows={2}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Short capability description."
            className="w-full rounded-lg border border-[#D0D5DD] px-3 py-2 text-sm"
          />
        </div>
        <p className="text-xs text-[#667085]">
          Generates a unique local Ed25519 key pair, verifies a one-time challenge-response signature, and assigns baseline trust <strong>{minScore}</strong> (self-declared scores rejected).
        </p>
        <div className="flex justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="px-3.5 py-2 rounded-lg border border-[#E4E7EC] text-xs font-semibold text-[#475467]"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={pending}
            className="px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
          >
            {pending ? "Registering…" : "Approve & Register"}
          </button>
        </div>
      </form>
    </ModalFrame>
  );
}

export function RejectModal({
  onClose,
  onConfirm,
}: {
  onClose: () => void;
  onConfirm: (reason: string) => Promise<boolean>;
}) {
  const [reason, setReason] = useState("");
  const [pending, setPending] = useState(false);
  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; };
  }, []);
  return (
    <ModalFrame title="Reject Proposal" onClose={onClose}>
      <form
        className="space-y-3"
        onSubmit={async (e) => {
          e.preventDefault();
          if (!reason.trim() || pending) return;
          setPending(true);
          const saved = await onConfirm(reason.trim());
          if (!mountedRef.current) return;
          setPending(false);
          if (saved) onClose();
        }}
      >
        <p className="text-[13px] text-[#475467]">
          Explain why this recommendation is rejected. It remains stored in audit evidence without awarding trust.
        </p>
        <textarea
          aria-label="Reason for rejecting the proposal"
          required
          rows={3}
          maxLength={180}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          placeholder="e.g. Need a larger lab for equipment carts."
          className="w-full rounded-lg border border-[#D0D5DD] px-3 py-2 text-sm"
        />
        <div className="flex justify-end gap-2 pt-1">
          <button
            type="button"
            onClick={onClose}
            className="px-3.5 py-2 rounded-lg border border-[#E4E7EC] text-xs font-semibold text-[#475467]"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={pending}
            className="px-3.5 py-2 rounded-lg bg-red-600 text-white text-xs font-semibold hover:bg-red-700"
          >
            Confirm Rejection
          </button>
        </div>
      </form>
    </ModalFrame>
  );
}

export function ConfirmFreshModal({
  onClose,
  onConfirm,
}: {
  onClose: () => void;
  onConfirm: () => Promise<boolean>;
}) {
  const [pending, setPending] = useState(false);
  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; };
  }, []);
  return (
    <ModalFrame title="Start a Fresh Demo Session?" onClose={onClose}>
      <p className="text-sm text-[#475467] mb-5">
        Archives the current session in SQLite and reseeds synthetic baseline scores (Scout 84, Planner 80, Auditor 91, Reserve 72, Proxy 85). Prior evidence remains preserved locally.
      </p>
      <div className="flex justify-end gap-2">
        <button
          type="button"
          onClick={onClose}
          className="px-3.5 py-2 rounded-lg border border-[#E4E7EC] text-xs font-semibold text-[#475467]"
        >
          Cancel
        </button>
        <button
          type="button"
          disabled={pending}
          onClick={async () => {
            setPending(true);
            const saved = await onConfirm();
            if (!mountedRef.current) return;
            setPending(false);
            if (saved) onClose();
          }}
          className="px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
        >
          Start Fresh Session
        </button>
      </div>
    </ModalFrame>
  );
}

export function CatalogueModal({
  catalogue,
  task,
  onClose,
}: {
  catalogue: Catalogue;
  task: RelayTask | null;
  onClose: () => void;
}) {
  return (
    <ModalFrame title="Monday · Synthetic School Laboratory Dataset" onClose={onClose}>
      <p className="text-xs text-[#667085] mb-3">
        All records are fictional. No external calendar or booking system is connected.
      </p>
      <LabMatrix catalogue={catalogue} task={task} />
      <div className="mt-4 divide-y divide-[#E4E7EC] border border-[#E4E7EC] rounded-lg px-3 text-xs">
        {catalogue.rooms.map((r) => (
          <div key={r.id} className="py-2 flex justify-between">
            <span>
              <strong>Lab {r.id}</strong> · {r.equipment.join(", ")}
            </span>
            <strong>{r.capacity} seats</strong>
          </div>
        ))}
      </div>
      <p className="text-xs text-[#475467] mt-3">{catalogue.policy}</p>
    </ModalFrame>
  );
}

export function SampleRequestsModal({
  requests,
  onClose,
  onLoad,
}: {
  requests: Catalogue["requests"];
  onClose: () => void;
  onLoad: (q: { text: string; seats: number; allowed: string[] }) => void;
}) {
  return (
    <ModalFrame title="Load Sample Request (R1–R7)" onClose={onClose}>
      <p className="text-xs text-[#667085] mb-3">
        Expected results live only in automated tests. Agents calculate every recommendation from the synthetic dataset.
      </p>
      <div className="space-y-2">
        {requests.map((q) => (
          <button
            key={q.id}
            type="button"
            onClick={() => {
              onLoad(q);
              onClose();
            }}
            className="w-full p-3 rounded-xl border border-[#E4E7EC] hover:bg-[#F9FAFB] flex items-center gap-3 text-left"
          >
            <span className="w-9 h-9 rounded-lg bg-indigo-50 text-indigo-700 font-bold text-xs grid place-items-center shrink-0">
              {q.id}
            </span>
            <span className="flex-1 min-w-0">
              <strong className="block text-sm text-[#101828]">{q.text}</strong>
              <span className="text-xs text-[#667085]">
                {q.seats} seats · Allowed: {q.allowed.join(", ")}
              </span>
            </span>
            <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-indigo-50 text-indigo-700">
              Load
            </span>
          </button>
        ))}
      </div>
    </ModalFrame>
  );
}

export function EventDetailModal({
  event,
  state,
  onClose,
}: {
  event: TaskEvent;
  state: RelayState;
  onClose: () => void;
}) {
  const v = event.evidence;
  const checks = v?.body?.output?.checks;
  return (
    <ModalFrame title={event.title} onClose={onClose}>
      <div className="divide-y divide-[#E4E7EC] border border-[#E4E7EC] rounded-lg px-3 text-xs mb-4">
        <div className="py-2 flex justify-between gap-3">
          <span className="text-[#667085]">Detail</span>
          <strong className="text-right">{event.detail}</strong>
        </div>
        <div className="py-2 flex justify-between gap-3">
          <span className="text-[#667085]">Timestamp</span>
          <strong className="font-mono text-[11px]">{event.time}</strong>
        </div>
      </div>

      {Array.isArray(v?.candidates) && (
        <div className="mb-4">
          <h3 className="text-xs font-semibold text-[#101828] mb-2">
            Automatic Discovery Breakdown (min {v.min_score ?? 60})
          </h3>
          <div className="overflow-x-auto rounded-lg border border-[#E4E7EC]">
            <table className="w-full text-xs border-collapse">
              <thead className="bg-[#F9FAFB] text-[#667085]">
                <tr>
                  <th className="text-left p-2 border-b border-[#E4E7EC]">Agent</th>
                  <th className="text-left p-2 border-b border-[#E4E7EC]">Trust</th>
                  <th className="text-left p-2 border-b border-[#E4E7EC]">Status</th>
                  <th className="text-left p-2 border-b border-[#E4E7EC]">Notes</th>
                </tr>
              </thead>
              <tbody>
                {v.candidates.map((c: any) => (
                  <tr key={c.id} className="border-b last:border-b-0 border-[#E4E7EC]">
                    <td className="p-2 font-semibold">
                      {state.agents[c.id]?.name || c.name || c.id}
                      <div className="font-mono text-[10px] font-normal text-[#667085]">
                        {c.id}
                      </div>
                    </td>
                    <td className="p-2 font-bold tabular-nums">{c.score}</td>
                    <td className="p-2">
                      <StatusBadge
                        status={
                          c.id === v.winner
                            ? "ACCEPTED"
                            : !c.reasons?.length
                              ? "ONLINE"
                              : "OFFLINE"
                        }
                      />
                    </td>
                    <td className="p-2 text-[#475467]">
                      {c.reasons?.join(", ") ||
                        (c.id === v.winner
                          ? "Highest-ranked eligible candidate"
                          : "Eligible backup")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {Array.isArray(checks) && (
        <div className="mb-4 space-y-2">
          <h3 className="text-xs font-semibold text-[#101828]">
            Independent Auditor Checks
          </h3>
          {checks.map((ck: any, idx: number) => (
            <div
              key={idx}
              className={`p-2.5 rounded-lg border text-xs ${
                ck.passed
                  ? "bg-emerald-50 border-emerald-200 text-emerald-900"
                  : "bg-red-50 border-red-200 text-red-900"
              }`}
            >
              <strong>
                {ck.passed ? "✓" : "✕"} {ck.rule}
              </strong>
              <div className="mt-0.5">{ck.detail}</div>
            </div>
          ))}
        </div>
      )}

      {v?.signature && (
        <div className="mb-3 flex items-center gap-2 text-xs">
          <StatusBadge status="VERIFIED" />
          <span className="font-mono text-[#667085]">
            Ed25519 msg: {String(v.body?.message || "").slice(0, 14)}
          </span>
        </div>
      )}

      <details className="rounded-lg border border-[#E4E7EC] bg-[#F9FAFB] p-3">
        <summary className="text-xs font-semibold text-[#475467] cursor-pointer">
          Raw Signed Evidence JSON
        </summary>
        <pre className="mt-2 p-3 rounded-lg bg-[#0F172A] text-slate-200 font-mono text-[11px] overflow-x-auto whitespace-pre-wrap break-all">
          {JSON.stringify(v || event, null, 2)}
        </pre>
      </details>
    </ModalFrame>
  );
}

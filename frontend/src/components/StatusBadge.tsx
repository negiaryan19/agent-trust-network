export function StatusBadge({ status }: { status?: string }) {
  const s = String(status || "READY").toUpperCase();
  const styles: Record<string, string> = {
    COMPLETED: "bg-emerald-50 text-emerald-700 border-emerald-200",
    AWAITING_APPROVAL: "bg-indigo-50 text-indigo-700 border-indigo-200",
    RUNNING: "bg-amber-50 text-amber-700 border-amber-200",
    RETRYING: "bg-amber-50 text-amber-700 border-amber-200",
    NEEDS_CLARIFICATION: "bg-amber-50 text-amber-700 border-amber-200",
    REJECTED: "bg-red-50 text-red-700 border-red-200",
    STOPPED: "bg-red-50 text-red-700 border-red-200",
    FAILED: "bg-red-50 text-red-700 border-red-200",
    BLOCKED: "bg-emerald-50 text-emerald-700 border-emerald-200",
    PASSED: "bg-emerald-50 text-emerald-700 border-emerald-200",
    ACCEPTED: "bg-emerald-50 text-emerald-700 border-emerald-200",
    VERIFIED: "bg-emerald-50 text-emerald-700 border-emerald-200",
    QUARANTINED: "bg-red-50 text-red-700 border-red-200",
    ONLINE: "bg-blue-50 text-blue-700 border-blue-200",
    OFFLINE: "bg-slate-100 text-slate-600 border-slate-200",
    REJECTED_AND_PENALIZED: "bg-amber-50 text-amber-700 border-amber-200",
    LOW: "bg-emerald-50 text-emerald-700 border-emerald-200",
    WATCH: "bg-amber-50 text-amber-700 border-amber-200",
    BELOW_THRESHOLD: "bg-red-50 text-red-700 border-red-200",
  };
  const labels: Record<string, string> = {
    AWAITING_APPROVAL: "Awaiting Approval",
    NEEDS_CLARIFICATION: "Needs Clarification",
    REJECTED_AND_PENALIZED: "Rejected & Penalized",
    BELOW_THRESHOLD: "Below Threshold",
  };
  const cls = styles[s] || "bg-slate-100 text-slate-700 border-slate-200";
  const label = labels[s] || s.replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase()).replace(/([A-Z])([A-Z]+)/g, (_, a, b) => a + b.toLowerCase());
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold border whitespace-nowrap ${cls}`}
    >
      {label}
    </span>
  );
}

import {
  Activity,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  LayoutGrid,
  ListChecks,
  LogOut,
  Menu,
  Network,
  RotateCcw,
  ShieldAlert,
  Users,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState, type ReactNode } from "react";
import type { RelayState, RouteId } from "../types/relay";

const NAV_ITEMS: Array<{
  id: RouteId;
  label: string;
  section: "Platform" | "Verification & Safety";
  icon: typeof LayoutGrid;
}> = [
  { id: "overview", label: "Overview", section: "Platform", icon: LayoutGrid },
  { id: "judge", label: "Judge Mode", section: "Platform", icon: ListChecks },
  { id: "workspace", label: "Task Workspace", section: "Platform", icon: ClipboardCheck },
  { id: "network", label: "Live Network", section: "Platform", icon: Network },
  { id: "agents", label: "Agent Directory", section: "Platform", icon: Users },
  { id: "attacks", label: "Attack Lab", section: "Verification & Safety", icon: ShieldAlert },
  { id: "audit", label: "Audit & Trust", section: "Verification & Safety", icon: FileText },
];

const TITLES: Record<RouteId, { title: string; crumb: string }> = {
  overview: { title: "Overview", crumb: "Relay / Platform" },
  judge: { title: "Judge Mode", crumb: "Relay / Guided Verification" },
  workspace: { title: "Task Workspace", crumb: "Relay / Multi-Agent Collaboration" },
  network: { title: "Live Agent Network", crumb: "Relay / Topology & Handoffs" },
  agents: { title: "Agent Directory", crumb: "Relay / Verified Identities" },
  attacks: { title: "Attack Lab", crumb: "Relay / Security & Recovery" },
  audit: { title: "Audit & Trust History", crumb: "Relay / Evidence Ledger" },
};

export function AppShell({
  route,
  onNavigate,
  state,
  connected,
  liveMode = "polling",
  guestSession = false,
  busy,
  notice,
  onDismissNotice,
  onOpenCatalogue,
  onOpenFresh,
  onStopActive,
  onLogout,
  children,
}: {
  route: RouteId;
  onNavigate: (r: RouteId) => void;
  state: RelayState | null;
  connected: boolean;
  liveMode?: "sse" | "polling";
  guestSession?: boolean;
  busy: boolean;
  notice: { msg: string; kind: "error" | "success" } | null;
  onDismissNotice: () => void;
  onOpenCatalogue: () => void;
  onOpenFresh: () => void;
  onStopActive: () => void;
  onLogout?: () => void;
  children: ReactNode;
}) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const activeTask = state?.tasks.find(
    (t) => t.status === "RUNNING" || t.status === "AWAITING_APPROVAL"
  );
  const incCount = state?.incidents.length ?? 0;
  const ai = state?.ai_status;
  const meta = TITLES[route];

  useEffect(() => {
    if (!notice || notice.kind !== "success") return;
    const t = setTimeout(onDismissNotice, 4000);
    return () => clearTimeout(t);
  }, [notice, onDismissNotice]);

  useEffect(() => {
    if (!mobileOpen) return;
    const close = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [mobileOpen]);

  const handleNav = (id: RouteId) => {
    setMobileOpen(false);
    onNavigate(id);
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-[248px_minmax(0,1fr)] bg-[#F5F7FA]">
      <a href="#main-content" className="skip-link">Skip to content</a>
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-[#101828]/50 z-30 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        id="main-navigation"
        className={`relay-sidebar fixed lg:sticky top-0 left-0 h-dvh w-[248px] text-slate-200 flex flex-col border-r border-slate-800 z-40 transition-transform lg:translate-x-0 lg:visible ${
          mobileOpen ? "translate-x-0 visible" : "-translate-x-full invisible"
        }`}
      >
        <div className="px-5 py-4 border-b border-white/10 flex items-center justify-between">
          <button
            type="button"
            onClick={() => handleNav("overview")}
            className="flex items-center gap-3 text-left"
          >
            <span className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-900 to-indigo-950 border border-indigo-400/35 grid place-items-center shrink-0">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M4 13L11.5 3h5.5L9.5 13H4Z" fill="#818CF8" />
                <path d="M8.5 21L16 11h5.5L14 21H8.5Z" fill="#FFFFFF" />
                <circle cx="19" cy="5.5" r="2.2" fill="#34D399" />
              </svg>
            </span>
            <span>
              <strong className="block text-[17px] leading-tight text-white tracking-tight">
                Relay
              </strong>
              <span className="block text-[11px] text-slate-400">
                Agent Trust Network
              </span>
            </span>
          </button>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden text-slate-400 hover:text-white"
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav aria-label="Main navigation" className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {(["Platform", "Verification & Safety"] as const).map((section) => (
            <div key={section} className="mb-3">
              <div className="px-3 pb-1.5 pt-2 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                {section}
              </div>
              {NAV_ITEMS.filter((i) => i.section === section).map((item) => {
                const Icon = item.icon;
                const active = route === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleNav(item.id)}
                    aria-current={active ? "page" : undefined}
                    className={`relative w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-[13.5px] font-medium transition ${
                      active
                        ? "text-white"
                        : "text-slate-300 hover:bg-[#1D2939] hover:text-white"
                    }`}
                  >
                    {active && (
                      <motion.span
                        layoutId="activeNavPill"
                        transition={{ type: "spring", stiffness: 420, damping: 34 }}
                        className="absolute inset-0 rounded-lg bg-indigo-600/25 shadow-[inset_3px_0_0_#818cf8]"
                      />
                    )}
                    <Icon
                      className={`relative z-10 w-[17px] h-[17px] shrink-0 ${
                        active ? "text-indigo-300" : "text-slate-400"
                      }`}
                    />
                    <span className="relative z-10">{item.label}</span>
                    {item.id === "judge" && state?.judge && (
                      <span
                        className={`relative z-10 ml-auto px-2 py-0.5 rounded-full text-[10px] font-semibold tabular-nums ${
                          state.judge.ready_for_verdict
                            ? "bg-emerald-500/25 text-emerald-300"
                            : "bg-indigo-500/25 text-indigo-200"
                        }`}
                      >
                        {state.judge.completed_count}/{state.judge.total_steps}
                      </span>
                    )}
                    {item.id === "workspace" && activeTask && (
                      <span className="relative z-10 ml-auto px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/20 text-emerald-300 animate-pulse">
                        Live
                      </span>
                    )}
                    {item.id === "attacks" && incCount > 0 && (
                      <span className="relative z-10 ml-auto px-2 py-0.5 rounded-full text-[10px] font-semibold bg-red-500/25 text-red-300">
                        {incCount}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="px-4 py-4 border-t border-white/10 space-y-2.5">
          <div
            className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-white/5 border border-white/10 text-[11.5px] text-slate-200"
            title={ai?.note}
          >
            <span
              className={`w-2 h-2 rounded-full shrink-0 ${
                ai?.mode === "ai_enhanced" ? "bg-emerald-400" : "bg-indigo-400"
              }`}
            />
            <span className="truncate">
              {ai?.mode === "ai_enhanced"
                ? `AI · ${ai.model || ai.provider}`
                : "Offline · TF-IDF"}
            </span>
          </div>
          <div className="flex items-center gap-2 px-1 text-[11.5px] text-slate-400">
            <Activity
              className={`w-3.5 h-3.5 ${
                connected ? "text-emerald-400" : "text-red-400"
              }`}
            />
            <span>
              {connected
                ? `${guestSession ? "Isolated guest" : "Local workspace"} · ${liveMode === "sse" ? "Live SSE" : "Polling"}`
                : "Reconnecting to server…"}
            </span>
          </div>
          <button
            type="button"
            disabled={Boolean(activeTask)}
            onClick={onOpenFresh}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-white/5 border border-white/15 text-xs font-semibold text-slate-100 hover:bg-white/10 disabled:opacity-45 disabled:cursor-not-allowed"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Fresh demo session
          </button>
          {onLogout && (
            <button
              type="button"
              onClick={onLogout}
              className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold text-slate-300 hover:bg-white/5 hover:text-white"
            >
              <LogOut className="w-3.5 h-3.5" />
              Sign out
            </button>
          )}
        </div>
      </aside>

      <div className="flex flex-col min-w-0">
        <header className="relay-header sticky top-0 z-20 h-[72px] border-b border-[#E4E7EC] px-4 lg:px-7 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
              aria-expanded={mobileOpen}
              aria-controls="main-navigation"
              className="lg:hidden w-9 h-9 rounded-lg border border-[#E4E7EC] grid place-items-center text-[#475467]"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="min-w-0">
              <div className="hidden sm:block text-[11px] font-medium text-[#667085]">
                {meta.crumb}
              </div>
              <h1 className="text-[17px] sm:text-lg font-bold tracking-tight text-[#101828] truncate">
                {meta.title}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <span className="hidden xl:inline-flex px-2.5 py-1 rounded-full text-[11px] font-semibold text-[#667085] bg-[#F9FAFB] border border-[#E4E7EC]">
              Synthetic Data Only
            </span>
            <button
              type="button"
              onClick={onOpenCatalogue}
              className="hidden sm:inline-flex px-3 py-1.5 rounded-lg border border-[#E4E7EC] text-xs font-semibold text-[#475467] hover:bg-[#F9FAFB]"
            >
              Room Data
            </button>
            <a
              href="/api/v1/export"
              className="hidden sm:inline-flex px-3 py-1.5 rounded-lg border border-[#E4E7EC] text-xs font-semibold text-[#475467] hover:bg-[#F9FAFB]"
            >
              Export JSON
            </a>
            {activeTask && (
              <button
                type="button"
                onClick={onStopActive}
                className="px-3 py-1.5 rounded-lg border border-red-200 bg-red-50 text-xs font-semibold text-red-700 hover:bg-red-100 whitespace-nowrap"
              >
                Stop Active Task
              </button>
            )}
            <button
              type="button"
              onClick={() => handleNav("workspace")}
              className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 whitespace-nowrap"
            >
              New Task
            </button>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 min-w-0 px-4 lg:px-8 py-6 lg:py-8 max-w-[1600px] w-full mx-auto">
          {busy && <div role="status" className="mb-4 flex items-center gap-2 text-xs text-indigo-700"><span className="w-3 h-3 rounded-full border-2 border-indigo-200 border-t-indigo-600 animate-spin" />Updating your workspace…</div>}
          {!connected && <div role="status" className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">Connection lost. Showing the last saved state while Relay reconnects.</div>}
          {children}
        </main>

        <AnimatePresence>
          {notice && (
            <motion.div
              key={notice.msg}
              role="alert"
              initial={{ opacity: 0, y: 18, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 12, scale: 0.96 }}
              transition={{ duration: 0.2, ease: "easeOut" }}
              className={`fixed bottom-5 right-4 left-4 sm:left-auto z-80 sm:max-w-sm px-4 py-3 rounded-xl border shadow-lg flex items-center gap-3 text-[13px] font-medium ${
                notice.kind === "success"
                  ? "bg-white border-emerald-200 text-emerald-900"
                  : "bg-red-50 border-red-200 text-red-900"
              }`}
            >
              {notice.kind === "success" ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
              ) : (
                <ShieldAlert className="w-4 h-4 text-red-600 shrink-0" />
              )}
              <span className="flex-1">{notice.msg}</span>
              <button
                type="button"
                onClick={onDismissNotice}
                aria-label="Dismiss notice"
                className="opacity-60 hover:opacity-100"
              >
                <X className="w-4 h-4" />
              </button>
            </motion.div>
          )}
        </AnimatePresence>

        <footer className="px-4 lg:px-7 py-3.5 bg-white border-t border-[#E4E7EC] flex flex-wrap items-center justify-between gap-2 text-xs text-[#667085]">
          <span>
            <strong className="text-[#101828]">Relay</strong> — &ldquo;Trust is earned through verified work.&rdquo;
          </span>
          <span>
            {ai?.mode === "ai_enhanced" ? "AI-assisted requests" : "Works offline"} · Synthetic data · You stay in control
          </span>
        </footer>
      </div>
    </div>
  );
}

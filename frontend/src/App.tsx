import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import {
  CatalogueModal,
  ConfirmFreshModal,
  EventDetailModal,
  RegisterAgentModal,
  RejectModal,
  SampleRequestsModal,
} from "./components/Modals";
import { TrustPassportDrawer } from "./components/TrustPassportDrawer";
import { useRelayState } from "./hooks/useRelayState";
import { AppShell } from "./layouts/AppShell";
import { AgentsPage } from "./pages/AgentsPage";
import { AttacksPage } from "./pages/AttacksPage";
import { AuditPage } from "./pages/AuditPage";
import { JudgeModePage } from "./pages/JudgeModePage";
import { NetworkPage } from "./pages/NetworkPage";
import { LoginPage } from "./pages/LoginPage";
import { OverviewPage } from "./pages/OverviewPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import { api, type AuthStatus } from "./services/api";
import type { RouteId, TaskEvent } from "./types/relay";

const VALID_ROUTES: RouteId[] = [
  "overview",
  "judge",
  "workspace",
  "network",
  "agents",
  "attacks",
  "audit",
];

function readHashRoute(): RouteId {
  const h = location.hash.slice(1) as RouteId;
  return VALID_ROUTES.includes(h) ? h : "overview";
}

export default function App() {
  const [authState, setAuthState] = useState<AuthStatus | null>(null);
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const { state, connected, liveMode, busy, notice, setNotice, refresh, runAction, reset } =
    useRelayState(Boolean(authState?.authenticated));
  const [route, setRoute] = useState<RouteId>(readHashRoute);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [passportId, setPassportId] = useState<string | null>(null);
  const [showRegister, setShowRegister] = useState(false);
  const [showCatalogue, setShowCatalogue] = useState(false);
  const [showFresh, setShowFresh] = useState(false);
  const [showSamples, setShowSamples] = useState(false);
  const [rejectTaskId, setRejectTaskId] = useState<string | null>(null);
  const [detailEvent, setDetailEvent] = useState<TaskEvent | null>(null);

  useEffect(() => {
    let active = true;
    api.authStatus()
      .then((status) => { if (active) setAuthState(status); })
      .catch(() => { if (active) setAuthError("Relay could not reach the local server."); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    const signedOut = () => {
      reset();
      setAuthState((current) => current ? { ...current, authenticated: false } : current);
      setAuthError("Your session ended. Sign in again to continue.");
    };
    window.addEventListener("relay:unauthorized", signedOut);
    return () => window.removeEventListener("relay:unauthorized", signedOut);
  }, [reset]);

  const [draft, setDraft] = useState({
    activity: "Robotics workshop",
    seats: 30,
    allowed: ["09:00", "10:00"],
    manual: false,
  });

  useEffect(() => {
    const onHash = () => {
      if (location.hash !== "#main-content") setRoute(readHashRoute());
    };
    window.addEventListener("hashchange", onHash);
    window.addEventListener("popstate", onHash);
    return () => {
      window.removeEventListener("hashchange", onHash);
      window.removeEventListener("popstate", onHash);
    };
  }, []);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
  }, [route]);

  const navigate = (r: RouteId) => {
    setRoute(r);
    if (location.hash !== `#${r}`) history.pushState(null, "", `#${r}`);
  };

  const selectedTask = state?.tasks.length
    ? state.tasks.find((t) => t.id === selectedTaskId) || state.tasks[0]
    : null;

  const handleStopActive = () => {
    const active = state?.tasks.find(
      (t) => t.status === "RUNNING" || t.status === "AWAITING_APPROVAL"
    );
    if (active) {
      runAction(
        () => api.stopTask(active.id, "Stopped from top bar"),
        "Active task stopped safely.",
        true
      );
    }
  };

  const handleRunScenario = (
    name: "impersonation" | "fake-reviews" | "valid-review" | "bad-work" | "collusion" | "late-cheat"
  ) => {
    runAction(async () => {
      const res = await api.runScenario(name);
      if ((name === "bad-work" && res.id) || name === "late-cheat") {
        setSelectedTaskId(res.id || res.cheat_task_id || res.good_task_id);
        navigate("workspace");
      } else {
        navigate("attacks");
      }
      return res;
    });
  };

  const handleRunScenarioStay = (
    name: "impersonation" | "fake-reviews" | "valid-review" | "bad-work" | "collusion" | "late-cheat"
  ) => {
    runAction(async () => {
      const res = await api.runScenario(name);
      if (name === "bad-work" && res.id) setSelectedTaskId(res.id);
      if (name === "late-cheat") setSelectedTaskId(res.cheat_task_id || res.good_task_id);
      return res;
    });
  };

  const handleOpenPassport = (agentId: string) => {
    setPassportId(agentId);
    if (!state?.judge?.inspected_agents.includes(agentId)) {
      api
        .recordJudgeInspect(agentId)
        .then(() => refresh(true))
        .catch(() => {
          // Best-effort checkpoint; passport drawer still loads normally.
        });
    }
  };

  const handleDownloadEvidence = async () => {
    try {
      const resp = await fetch("/api/v1/export");
      if (resp.status === 401) {
        window.dispatchEvent(new CustomEvent("relay:unauthorized"));
        return;
      }
      if (!resp.ok) throw new Error("Failed to export evidence bundle.");
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `relay-evidence-${state?.id.slice(0, 8) || "session"}.json`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      await api.recordJudgeExport();
      await refresh(true);
      setNotice({
        msg: "Sanitized evidence bundle downloaded (private keys excluded).",
        kind: "success",
      });
    } catch (error) {
      setNotice({
        msg: error instanceof Error ? error.message : "Evidence export failed.",
        kind: "error",
      });
    }
  };

  const handleLogin = async (username: string, password: string) => {
    setAuthBusy(true);
    setAuthError(null);
    try {
      const status = await api.login(username, password);
      setAuthState(status);
      setAuthError(null);
      await refresh(true);
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : "Sign in failed.");
    } finally {
      setAuthBusy(false);
    }
  };

  const handleGuestDemo = async () => {
    setAuthBusy(true);
    setAuthError(null);
    try {
      const status = await api.startGuestDemo();
      setAuthState(status);
      setAuthError(null);
      await refresh(true);
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : "Could not start guest demo.");
    } finally {
      setAuthBusy(false);
    }
  };

  const handleLogout = async () => {
    try {
      const status = await api.logout();
      reset();
      setAuthState(status);
      setRoute("overview");
      history.replaceState(null, "", "#overview");
    } catch (error) {
      setNotice({ msg: error instanceof Error ? error.message : "Sign out failed.", kind: "error" });
    }
  };

  if (!authState) {
    return <div className="auth-loading"><span className="login-spinner" />{authError || "Opening Relay…"}</div>;
  }

  if (!authState.authenticated) {
    return (
      <LoginPage
        username={authState.username || "operator"}
        demoMode={authState.demo_mode}
        publicDemoMode={Boolean(authState.public_demo_mode)}
        busy={authBusy}
        error={authError}
        onLogin={handleLogin}
        onGuestDemo={handleGuestDemo}
      />
    );
  }

  return (
    <AppShell
      route={route}
      onNavigate={navigate}
      state={state}
      connected={connected}
      liveMode={liveMode}
      guestSession={Boolean(authState.guest_session)}
      busy={busy}
      notice={notice}
      onDismissNotice={() => setNotice(null)}
      onOpenCatalogue={() => setShowCatalogue(true)}
      onOpenFresh={() => setShowFresh(true)}
      onStopActive={handleStopActive}
      onLogout={authState.enabled ? handleLogout : undefined}
    >
      {!state ? (
        <div className="py-16 text-center text-sm text-[#667085]">
          Connecting to local Relay backend…
        </div>
      ) : (
        <>
          <AnimatePresence mode="wait">
            <motion.div
              key={route}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.16, ease: "easeOut" }}
            >
              {route === "overview" && (
            <OverviewPage
              state={state}
              busy={busy}
              onNavigate={navigate}
              onOpenSamples={() => setShowSamples(true)}
              onOpenTask={(id) => {
                setSelectedTaskId(id);
                navigate("workspace");
              }}
              onLaunchNatural={(text) =>
                runAction(async () => {
                  const t = await api.createNaturalTask({
                    request: text,
                    manual: false,
                  });
                  setSelectedTaskId(t.id);
                  setDraft({
                    activity: t.request.text,
                    seats: t.request.seats,
                    allowed: [...t.request.allowed],
                    manual: false,
                  });
                  navigate("workspace");
                })
              }
              onRunScenario={handleRunScenario}
              onError={(msg) => setNotice({ msg, kind: "error" })}
            />
          )}

          {route === "judge" && (
            <JudgeModePage
              state={state}
              busy={busy}
              onInspectPassport={handleOpenPassport}
              onLaunchNormalTask={(text) =>
                runAction(async () => {
                  const t = await api.createNaturalTask({
                    request: text,
                    manual: false,
                  });
                  setSelectedTaskId(t.id);
                  setDraft({
                    activity: t.request.text,
                    seats: t.request.seats,
                    allowed: [...t.request.allowed],
                    manual: false,
                  });
                })
              }
              onApproveTask={(id) =>
                runAction(
                  () => api.approveTask(id),
                  "Proposal approved and verified contributors rewarded."
                )
              }
              onOpenReject={(id) => setRejectTaskId(id)}
              onStopTask={(id) =>
                runAction(
                  () => api.stopTask(id),
                  "Task stopped safely. Late results will be discarded.",
                  true
                )
              }
              onRunScenarioStay={handleRunScenarioStay}
              onDownloadEvidence={handleDownloadEvidence}
              onOpenTask={(id) => {
                setSelectedTaskId(id);
                navigate("workspace");
              }}
              onNavigate={navigate}
              onOpenFresh={() => setShowFresh(true)}
            />
          )}

          {route === "workspace" && (
            <WorkspacePage
              state={state}
              draft={draft}
              setDraft={setDraft}
              selectedTask={selectedTask}
              onSelectTask={setSelectedTaskId}
              onStartTask={() => {
                if (!draft.allowed.length) {
                  setNotice({
                    msg: "Select at least one allowed Monday time slot.",
                    kind: "error",
                  });
                  return;
                }
                runAction(async () => {
                  const t = await api.createTask({
                    text: draft.activity,
                    seats: draft.seats,
                    allowed: draft.allowed,
                    manual: draft.manual,
                  });
                  setSelectedTaskId(t.id);
                });
              }}
              onStep={(id) => runAction(() => api.stepTask(id))}
              onApprove={(id) =>
                runAction(
                  () => api.approveTask(id),
                  "Recommendation approved and verified contributors rewarded."
                )
              }
              onOpenReject={(id) => setRejectTaskId(id)}
              onStop={(id) =>
                runAction(
                  () => api.stopTask(id),
                  "Task stopped safely. Late results will be discarded.",
                  true
                )
              }
              onOpenSamples={() => setShowSamples(true)}
              onOpenRegister={() => setShowRegister(true)}
              onOpenPassport={handleOpenPassport}
              onOpenEvent={setDetailEvent}
            />
          )}

          {route === "network" && (
            <NetworkPage
              state={state}
              selectedTask={selectedTask}
              onSelectTask={setSelectedTaskId}
              onOpenPassport={handleOpenPassport}
              onError={(msg) => setNotice({ msg, kind: "error" })}
            />
          )}

          {route === "agents" && (
            <AgentsPage
              state={state}
              onOpenRegister={() => setShowRegister(true)}
              onOpenPassport={handleOpenPassport}
              onToggleQuarantine={(id, blocked, name) =>
                runAction(
                  () => api.setQuarantine(id, blocked),
                  blocked
                    ? `${name} quarantined from discovery.`
                    : `${name} restored to discovery.`
                )
              }
            />
          )}

          {route === "attacks" && (
            <AttacksPage
              key={state.id}
              state={state}
              busy={busy}
              onRunScenario={handleRunScenario}
              onOpenTask={(id) => {
                setSelectedTaskId(id);
                navigate("workspace");
              }}
              onNavigate={navigate}
              onOpenFresh={() => setShowFresh(true)}
              onRefresh={() => refresh(true)}
              onError={(msg) => setNotice({ msg, kind: "error" })}
            />
          )}

          {route === "audit" && <AuditPage state={state} />}
            </motion.div>
          </AnimatePresence>

          <TrustPassportDrawer
            agentId={passportId}
            onClose={() => setPassportId(null)}
            onRefreshState={() => refresh(true)}
            onToggleQuarantine={(id, blocked, name) =>
              runAction(
                () => api.setQuarantine(id, blocked),
                blocked
                  ? `${name} quarantined from discovery.`
                  : `${name} restored to discovery.`
              )
            }
          />

          {showRegister && (
            <RegisterAgentModal
              minScore={state.policy.min_score}
              onClose={() => setShowRegister(false)}
              onSubmit={async (body) =>
                (await runAction(
                  () => api.registerAgent(body),
                  `Registered ${body.name} with Ed25519 key and policy trust ${state.policy.min_score}.`
                )) !== undefined
              }
            />
          )}

          {showCatalogue && (
            <CatalogueModal
              catalogue={state.catalogue}
              task={selectedTask}
              onClose={() => setShowCatalogue(false)}
            />
          )}

          {showFresh && (
            <ConfirmFreshModal
              onClose={() => setShowFresh(false)}
              onConfirm={async () => {
                const result = await runAction(
                  () => api.freshSession(),
                  "Fresh demo session ready."
                );
                if (result) setSelectedTaskId(null);
                return result !== undefined;
              }}
            />
          )}

          {showSamples && (
            <SampleRequestsModal
              requests={state.catalogue.requests}
              onClose={() => setShowSamples(false)}
              onLoad={(q) => {
                setDraft({
                  ...draft,
                  activity: q.text,
                  seats: q.seats,
                  allowed: [...q.allowed],
                });
                navigate("workspace");
              }}
            />
          )}

          {rejectTaskId && (
            <RejectModal
              onClose={() => setRejectTaskId(null)}
              onConfirm={async (reason) =>
                (await runAction(
                  () => api.rejectTask(rejectTaskId, reason),
                  "Proposal rejected and logged with reason."
                )) !== undefined
              }
            />
          )}

          {detailEvent && (
            <EventDetailModal
              event={detailEvent}
              state={state}
              onClose={() => setDetailEvent(null)}
            />
          )}
        </>
      )}
    </AppShell>
  );
}

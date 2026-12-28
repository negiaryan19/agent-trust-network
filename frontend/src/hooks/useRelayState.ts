import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../services/api";
import type { RelayState } from "../types/relay";

export function useRelayState(enabled = true) {
  const [state, setState] = useState<RelayState | null>(null);
  const [connected, setConnected] = useState(true);
  const [liveMode, setLiveMode] = useState<"sse" | "polling">("polling");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ msg: string; kind: "error" | "success" } | null>(null);
  const lastHashRef = useRef("");
  const pendingRef = useRef(0);
  const refreshVersion = useRef(0);
  const resetVersion = useRef(0);

  const refresh = useCallback(async (force = false) => {
    const version = ++refreshVersion.current;
    try {
      const next = await api.getState();
      if (version !== refreshVersion.current) return;
      setConnected(true);
      const hash = JSON.stringify(next);
      if (force || hash !== lastHashRef.current) {
        lastHashRef.current = hash;
        setState(next);
      }
    } catch {
      if (version === refreshVersion.current) setConnected(false);
    }
  }, []);

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let es: EventSource | null = null;

    const startPolling = () => {
      if (!active || timer) return;
      setLiveMode("polling");
      const loop = async () => {
        if (!pendingRef.current && active) {
          await refresh();
        }
        if (active) {
          timer = setTimeout(loop, 900);
        }
      };
      loop();
    };

    void refresh();
    if (typeof EventSource !== "undefined") {
      try {
        es = new EventSource("/api/v1/stream");
        es.onopen = () => {
          if (active) {
            setLiveMode("sse");
            setConnected(true);
          }
        };
        es.addEventListener("state", () => {
          if (!pendingRef.current && active) void refresh();
        });
        es.addEventListener("session-expired", () => {
          es?.close();
          if (active) window.dispatchEvent(new CustomEvent("relay:unauthorized"));
        });
        es.onerror = () => {
          if (!active) return;
          es?.close();
          es = null;
          startPolling();
        };
      } catch {
        startPolling();
      }
    } else {
      startPolling();
    }

    return () => {
      active = false;
      refreshVersion.current++;
      if (es) es.close();
      if (timer) clearTimeout(timer);
    };
  }, [enabled, refresh]);

  const reset = useCallback(() => {
    resetVersion.current++;
    refreshVersion.current++;
    pendingRef.current = 0;
    lastHashRef.current = "";
    setBusy(false);
    setState(null);
    setNotice(null);
    setConnected(true);
  }, []);

  const runAction = useCallback(
    async <T,>(fn: () => Promise<T>, successMsg?: string, interrupt = false): Promise<T | undefined> => {
      if (pendingRef.current && !interrupt) return undefined;
      const myReset = resetVersion.current;
      pendingRef.current++;
      refreshVersion.current++;
      setBusy(true);
      setNotice(null);
      try {
        const res = await fn();
        if (myReset !== resetVersion.current) return undefined;
        await refresh(true);
        if (myReset === resetVersion.current && successMsg) {
          setNotice({ msg: successMsg, kind: "success" });
        }
        return res;
      } catch (err) {
        if (myReset === resetVersion.current) {
          setNotice({
            msg: err instanceof Error ? err.message : "Operation failed",
            kind: "error",
          });
        }
        return undefined;
      } finally {
        if (myReset === resetVersion.current) {
          pendingRef.current = Math.max(0, pendingRef.current - 1);
          setBusy(pendingRef.current > 0);
        }
      }
    },
    [refresh]
  );

  return {
    state,
    connected,
    liveMode,
    busy,
    notice,
    setNotice,
    refresh,
    runAction,
    reset,
  };
}

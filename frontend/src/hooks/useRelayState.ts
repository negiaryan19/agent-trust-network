import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../services/api";
import type { RelayState } from "../types/relay";

export function useRelayState() {
  const [state, setState] = useState<RelayState | null>(null);
  const [connected, setConnected] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ msg: string; kind: "error" | "success" } | null>(null);
  const lastHashRef = useRef("");
  const busyRef = useRef(false);

  const refresh = useCallback(async (force = false) => {
    try {
      const next = await api.getState();
      setConnected(true);
      const hash = JSON.stringify(next);
      if (force || hash !== lastHashRef.current) {
        lastHashRef.current = hash;
        setState(next);
      }
    } catch {
      setConnected(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    const loop = async () => {
      if (!busyRef.current && active) {
        await refresh();
      }
      if (active) {
        timer = setTimeout(loop, 800);
      }
    };
    loop();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [refresh]);

  const runAction = useCallback(
    async <T,>(fn: () => Promise<T>, successMsg?: string): Promise<T | undefined> => {
      if (busyRef.current) return undefined;
      busyRef.current = true;
      setBusy(true);
      setNotice(null);
      try {
        const res = await fn();
        await refresh(true);
        if (successMsg) setNotice({ msg: successMsg, kind: "success" });
        return res;
      } catch (err) {
        setNotice({
          msg: err instanceof Error ? err.message : "Operation failed",
          kind: "error",
        });
        return undefined;
      } finally {
        busyRef.current = false;
        setBusy(false);
      }
    },
    [refresh]
  );

  return {
    state,
    connected,
    busy,
    notice,
    setNotice,
    refresh,
    runAction,
  };
}

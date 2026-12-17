"use client";

import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { panelApi } from "@/services/api/panel";
import type { PitchSession } from "@/types";

const emptySubscribe = () => () => {};

export function useIsHydrated(): boolean {
  return useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false
  );
}

export function useSessions(): {
  sessions: PitchSession[];
  isLoaded: boolean;
  error: string | null;
  refetch: () => Promise<void>;
} {
  const [sessions, setSessions] = useState<PitchSession[]>([]);
  const [isLoaded, setIsLoaded] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refetch = useCallback(async () => {
    try {
      const data = await panelApi.listSessions();
      setSessions(data);
      setError(null);
    } catch (err) {
      setSessions([]);
      setError(
        err instanceof Error ? err.message : "Failed to load pitch sessions."
      );
    } finally {
      setIsLoaded(true);
    }
  }, []);

  useEffect(() => {
    let active = true;
    panelApi
      .listSessions()
      .then((data) => {
        if (active) {
          setSessions(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setSessions([]);
          setError(
            err instanceof Error ? err.message : "Failed to load pitch sessions."
          );
        }
      })
      .finally(() => {
        if (active) setIsLoaded(true);
      });
    return () => {
      active = false;
    };
  }, []);

  return { sessions, isLoaded, error, refetch };
}

export function useSession(sessionId: string): {
  session: PitchSession | undefined;
  isLoaded: boolean;
  error: string | null;
  setSession: React.Dispatch<React.SetStateAction<PitchSession | undefined>>;
} {
  const [session, setSession] = useState<PitchSession | undefined>(undefined);
  const [isLoaded, setIsLoaded] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    panelApi
      .getSession(sessionId)
      .then((data) => {
        if (active) {
          setSession(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setSession(undefined);
          setError(
            err instanceof Error ? err.message : "Failed to load pitch session."
          );
        }
      })
      .finally(() => {
        if (active) setIsLoaded(true);
      });

    return () => {
      active = false;
    };
  }, [sessionId]);

  return { session, isLoaded, error, setSession };
}

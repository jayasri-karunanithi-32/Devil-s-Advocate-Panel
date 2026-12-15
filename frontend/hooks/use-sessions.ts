"use client";

import { useSyncExternalStore } from "react";
import { sessionStore } from "@/services/storage/session-store";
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
} {
  const isLoaded = useIsHydrated();
  const sessions = isLoaded ? sessionStore.listSessions() : [];
  return { sessions, isLoaded };
}

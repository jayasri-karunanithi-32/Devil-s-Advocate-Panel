import { SITE_CONFIG } from "@/config/site";
import { generateId } from "@/lib/utils";
import { MOCK_DEMO_SESSIONS } from "@/services/mock/demo-data";
import type { PanelMessage, PitchSession, PitchSubmission } from "@/types";

const STORAGE_KEY = "devil_pitch_sessions_v1";

function readStorage(): PitchSession[] {
  if (typeof window === "undefined") return MOCK_DEMO_SESSIONS;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      window.localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify(MOCK_DEMO_SESSIONS)
      );
      return MOCK_DEMO_SESSIONS;
    }
    const parsed = JSON.parse(raw) as PitchSession[];
    return Array.isArray(parsed) ? parsed : MOCK_DEMO_SESSIONS;
  } catch {
    return MOCK_DEMO_SESSIONS;
  }
}

function writeStorage(sessions: PitchSession[]): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
  } catch {
    // Ignore storage quota errors
  }
}

export const sessionStore = {
  listSessions(): PitchSession[] {
    return readStorage().sort(
      (a, b) =>
        new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime()
    );
  },

  getSession(id: string): PitchSession | undefined {
    return readStorage().find((s) => s.id === id);
  },

  createSession(
    pitch: PitchSubmission,
    initialMessages: PanelMessage[] = []
  ): PitchSession {
    const now = new Date().toISOString();
    const newSession: PitchSession = {
      id: generateId("pitch"),
      pitch,
      status: "active",
      currentRound: 1,
      maxRounds: SITE_CONFIG.maxRounds,
      messages: initialMessages,
      createdAt: now,
      updatedAt: now,
      isDemo: false,
    };

    const sessions = readStorage();
    writeStorage([newSession, ...sessions]);
    return newSession;
  },

  updateSession(
    id: string,
    updater: (session: PitchSession) => PitchSession
  ): PitchSession | undefined {
    const sessions = readStorage();
    let updated: PitchSession | undefined;
    const next = sessions.map((session) => {
      if (session.id !== id) return session;
      updated = updater(session);
      return updated;
    });
    if (updated) {
      writeStorage(next);
    }
    return updated;
  },

  appendMessages(
    id: string,
    newMessages: PanelMessage[],
    options?: { nextRound?: number; status?: PitchSession["status"] }
  ): PitchSession | undefined {
    return this.updateSession(id, (session) => ({
      ...session,
      messages: [...session.messages, ...newMessages],
      currentRound: options?.nextRound ?? session.currentRound,
      status: options?.status ?? session.status,
      updatedAt: new Date().toISOString(),
    }));
  },
};

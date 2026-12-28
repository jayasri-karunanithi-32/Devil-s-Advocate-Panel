import type { AgentId } from "@/config/agents";
import type {
  BackendAgentResponse,
  BackendAnalyzeResponse,
  BackendChatResponse,
  BackendCurrencyRateResponse,
  BackendHealthResponse,
  BackendPromptRequest,
  PanelMessage,
  PitchEvaluation,
  PitchSession,
  PitchSubmission,
} from "@/types";
import { ApiError, apiRequest, apiRequestBlob, fetchWithAuth } from "./client";

/**
 * Formats a structured startup pitch submission into a comprehensive
 * prompt for the FastAPI /analyze endpoint.
 */
export function formatPitchPrompt(pitch: PitchSubmission): string {
  const sections = [
    `STARTUP PITCH BRIEFING`,
    `Startup Name: ${pitch.startupName}`,
    `Industry: ${pitch.industry}`,
    `Problem Statement: ${pitch.problemStatement}`,
    `Proposed Solution: ${pitch.proposedSolution}`,
    `Target Audience / ICP: ${pitch.targetAudience}`,
    `Business Model: ${pitch.businessModel}`,
    `Revenue Model: ${pitch.revenueModel}`,
    `Funding Requirement: ${pitch.fundingRequirement}`,
  ];

  if (pitch.additionalDescription?.trim()) {
    sections.push(`Additional Context: ${pitch.additionalDescription.trim()}`);
  }

  sections.push(
    `Evaluate this pitch critically from your investor perspective. Identify the sharpest assumptions, blind spots, and specific follow-up questions the founder must defend.`
  );

  return sections.join("\n\n");
}

/**
 * Formats a follow-up interrogation round prompt with prior context
 * so the backend agents can respond to the founder's defense.
 */
export function formatFollowUpPrompt(
  pitch: PitchSubmission,
  history: PanelMessage[],
  founderReply: string,
  round: number
): string {
  const recentTranscript = history
    .slice(-6)
    .map((msg) => {
      const speaker =
        msg.authorType === "founder"
          ? "FOUNDER"
          : msg.agentName ?? msg.agentId ?? "INVESTOR";
      return `[Round ${msg.round} - ${speaker}]: ${msg.content}`;
    })
    .join("\n\n");

  return [
    `STARTUP: ${pitch.startupName} (${pitch.industry})`,
    `PROBLEM: ${pitch.problemStatement}`,
    `REVENUE MODEL: ${pitch.revenueModel} | FUNDING: ${pitch.fundingRequirement}`,
    `--- RECENT PANEL TRANSCRIPT ---`,
    recentTranscript,
    `--- ROUND ${round} FOUNDER RESPONSE ---`,
    founderReply,
    `--- INSTRUCTION ---`,
    `Critically evaluate the founder's Round ${round} defense. Press on unresolved weaknesses, numbers, or market assumptions.`,
  ].join("\n\n");
}

/**
 * Formats a direct 1-on-1 follow-up prompt for a single persona using that
 * persona's original analysis and direct chat history as context.
 */
export function formatDirectChatPrompt(
  pitch: PitchSubmission,
  personaHistory: PanelMessage[],
  founderMessage: string
): string {
  const transcript = personaHistory
    .slice(-8)
    .map((msg) => {
      const speaker =
        msg.authorType === "founder"
          ? "FOUNDER"
          : msg.agentName ?? msg.agentId ?? "INVESTOR";
      return `[${speaker}]: ${msg.content}`;
    })
    .join("\n\n");

  return [
    `STARTUP: ${pitch.startupName} (${pitch.industry})`,
    `REVENUE MODEL: ${pitch.revenueModel} | FUNDING: ${pitch.fundingRequirement}`,
    `--- PERSONA CONVERSATION CONTEXT ---`,
    transcript,
    `--- FOUNDER FOLLOW-UP QUESTION ---`,
    founderMessage,
    `--- INSTRUCTION ---`,
    `Respond directly and concisely to the founder's follow-up, staying consistent with your original analysis and persona.`,
  ].join("\n\n");
}

export interface AnalyzeStreamHandlers {
  onChunk?: (agentId: AgentId, delta: string) => void;
  onAgentDone?: (agentId: AgentId, agentName: string, answer: string) => void;
  onAgentError?: (agentId: AgentId, error: string, partial: string) => void;
  onDone?: (
    responses: BackendAgentResponse[],
    consolidatedSummary: string
  ) => void;
}

type StreamEventPayload =
  | { type: "chunk"; agent_id: AgentId; agent_name: string; delta: string }
  | { type: "agent_done"; agent_id: AgentId; agent_name: string; answer: string }
  | { type: "agent_error"; agent_id: AgentId; agent_name: string; error: string; partial?: string }
  | { type: "done"; responses: BackendAgentResponse[]; consolidated_summary?: string };

export const panelApi = {
  checkHealth(): Promise<BackendHealthResponse> {
    return apiRequest<BackendHealthResponse>("/health", { method: "GET" });
  },

  analyzePitch(
    prompt: string,
    sessionId?: string
  ): Promise<BackendAnalyzeResponse> {
    const body: BackendPromptRequest = sessionId
      ? { prompt, session_id: sessionId }
      : { prompt };
    return apiRequest<BackendAnalyzeResponse>("/analyze", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  async analyzePitchStream(
    prompt: string,
    sessionId: string | undefined,
    handlers: AnalyzeStreamHandlers,
    signal?: AbortSignal
  ): Promise<void> {
    const body: BackendPromptRequest = sessionId
      ? { prompt, session_id: sessionId }
      : { prompt };

    const response = await fetchWithAuth("/analyze/stream", {
      method: "POST",
      body: JSON.stringify(body),
      signal,
    });

    if (!response.body) {
      throw new ApiError("Streaming response body is unavailable.", 502);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let receivedDone = false;

    const processFrame = (frame: string) => {
      const dataLines = frame
        .split("\n")
        .filter((line) => line.startsWith("data:"))
        .map((line) => line.slice(5).trimStart());
      if (dataLines.length === 0) return;

      const rawJson = dataLines.join("\n");
      let event: StreamEventPayload;
      try {
        event = JSON.parse(rawJson) as StreamEventPayload;
      } catch {
        return;
      }

      if (event.type === "chunk") {
        handlers.onChunk?.(event.agent_id, event.delta);
      } else if (event.type === "agent_done") {
        handlers.onAgentDone?.(event.agent_id, event.agent_name, event.answer);
      } else if (event.type === "agent_error") {
        handlers.onAgentError?.(
          event.agent_id,
          event.error,
          event.partial ?? ""
        );
      } else if (event.type === "done") {
        receivedDone = true;
        handlers.onDone?.(
          event.responses ?? [],
          event.consolidated_summary ?? ""
        );
      }
    };

    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
        let boundary = buffer.indexOf("\n\n");
        while (boundary !== -1) {
          const frame = buffer.slice(0, boundary);
          buffer = buffer.slice(boundary + 2);
          if (frame.trim()) {
            processFrame(frame);
          }
          boundary = buffer.indexOf("\n\n");
        }
      }

      const trailing = (buffer + decoder.decode()).trim();
      if (trailing) {
        processFrame(trailing);
      }
    } finally {
      reader.releaseLock();
    }

    if (!receivedDone && !signal?.aborted) {
      throw new ApiError(
        "Panel stream ended unexpectedly before completion.",
        502
      );
    }
  },

  chatWithAgent(
    agentId: AgentId,
    prompt: string,
    sessionId?: string
  ): Promise<BackendChatResponse> {
    const body: BackendPromptRequest = sessionId
      ? { prompt, session_id: sessionId }
      : { prompt };
    return apiRequest<BackendChatResponse>(`/chat/${agentId}`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  async listSessions(): Promise<PitchSession[]> {
    const data = await apiRequest<{ sessions: PitchSession[] }>("/sessions", {
      method: "GET",
    });
    return data.sessions ?? [];
  },

  async getSession(sessionId: string): Promise<PitchSession> {
    const data = await apiRequest<{ session: PitchSession }>(
      `/sessions/${encodeURIComponent(sessionId)}`,
      { method: "GET" }
    );
    return data.session;
  },

  async createSession(
    pitch: PitchSubmission,
    messages: PanelMessage[],
    maxRounds = 4
  ): Promise<PitchSession> {
    const data = await apiRequest<{ session: PitchSession }>("/sessions", {
      method: "POST",
      body: JSON.stringify({ pitch, messages, maxRounds }),
    });
    return data.session;
  },

  async getCurrencyRate(): Promise<BackendCurrencyRateResponse> {
    try {
      return await apiRequest<BackendCurrencyRateResponse>("/currency/rate", {
        method: "GET",
      });
    } catch {
      return { base: "USD", target: "INR", rate: null };
    }
  },

  async deleteAgentChat(
    sessionId: string,
    agentId: AgentId
  ): Promise<PitchSession> {
    const data = await apiRequest<{ session: PitchSession }>(
      `/sessions/${encodeURIComponent(sessionId)}/chat/${encodeURIComponent(agentId)}`,
      { method: "DELETE" }
    );
    return data.session;
  },

  async updateSession(
    sessionId: string,
    payload: {
      messages?: PanelMessage[];
      currentRound?: number;
      status?: PitchSession["status"];
    }
  ): Promise<PitchSession> {
    const data = await apiRequest<{ session: PitchSession }>(
      `/sessions/${encodeURIComponent(sessionId)}`,
      {
        method: "PATCH",
        body: JSON.stringify(payload),
      }
    );
    return data.session;
  },

  async downloadEvaluationReportPdf(
    sessionId: string,
    evaluation: PitchEvaluation
  ): Promise<{ blob: Blob; filename: string }> {
    const fallbackSlug =
      evaluation.startupName.replace(/[^A-Za-z0-9_-]+/g, "_").replace(/^_+|_+$/g, "") ||
      "startup";
    return apiRequestBlob(
      `/sessions/${encodeURIComponent(sessionId)}/report/pdf`,
      {
        method: "POST",
        body: JSON.stringify(evaluation),
      },
      `${fallbackSlug}_final_evaluation.pdf`
    );
  },
};

import type { AgentId } from "@/config/agents";
import type {
  BackendAnalyzeResponse,
  BackendChatResponse,
  BackendHealthResponse,
  BackendPromptRequest,
  PanelMessage,
  PitchSubmission,
} from "@/types";
import { apiRequest } from "./client";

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

export const panelApi = {
  checkHealth(): Promise<BackendHealthResponse> {
    return apiRequest<BackendHealthResponse>("/health", { method: "GET" });
  },

  analyzePitch(prompt: string): Promise<BackendAnalyzeResponse> {
    const body: BackendPromptRequest = { prompt };
    return apiRequest<BackendAnalyzeResponse>("/analyze", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  chatWithAgent(
    agentId: AgentId,
    prompt: string
  ): Promise<BackendChatResponse> {
    const body: BackendPromptRequest = { prompt };
    return apiRequest<BackendChatResponse>(`/chat/${agentId}`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
};

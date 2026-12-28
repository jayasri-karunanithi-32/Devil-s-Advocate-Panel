import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { PanelRoom } from "@/components/pitch/panel-room";
import { ApiError } from "@/services/api/client";
import type { PitchSession } from "@/types";

const mockUseSession = vi.fn();
const mockAnalyzePitchStream = vi.fn();
const mockUpdateSession = vi.fn();
const mockGetCurrencyRate = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

vi.mock("@/hooks/use-sessions", () => ({
  useSession: (...args: unknown[]) => mockUseSession(...args),
}));

vi.mock("@/services/api/panel", () => ({
  formatPitchPrompt: (pitch: { startupName: string }) => `PROMPT:${pitch.startupName}`,
  formatFollowUpPrompt: (_p: unknown, _h: unknown, reply: string) => reply,
  formatDirectChatPrompt: (_p: unknown, _h: unknown, msg: string) => msg,
  panelApi: {
    analyzePitchStream: (...args: unknown[]) => mockAnalyzePitchStream(...args),
    updateSession: (...args: unknown[]) => mockUpdateSession(...args),
    getCurrencyRate: (...args: unknown[]) => mockGetCurrencyRate(...args),
    chatWithAgent: vi.fn(),
    deleteAgentChat: vi.fn(),
  },
}));

function makeSession(): PitchSession {
  return {
    id: "pitch_room_1",
    status: "active",
    currentRound: 1,
    maxRounds: 4,
    createdAt: "2026-12-21T10:00:00Z",
    updatedAt: "2026-12-21T10:05:00Z",
    pitch: {
      startupName: "PulseLedger",
      industry: "Fintech",
      problemStatement: "SMEs struggle with GST reconciliation.",
      proposedSolution: "Automated invoice matching.",
      targetAudience: "Indian SMEs",
      businessModel: "B2B SaaS",
      revenueModel: "₹4,999/month",
      fundingRequirement: "$1M Seed",
    },
    messages: [
      {
        id: "m1",
        round: 1,
        authorType: "agent",
        agentId: "vc_agent",
        agentName: "Skeptical VC",
        content: "What is your defensibility?",
        createdAt: "2026-12-21T10:01:00Z",
        channel: "panel",
      },
      {
        id: "m2",
        round: 1,
        authorType: "agent",
        agentId: "finance_agent",
        agentName: "Financial Analyst",
        content: "Check CAC payback.",
        createdAt: "2026-12-21T10:01:00Z",
        channel: "panel",
      },
      {
        id: "m3",
        round: 1,
        authorType: "agent",
        agentId: "market_agent",
        agentName: "Market Realist",
        content: "Incumbents already bundle this.",
        createdAt: "2026-12-21T10:01:00Z",
        channel: "panel",
      },
    ],
  };
}

describe("Panel Room & Multi-Round Interrogation", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockGetCurrencyRate.mockResolvedValue({ base: "USD", target: "INR", rate: 84.5 });
  });

  it("renders all three persona columns and streams a panel defense round", async () => {
    const setSession = vi.fn();
    mockUseSession.mockReturnValue({
      session: makeSession(),
      isLoaded: true,
      error: null,
      setSession,
    });
    mockAnalyzePitchStream.mockImplementation(
      async (_prompt: string, _sessionId: string, handlers: {
        onChunk?: (id: string, delta: string) => void;
        onAgentDone?: (id: string, name: string, answer: string) => void;
        onDone?: (responses: Array<{ agent_id: string; agent_name: string; answer: string }>, summary: string) => void;
      }) => {
        handlers.onChunk?.("vc_agent", "Round 2 VC");
        handlers.onAgentDone?.("vc_agent", "Skeptical VC", "Round 2 VC");
        handlers.onChunk?.("finance_agent", "Round 2 Quant");
        handlers.onAgentDone?.("finance_agent", "Financial Analyst", "Round 2 Quant");
        handlers.onChunk?.("market_agent", "Round 2 Insight");
        handlers.onAgentDone?.("market_agent", "Market Realist", "Round 2 Insight");
        handlers.onDone?.(
          [
            { agent_id: "vc_agent", agent_name: "Skeptical VC", answer: "Round 2 VC" },
            { agent_id: "finance_agent", agent_name: "Financial Analyst", answer: "Round 2 Quant" },
            { agent_id: "market_agent", agent_name: "Market Realist", answer: "Round 2 Insight" },
          ],
          "Summary"
        );
      }
    );
    mockUpdateSession.mockResolvedValue({ ...makeSession(), currentRound: 2 });

    render(<PanelRoom sessionId="pitch_room_1" />);

    expect(screen.getAllByText("VERDICT").length).toBeGreaterThan(0);
    expect(screen.getAllByText("QUANT").length).toBeGreaterThan(0);
    expect(screen.getAllByText("INSIGHT").length).toBeGreaterThan(0);

    const textarea = screen.getByPlaceholderText(/Broadcast a full-panel defense/i);
    fireEvent.change(textarea, { target: { value: "We have 40% lower churn via ERP integrations." } });
    fireEvent.click(screen.getByRole("button", { name: /Broadcast to Panel/i }));

    await waitFor(() => {
      expect(mockAnalyzePitchStream).toHaveBeenCalledTimes(1);
      expect(mockUpdateSession).toHaveBeenCalledTimes(1);
    });
  });

  it("shows error banner when panel defense submission fails", async () => {
    mockUseSession.mockReturnValue({
      session: makeSession(),
      isLoaded: true,
      error: null,
      setSession: vi.fn(),
    });
    mockAnalyzePitchStream.mockRejectedValue(new ApiError("Panel timeout", 502, "Upstream LLM error"));

    render(<PanelRoom sessionId="pitch_room_1" />);

    const textarea = screen.getByPlaceholderText(/Broadcast a full-panel defense/i);
    fireEvent.change(textarea, { target: { value: "Defense text that should remain." } });
    fireEvent.click(screen.getByRole("button", { name: /Broadcast to Panel/i }));

    await waitFor(() => {
      expect(screen.getByText("Upstream LLM error")).toBeInTheDocument();
    });
  });
});

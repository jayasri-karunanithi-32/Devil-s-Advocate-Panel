import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { EvaluationView } from "@/components/evaluation/evaluation-view";
import type { PitchSession } from "@/types";

const mockUseSession = vi.fn();
const mockDownloadPdf = vi.fn();

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

vi.mock("recharts", () => ({
  ResponsiveContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  RadarChart: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  PolarGrid: () => <div />,
  PolarAngleAxis: () => <div />,
  PolarRadiusAxis: () => <div />,
  Radar: () => <div />,
  Tooltip: () => <div />,
}));

vi.mock("@/hooks/use-sessions", () => ({
  useSession: (...args: unknown[]) => mockUseSession(...args),
}));

vi.mock("@/services/api/panel", () => ({
  panelApi: {
    downloadEvaluationReportPdf: (...args: unknown[]) => mockDownloadPdf(...args),
  },
}));

const completedSession: PitchSession = {
  id: "pitch_eval_1",
  status: "completed",
  currentRound: 4,
  maxRounds: 4,
  createdAt: "2026-12-20T10:00:00Z",
  updatedAt: "2026-12-21T10:00:00Z",
  pitch: {
    startupName: "AeroSense",
    industry: "Robotics",
    problemStatement: "Warehouse inspection is slow.",
    proposedSolution: "Autonomous indoor drones.",
    targetAudience: "Logistics hubs",
    businessModel: "RaaS",
    revenueModel: "$5,000/month",
    fundingRequirement: "$3M Seed",
  },
  messages: [
    {
      id: "m1",
      round: 1,
      authorType: "agent",
      agentId: "vc_agent",
      agentName: "Skeptical VC",
      content: "Strong hardware moat.",
      createdAt: "2026-12-20T10:01:00Z",
    },
  ],
};

describe("Final Evaluation & PDF Download", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    URL.createObjectURL = vi.fn(() => "blob:mock-pdf");
    URL.revokeObjectURL = vi.fn();
  });

  it("renders evaluation scorecard and triggers PDF download", async () => {
    mockUseSession.mockReturnValue({
      session: completedSession,
      isLoaded: true,
      error: null,
      setSession: vi.fn(),
    });
    mockDownloadPdf.mockResolvedValue({
      blob: new Blob(["%PDF-1.4"], { type: "application/pdf" }),
      filename: "AeroSense_final_evaluation.pdf",
    });

    render(<EvaluationView sessionId="pitch_eval_1" />);

    expect(screen.getAllByText(/AeroSense/i).length).toBeGreaterThan(0);
    const downloadBtn = screen.getByRole("button", { name: /Download Report/i });
    fireEvent.click(downloadBtn);

    await waitFor(() => {
      expect(mockDownloadPdf).toHaveBeenCalledTimes(1);
    });
  });

  it("renders not-found state when session does not exist", () => {
    mockUseSession.mockReturnValue({
      session: undefined,
      isLoaded: true,
      error: "Session not found",
      setSession: vi.fn(),
    });

    render(<EvaluationView sessionId="missing_id" />);

    expect(screen.getByText(/Evaluation not found/i)).toBeInTheDocument();
  });
});

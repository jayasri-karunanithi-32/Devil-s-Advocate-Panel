import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { DashboardView } from "@/components/dashboard/dashboard-view";
import { Navbar } from "@/components/layout/navbar";
import type { PitchSession } from "@/types";

const mockUseSessions = vi.fn();

vi.mock("@/hooks/use-sessions", () => ({
  useSessions: () => mockUseSessions(),
}));

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

vi.mock("recharts", () => ({
  ResponsiveContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  BarChart: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  Bar: () => <div />,
  CartesianGrid: () => <div />,
  Tooltip: () => <div />,
  XAxis: () => <div />,
  YAxis: () => <div />,
}));

const sampleSession: PitchSession = {
  id: "pitch_demo_1",
  status: "active",
  currentRound: 2,
  maxRounds: 4,
  createdAt: "2026-12-20T10:00:00Z",
  updatedAt: "2026-12-21T10:00:00Z",
  pitch: {
    startupName: "VectorGrid",
    industry: "EnergyTech",
    problemStatement: "Industrial microgrids waste energy.",
    proposedSolution: "AI battery dispatch.",
    targetAudience: "Cold storage operators.",
    businessModel: "B2B SaaS",
    revenueModel: "$2,000/month per site",
    fundingRequirement: "$2M Seed",
  },
  messages: [
    {
      id: "m1",
      round: 1,
      authorType: "agent",
      agentId: "vc_agent",
      agentName: "Skeptical VC",
      content: "Prove channel moat.",
      createdAt: "2026-12-20T10:01:00Z",
    },
  ],
};

describe("Dashboard & Navigation", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders dashboard sessions and navigation links when data loads", () => {
    mockUseSessions.mockReturnValue({
      sessions: [sampleSession],
      isLoaded: true,
      error: null,
      refetch: vi.fn(),
    });

    render(
      <>
        <Navbar />
        <DashboardView />
      </>
    );

    expect(screen.getByText("Pitch Intelligence Dashboard")).toBeInTheDocument();
    expect(screen.getAllByText("VectorGrid").length).toBeGreaterThan(0);
    expect(screen.getByRole("navigation", { name: "Primary navigation" })).toBeInTheDocument();
  });

  it("renders error state with Retry button when session loading fails", () => {
    mockUseSessions.mockReturnValue({
      sessions: [],
      isLoaded: true,
      error: "Unable to reach the DEVIL backend",
      refetch: vi.fn(),
    });

    render(<DashboardView />);

    expect(screen.getByText("Unable to load pitch sessions")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});

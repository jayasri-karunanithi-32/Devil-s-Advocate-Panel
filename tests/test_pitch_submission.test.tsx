import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { PitchSubmissionForm } from "@/components/pitch/pitch-form";
import { pitchSubmissionSchema } from "@/lib/validation/pitch";
import { ApiError } from "@/services/api/client";

const mockPush = vi.fn();
const mockAnalyzePitch = vi.fn();
const mockCreateSession = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush }),
}));

vi.mock("@/services/api/panel", () => ({
  formatPitchPrompt: (pitch: { startupName: string }) => `PROMPT:${pitch.startupName}`,
  panelApi: {
    analyzePitch: (...args: unknown[]) => mockAnalyzePitch(...args),
    createSession: (...args: unknown[]) => mockCreateSession(...args),
  },
}));

describe("Pitch Submission & Validation", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("validates a complete pitch and submits to analyzePitch and createSession", async () => {
    const validPitch = {
      startupName: "Kinetix AI",
      industry: "Logistics",
      problemStatement: "Mid-market freight brokers lose 15% margin on manual invoice audits.",
      proposedSolution: "Automated freight bill reconciliation powered by document AI.",
      targetAudience: "Regional 3PLs and freight brokers in North America.",
      businessModel: "B2B SaaS",
      revenueModel: "$999/month per warehouse plus volume tiering.",
      fundingRequirement: "$1.5M Seed for 18 months",
    };

    expect(pitchSubmissionSchema.safeParse(validPitch).success).toBe(true);

    mockAnalyzePitch.mockResolvedValue({
      prompt: "PROMPT:Kinetix AI",
      responses: [
        { agent_id: "vc_agent", agent_name: "Skeptical VC", answer: "VC critique" },
        { agent_id: "finance_agent", agent_name: "Financial Analyst", answer: "Quant critique" },
        { agent_id: "market_agent", agent_name: "Market Realist", answer: "Insight critique" },
      ],
    });
    mockCreateSession.mockResolvedValue({ id: "pitch_new_1" });

    render(<PitchSubmissionForm />);

    fireEvent.change(screen.getByLabelText(/Startup Name/i), { target: { value: validPitch.startupName } });
    fireEvent.change(screen.getByLabelText(/Industry/i), { target: { value: validPitch.industry } });
    fireEvent.change(screen.getByLabelText(/Problem Statement/i), { target: { value: validPitch.problemStatement } });
    fireEvent.change(screen.getByLabelText(/Proposed Solution/i), { target: { value: validPitch.proposedSolution } });
    fireEvent.change(screen.getByLabelText(/Target Audience/i), { target: { value: validPitch.targetAudience } });
    fireEvent.change(screen.getByLabelText(/Revenue & Pricing Model/i), { target: { value: validPitch.revenueModel } });
    fireEvent.change(screen.getByLabelText(/Funding Ask/i), { target: { value: validPitch.fundingRequirement } });

    fireEvent.click(screen.getByRole("button", { name: /Submit to Panel/i }));

    await waitFor(() => {
      expect(mockAnalyzePitch).toHaveBeenCalledTimes(1);
      expect(mockCreateSession).toHaveBeenCalledTimes(1);
    });
  });

  it("rejects invalid pitch input and shows alert banner when backend fails", async () => {
    const invalidResult = pitchSubmissionSchema.safeParse({
      startupName: "A",
      industry: "",
      problemStatement: "Too short",
      proposedSolution: "Too short",
      targetAudience: "Short",
      revenueModel: "Short",
      fundingRequirement: "",
    });
    expect(invalidResult.success).toBe(false);

    mockAnalyzePitch.mockRejectedValue(new ApiError("Backend unavailable", 502, "LLM gateway down"));

    render(<PitchSubmissionForm />);
    fireEvent.change(screen.getByLabelText(/Startup Name/i), { target: { value: "Kinetix AI" } });
    fireEvent.change(screen.getByLabelText(/Industry/i), { target: { value: "Logistics" } });
    fireEvent.change(screen.getByLabelText(/Problem Statement/i), {
      target: { value: "Mid-market freight brokers lose 15% margin on manual invoice audits." },
    });
    fireEvent.change(screen.getByLabelText(/Proposed Solution/i), {
      target: { value: "Automated freight bill reconciliation powered by document AI." },
    });
    fireEvent.change(screen.getByLabelText(/Target Audience/i), {
      target: { value: "Regional 3PLs and freight brokers in North America." },
    });
    fireEvent.change(screen.getByLabelText(/Revenue & Pricing Model/i), {
      target: { value: "$999/month per warehouse plus volume tiering." },
    });
    fireEvent.change(screen.getByLabelText(/Funding Ask/i), {
      target: { value: "$1.5M Seed for 18 months" },
    });

    fireEvent.click(screen.getByRole("button", { name: /Submit to Panel/i }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("LLM gateway down");
    });
  });
});

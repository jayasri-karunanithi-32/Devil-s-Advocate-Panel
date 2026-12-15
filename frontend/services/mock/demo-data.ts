import type { PitchEvaluation, PitchSession } from "@/types";

/**
 * Clearly isolated mock/demo data used only when:
 * 1. A user explores pre-loaded sample sessions on the dashboard.
 * 2. A user views the Final Evaluation scorecard (since the backend
 *    currently exposes /analyze and /chat/{agent_id} without a
 *    dedicated scoring/evaluation endpoint).
 */

export const MOCK_DEMO_SESSIONS: PitchSession[] = [
  {
    id: "demo_aether_grid",
    isDemo: true,
    status: "completed",
    currentRound: 4,
    maxRounds: 4,
    createdAt: "2026-12-10T10:15:00.000Z",
    updatedAt: "2026-12-10T11:02:00.000Z",
    evaluationId: "eval_demo_aether_grid",
    pitch: {
      startupName: "AetherGrid AI",
      industry: "Climate & Energy Infrastructure",
      problemStatement:
        "Commercial microgrids suffer 14-18% energy curtailment due to reactive load balancing and fragmented battery dispatch software.",
      proposedSolution:
        "Autonomous edge-orchestration layer that predicts industrial demand spikes 6 hours ahead and dispatches distributed storage with sub-second latency.",
      targetAudience:
        "Mid-market manufacturing plants and cold-storage logistics facilities in North America (500kW–5MW load).",
      businessModel:
        "B2B SaaS + performance-share hybrid installed via regional solar/storage EPC partners.",
      revenueModel:
        "$2,400/month base platform fee per site plus 12% share of verified peak-demand charge savings.",
      fundingRequirement: "$2.5M Seed for 18 months runway",
      additionalDescription:
        "3 paid pilots live across Ohio and Texas; average 21% reduction in peak demand charges over 90 days.",
    },
    messages: [
      {
        id: "m_demo_1",
        round: 1,
        authorType: "agent",
        agentId: "vc_agent",
        agentName: "Skeptical VC",
        content:
          "Three pilots in Ohio and Texas is encouraging, but EPC channel partnerships notoriously stall at scale because integrators prioritize hardware margin over third-party software. What prevents your EPC partners from white-labeling a cheaper dispatch script or bundling OEM software from Tesla or Fluence?",
        createdAt: "2026-12-10T10:16:00.000Z",
      },
      {
        id: "m_demo_2",
        round: 1,
        authorType: "agent",
        agentId: "finance_agent",
        agentName: "Financial Analyst",
        content:
          "Your $2,400/month base plus 12% savings share implies high revenue attribution complexity. How do you audit 'verified peak-demand savings' without triggering billing disputes, and what is your fully loaded CAC including hardware integration support?",
        createdAt: "2026-12-10T10:16:30.000Z",
      },
      {
        id: "m_demo_3",
        round: 1,
        authorType: "agent",
        agentId: "market_agent",
        agentName: "Market Realist",
        content:
          "Mid-market cold-storage operators have notoriously conservative IT/OT procurement cycles (9–14 months). Who actually signs the check — the plant manager or corporate sustainability — and why haven't they already solved this with utility demand-response programs?",
        createdAt: "2026-12-10T10:17:00.000Z",
      },
      {
        id: "m_demo_4",
        round: 2,
        authorType: "founder",
        content:
          "OEM software locks facilities into single-vendor batteries, whereas 70% of our target sites run mixed inverter/battery fleets. For billing, we use utility-grade revenue meters as the source of truth and offer EPCs a 20% recurring referral fee rather than one-off margin. Sales cycle is 4 months when we lead with CFOs on peak-tariff reduction.",
        createdAt: "2026-12-10T10:25:00.000Z",
      },
      {
        id: "m_demo_5",
        round: 2,
        authorType: "agent",
        agentId: "vc_agent",
        agentName: "Skeptical VC",
        content:
          "Hardware-agnostic orchestration is a real wedge, provided you own the control loop data. Give me proof of net dollar retention or expansion across multi-site operators before Series A.",
        createdAt: "2026-12-10T10:26:00.000Z",
      },
    ],
  },
  {
    id: "demo_kinetix_med",
    isDemo: true,
    status: "active",
    currentRound: 2,
    maxRounds: 4,
    createdAt: "2026-12-12T14:20:00.000Z",
    updatedAt: "2026-12-12T14:40:00.000Z",
    pitch: {
      startupName: "Kinetix Triage",
      industry: "Healthcare AI / Clinical Ops",
      problemStatement:
        "Emergency departments lose 32 minutes per patient on manual intake charting and prior-authorization coding.",
      proposedSolution:
        "Ambient clinical intake copilot that structures triage notes directly into Epic and Cerner FHIR endpoints in real time.",
      targetAudience: "Independent urgent care chains and regional hospital networks (5–25 clinics).",
      businessModel: "Direct enterprise SaaS sold to VP of Clinical Operations.",
      revenueModel: "$450 per clinician seat per month with annual contracts.",
      fundingRequirement: "$1.8M Pre-Seed for 15 months runway",
    },
    messages: [
      {
        id: "m_k_1",
        round: 1,
        authorType: "agent",
        agentId: "vc_agent",
        agentName: "Skeptical VC",
        content:
          "Epic already bundles ambient documentation partners like Nuance DAX. Why won't Epic's native ecosystem crush a standalone $450/seat intake tool before you hit 20 hospitals?",
        createdAt: "2026-12-12T14:21:00.000Z",
      },
      {
        id: "m_k_2",
        round: 1,
        authorType: "agent",
        agentId: "finance_agent",
        agentName: "Financial Analyst",
        content:
          "At $450/seat/month, HIPAA compliance, SOC 2 Type II, and EHR integration engineering will consume over 40% of your $1.8M pre-seed before you close 500 seats. Show the gross margin math after LLM inference and EHR API fees.",
        createdAt: "2026-12-12T14:21:30.000Z",
      },
      {
        id: "m_k_3",
        round: 1,
        authorType: "agent",
        agentId: "market_agent",
        agentName: "Market Realist",
        content:
          "Urgent care chains have thin operating margins (4–7%). Unless you prove you increase patient throughput or reduce denied claims measurably in 30 days, seat-based SaaS gets cut immediately.",
        createdAt: "2026-12-12T14:22:00.000Z",
      },
    ],
  },
];

export const MOCK_DEMO_EVALUATIONS: Record<string, PitchEvaluation> = {
  eval_demo_aether_grid: {
    id: "eval_demo_aether_grid",
    sessionId: "demo_aether_grid",
    startupName: "AetherGrid AI",
    industry: "Climate & Energy Infrastructure",
    overallScore: 76,
    readiness: "Conditional — Needs Validation",
    generatedAt: "2026-12-10T11:05:00.000Z",
    isMocked: true,
    dimensions: [
      { label: "Problem Urgency", score: 84 },
      { label: "Defensibility", score: 74 },
      { label: "Unit Economics", score: 71 },
      { label: "Market Timing", score: 82 },
      { label: "GTM Realism", score: 69 },
    ],
    agentAssessments: {
      vc_agent: {
        agentId: "vc_agent",
        score: 77,
        verdictSummary:
          "Compelling hardware-agnostic wedge in mixed-OEM microgrids, though long-term moat depends on proprietary dispatch telemetry.",
        keyFindings: [
          "Strong initial traction with 3 live commercial pilots.",
          "20% recurring EPC referral fee aligns incentives better than one-off resale.",
          "Must prove multi-site expansion before Series A.",
        ],
      },
      finance_agent: {
        agentId: "finance_agent",
        score: 72,
        verdictSummary:
          "Hybrid pricing captures upside, but savings-share attribution and field-engineering support could compress early gross margins.",
        keyFindings: [
          "$2,400/mo base provides predictable floor; 12% savings share requires automated meter reconciliation.",
          "$2.5M Seed runway is tight if hardware commissioning delays exceed 60 days.",
        ],
      },
      market_agent: {
        agentId: "market_agent",
        score: 79,
        verdictSummary:
          "Clear buyer pain around peak-demand tariffs, with CFO-led ROI shortening otherwise slow OT procurement.",
        keyFindings: [
          "Cold-storage and mid-market manufacturing face rising utility demand charges.",
          "4-month sales cycle claim needs validation across non-pilot accounts.",
        ],
      },
    },
    strengths: [
      "Verified 21% peak-demand charge reduction across three live industrial pilots.",
      "Vendor-agnostic orchestration addresses real fragmentation in mixed-battery sites.",
      "Clear CFO-aligned ROI narrative rather than abstract sustainability positioning.",
    ],
    weaknesses: [
      "Revenue-share component introduces metering dispute risk and delayed cash collection.",
      "Heavy reliance on third-party EPCs for early installation quality.",
      "Limited evidence of self-serve or low-touch onboarding.",
    ],
    majorRisks: [
      "Battery OEMs (Tesla, Fluence) expanding cross-fleet software capabilities.",
      "OT cybersecurity and utility interconnection compliance slowing deployments.",
      "CAC payback exceeding 14 months if commissioning requires custom engineering.",
    ],
    recommendations: [
      "Standardize an automated utility-meter audit protocol to eliminate savings-share disputes.",
      "Convert at least one pilot customer to a multi-site annual contract before raising Series A.",
      "Track fully loaded implementation hours per site to keep software gross margin above 75%.",
    ],
  },
};

export function generateEvaluationFromSession(
  session: PitchSession
): PitchEvaluation {
  if (session.evaluationId && MOCK_DEMO_EVALUATIONS[session.evaluationId]) {
    return MOCK_DEMO_EVALUATIONS[session.evaluationId];
  }

  const founderTurns = session.messages.filter(
    (m) => m.authorType === "founder"
  ).length;
  const agentTurns = session.messages.filter(
    (m) => m.authorType === "agent"
  ).length;

  // Deterministic, transparent client-side scorecard derived from session depth
  // (marked isMocked: true because backend does not yet expose an evaluation scoring endpoint).
  const baseScore = Math.min(84, 62 + founderTurns * 5 + Math.min(agentTurns, 6));
  const vcScore = Math.min(88, baseScore + 2);
  const quantScore = Math.max(54, baseScore - 4);
  const insightScore = Math.min(86, baseScore + 1);

  const readiness =
    baseScore >= 80
      ? "Investment Ready"
      : baseScore >= 68
        ? "Conditional — Needs Validation"
        : "Early — High Execution Risk";

  return {
    id: `eval_${session.id}`,
    sessionId: session.id,
    startupName: session.pitch.startupName,
    industry: session.pitch.industry,
    overallScore: baseScore,
    readiness,
    generatedAt: new Date().toISOString(),
    isMocked: true,
    dimensions: [
      { label: "Problem Urgency", score: Math.min(90, baseScore + 5) },
      { label: "Defensibility", score: vcScore },
      { label: "Unit Economics", score: quantScore },
      { label: "Market Timing", score: insightScore },
      { label: "GTM Realism", score: Math.max(55, baseScore - 2) },
    ],
    agentAssessments: {
      vc_agent: {
        agentId: "vc_agent",
        score: vcScore,
        verdictSummary: `VERDICT evaluated ${session.pitch.startupName}'s strategic moat and capital efficiency across ${session.currentRound} interrogation round(s).`,
        keyFindings: [
          `Target raise (${session.pitch.fundingRequirement}) requires clear milestone-to-Series-A linkage.`,
          "Defensibility hinges on proprietary distribution or data compounding beyond initial launch.",
        ],
      },
      finance_agent: {
        agentId: "finance_agent",
        score: quantScore,
        verdictSummary: `QUANT stress-tested ${session.pitch.revenueModel} against customer acquisition and delivery costs.`,
        keyFindings: [
          "Requires explicit CAC payback and gross margin sensitivity benchmarks.",
          "Runway allocation should isolate R&D burn from repeatable GTM spend.",
        ],
      },
      market_agent: {
        agentId: "market_agent",
        score: insightScore,
        verdictSummary: `INSIGHT examined buyer urgency for ${session.pitch.targetAudience} and incumbent switching friction.`,
        keyFindings: [
          "Early adopters must demonstrate measurable willingness to pay over status-quo workarounds.",
          "Sales cycle length and onboarding friction are the primary GTM bottlenecks.",
        ],
      },
    },
    strengths: [
      `Clear problem framing in ${session.pitch.industry}.`,
      `Defined initial customer segment: ${session.pitch.targetAudience}.`,
      `Completed ${founderTurns} defense turn(s) in the DEVIL Panel Room.`,
    ],
    weaknesses: [
      "Quantitative unit-economics benchmarks (CAC, LTV, gross margin) need tighter empirical backing.",
      "Competitive response from entrenched incumbents requires a sharper wedge.",
    ],
    majorRisks: [
      "Longer-than-projected enterprise or mid-market procurement cycles compressing runway.",
      "Pricing resistance if ROI is not verifiable within the first 30–60 days.",
    ],
    recommendations: [
      "Document 3–5 concrete customer discovery metrics (conversion rate, payback, retention) before investor outreach.",
      "Prepare a 12-month milestone sensitivity table tied directly to your requested raise.",
      "Run an additional panel round focused specifically on QUANT's unit-economics objections.",
    ],
  };
}

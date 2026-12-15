export type AgentId = "vc_agent" | "finance_agent" | "market_agent";

export type AgentPersonaKey = "VERDICT" | "QUANT" | "INSIGHT";

export interface AgentConfig {
  id: AgentId;
  code: AgentPersonaKey;
  role: string;
  title: string;
  tagline: string;
  description: string;
  focusAreas: string[];
  colorVar: string;
  colorHex: string;
  badgeClass: string;
  borderClass: string;
  textClass: string;
  bgSoftClass: string;
}

export const AGENTS: Record<AgentId, AgentConfig> = {
  vc_agent: {
    id: "vc_agent",
    code: "VERDICT",
    role: "Skeptical Venture Capitalist",
    title: "VERDICT",
    tagline: "Capital efficiency, moat durability, and founder conviction.",
    description:
      "Interrogates strategic defensibility, unfair advantage, timing, and whether the venture can return a fund.",
    focusAreas: [
      "Defensibility & Moat",
      "Founder-Market Fit",
      "Capital Allocation",
      "Exit Potential",
    ],
    colorVar: "var(--color-agent-verdict)",
    colorHex: "#C9A45C",
    badgeClass: "bg-agent-verdict/15 text-agent-verdict border-agent-verdict/30",
    borderClass: "border-agent-verdict/40",
    textClass: "text-agent-verdict",
    bgSoftClass: "bg-agent-verdict/10",
  },
  finance_agent: {
    id: "finance_agent",
    code: "QUANT",
    role: "Financial Analyst",
    title: "QUANT",
    tagline: "Unit economics, burn discipline, and margin reality.",
    description:
      "Stress-tests CAC/LTV ratios, gross margins, payback periods, and capital runway assumptions.",
    focusAreas: [
      "Unit Economics",
      "Gross Margin & Burn",
      "Revenue Model Viability",
      "Runway & Milestones",
    ],
    colorVar: "var(--color-agent-quant)",
    colorHex: "#6FA8DC",
    badgeClass: "bg-agent-quant/15 text-agent-quant border-agent-quant/30",
    borderClass: "border-agent-quant/40",
    textClass: "text-agent-quant",
    bgSoftClass: "bg-agent-quant/10",
  },
  market_agent: {
    id: "market_agent",
    code: "INSIGHT",
    role: "Market Realist",
    title: "INSIGHT",
    tagline: "Distribution friction, buyer urgency, and competitive reality.",
    description:
      "Challenges TAM/SAM claims, customer acquisition channels, switching costs, and incumbent response.",
    focusAreas: [
      "Willingness to Pay",
      "Go-To-Market Friction",
      "Competitive Landscape",
      "Timing & Adoption",
    ],
    colorVar: "var(--color-agent-insight)",
    colorHex: "#72B69A",
    badgeClass: "bg-agent-insight/15 text-agent-insight border-agent-insight/30",
    borderClass: "border-agent-insight/40",
    textClass: "text-agent-insight",
    bgSoftClass: "bg-agent-insight/10",
  },
};

export const AGENT_LIST: AgentConfig[] = [
  AGENTS.vc_agent,
  AGENTS.finance_agent,
  AGENTS.market_agent,
];

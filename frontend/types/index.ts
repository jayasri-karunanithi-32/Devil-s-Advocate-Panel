import type { AgentId } from "@/config/agents";

// ==========================================
// Backend API Contracts (verified against backend/main.py)
// ==========================================

export interface BackendPromptRequest {
  prompt: string;
  session_id?: string;
}

export interface BackendAgentResponse {
  agent_id: AgentId;
  agent_name: string;
  answer: string;
}

export interface BackendAnalyzeResponse {
  prompt: string;
  responses: BackendAgentResponse[];
  consolidated_summary?: string;
}

export interface BackendChatResponse {
  agent_id: AgentId;
  agent_name: string;
  prompt: string;
  answer: string;
}

export interface BackendHealthResponse {
  status: string;
}

export interface BackendCurrencyRateResponse {
  base: string;
  target: string;
  rate: number | null;
}

// ==========================================
// Frontend Domain & Session Models
// ==========================================

export interface PitchSubmission {
  startupName: string;
  industry: string;
  problemStatement: string;
  proposedSolution: string;
  targetAudience: string;
  businessModel: string;
  revenueModel: string;
  fundingRequirement: string;
  additionalDescription?: string;
}

export type SessionStatus = "active" | "completed" | "draft";

export type MessageAuthorType = "founder" | "agent" | "system";

export interface PanelMessage {
  id: string;
  round: number;
  authorType: MessageAuthorType;
  agentId?: AgentId;
  agentName?: string;
  content: string;
  createdAt: string;
  targetAgentId?: AgentId;
  channel?: "panel" | "direct";
}

export interface PitchSession {
  id: string;
  pitch: PitchSubmission;
  status: SessionStatus;
  currentRound: number;
  maxRounds: number;
  messages: PanelMessage[];
  createdAt: string;
  updatedAt: string;
  isDemo?: boolean;
  evaluationId?: string;
}

export type InvestmentReadiness =
  | "Investment Ready"
  | "Conditional — Needs Validation"
  | "Early — High Execution Risk"
  | "Not Ready";

export interface AgentAssessment {
  agentId: AgentId;
  score: number;
  verdictSummary: string;
  keyFindings: string[];
}

export interface PitchEvaluation {
  id: string;
  sessionId: string;
  startupName: string;
  industry: string;
  overallScore: number;
  readiness: InvestmentReadiness;
  generatedAt: string;
  isMocked: boolean;
  dimensions: {
    label: string;
    score: number;
  }[];
  agentAssessments: {
    vc_agent: AgentAssessment;
    finance_agent: AgentAssessment;
    market_agent: AgentAssessment;
  };
  strengths: string[];
  weaknesses: string[];
  majorRisks: string[];
  recommendations: string[];
}

import { Scale, TrendingUp, Compass } from "lucide-react";
import { AGENTS, type AgentId } from "@/config/agents";
import { cn } from "@/lib/utils";

export function AgentIcon({
  agentId,
  className,
}: {
  agentId: AgentId;
  className?: string;
}) {
  switch (agentId) {
    case "vc_agent":
      return <Scale className={cn("h-4 w-4 text-agent-verdict", className)} />;
    case "finance_agent":
      return <TrendingUp className={cn("h-4 w-4 text-agent-quant", className)} />;
    case "market_agent":
      return <Compass className={cn("h-4 w-4 text-agent-insight", className)} />;
  }
}

export function AgentIdentityBadge({
  agentId,
  showRole = false,
  className,
}: {
  agentId: AgentId;
  showRole?: boolean;
  className?: string;
}) {
  const agent = AGENTS[agentId];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
        agent.badgeClass,
        className
      )}
    >
      <AgentIcon agentId={agentId} className="h-3.5 w-3.5" />
      <span className="font-semibold tracking-wide">{agent.code}</span>
      {showRole && (
        <span className="text-secondary font-normal">· {agent.role}</span>
      )}
    </span>
  );
}

"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileBarChart2,
  Loader2,
  Send,
} from "lucide-react";
import { AGENTS, AGENT_LIST, type AgentId } from "@/config/agents";
import { AgentIcon } from "@/components/agents/agent-badge";
import { PersonaColumn } from "@/components/pitch/persona-column";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useSession } from "@/hooks/use-sessions";
import { convertUsdTextToInr } from "@/lib/currency";
import { cn, formatDate, generateId } from "@/lib/utils";
import { ApiError } from "@/services/api/client";
import {
  formatDirectChatPrompt,
  formatFollowUpPrompt,
  formatPitchPrompt,
  panelApi,
} from "@/services/api/panel";
import type { BackendAgentResponse, PanelMessage, SessionStatus } from "@/types";

export function PanelRoom({ sessionId }: { sessionId: string }) {
  const router = useRouter();
  const { session, isLoaded, setSession } = useSession(sessionId);

  const [usdInrRate, setUsdInrRate] = useState<number | null>(null);
  const [showBrief, setShowBrief] = useState(false);
  const [focusedAgent, setFocusedAgent] = useState<AgentId | null>(null);

  const [panelReply, setPanelReply] = useState("");
  const [isPanelSending, setIsPanelSending] = useState(false);
  const [panelError, setPanelError] = useState<string | null>(null);

  const [thinkingAgents, setThinkingAgents] = useState<Record<AgentId, boolean>>({
    vc_agent: false,
    finance_agent: false,
    market_agent: false,
  });
  const [deletingAgent, setDeletingAgent] = useState<AgentId | null>(null);
  const [agentErrors, setAgentErrors] = useState<Record<AgentId, string | null>>({
    vc_agent: null,
    finance_agent: null,
    market_agent: null,
  });
  const [streamingContent, setStreamingContent] = useState<Record<AgentId, string>>({
    vc_agent: "",
    finance_agent: "",
    market_agent: "",
  });
  const [streamingRound, setStreamingRound] = useState<number | null>(null);
  const [streamCompletedMessages, setStreamCompletedMessages] = useState<
    Partial<Record<AgentId, PanelMessage>>
  >({});

  const columnRefs = useRef<Partial<Record<AgentId, HTMLElement | null>>>({});
  const autoStartedSessionRef = useRef<string | null>(null);
  const streamAbortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    let active = true;
    panelApi.getCurrencyRate().then((res) => {
      if (active) setUsdInrRate(res.rate);
    });
    return () => {
      active = false;
    };
  }, []);

  function scrollToPersona(agentId: AgentId) {
    setFocusedAgent(agentId);
    columnRefs.current[agentId]?.scrollIntoView({
      behavior: "smooth",
      block: "nearest",
      inline: "nearest",
    });
  }

  async function handleDirectChat(
    agentId: AgentId,
    text: string
  ): Promise<boolean> {
    if (!session) return false;

    setAgentErrors((prev) => ({ ...prev, [agentId]: null }));
    setThinkingAgents((prev) => ({ ...prev, [agentId]: true }));

    const personaHistory = session.messages.filter(
      (m) =>
        (m.channel !== "direct" && m.agentId === agentId) ||
        (m.channel === "direct" &&
          (m.targetAgentId === agentId || m.agentId === agentId))
    );

    const founderMessage: PanelMessage = {
      id: generateId("msg"),
      round: session.currentRound,
      authorType: "founder",
      targetAgentId: agentId,
      channel: "direct",
      content: text,
      createdAt: new Date().toISOString(),
    };

    try {
      const prompt = formatDirectChatPrompt(
        session.pitch,
        personaHistory,
        text
      );
      const reply = await panelApi.chatWithAgent(agentId, prompt, session.id);

      const agentMessage: PanelMessage = {
        id: generateId("msg"),
        round: session.currentRound,
        authorType: "agent",
        agentId: reply.agent_id,
        agentName: reply.agent_name,
        targetAgentId: agentId,
        channel: "direct",
        content: reply.answer,
        createdAt: new Date().toISOString(),
      };

      const updated = await panelApi.updateSession(session.id, {
        messages: [...session.messages, founderMessage, agentMessage],
      });
      setSession(updated);
      return true;
    } catch (error) {
      const msg =
        error instanceof ApiError
          ? error.detail
          : `Unable to reach ${AGENTS[agentId].code}. Your message was preserved.`;
      setAgentErrors((prev) => ({ ...prev, [agentId]: msg }));
      return false;
    } finally {
      setThinkingAgents((prev) => ({ ...prev, [agentId]: false }));
    }
  }

  async function handleDeleteDirectChat(agentId: AgentId) {
    if (!session) return;
    setDeletingAgent(agentId);
    setAgentErrors((prev) => ({ ...prev, [agentId]: null }));
    try {
      const updated = await panelApi.deleteAgentChat(session.id, agentId);
      setSession(updated);
    } catch (error) {
      const msg =
        error instanceof ApiError
          ? error.detail
          : `Failed to delete ${AGENTS[agentId].code} chat.`;
      setAgentErrors((prev) => ({ ...prev, [agentId]: msg }));
    } finally {
      setDeletingAgent(null);
    }
  }

  useEffect(() => {
    return () => {
      streamAbortRef.current?.abort();
    };
  }, []);

  const runPanelStream = useCallback(
    async ({
      activeSessionId,
      prompt,
      round,
      baseMessages,
      nextStatus,
    }: {
      activeSessionId: string;
      prompt: string;
      round: number;
      baseMessages: PanelMessage[];
      nextStatus?: SessionStatus;
    }): Promise<boolean> => {
      streamAbortRef.current?.abort();
      const controller = new AbortController();
      streamAbortRef.current = controller;

      setPanelError(null);
      setIsPanelSending(true);
      setStreamingRound(round);
      setStreamingContent({
        vc_agent: "",
        finance_agent: "",
        market_agent: "",
      });
      setStreamCompletedMessages({});
      setAgentErrors({
        vc_agent: null,
        finance_agent: null,
        market_agent: null,
      });
      setThinkingAgents({
        vc_agent: true,
        finance_agent: true,
        market_agent: true,
      });

      let completedFromServer: BackendAgentResponse[] = [];
      let hadAgentErrors = false;

      try {
        await panelApi.analyzePitchStream(
          prompt,
          activeSessionId,
          {
            onChunk: (agentId, delta) => {
              setStreamingContent((prev) => ({
                ...prev,
                [agentId]: prev[agentId] + delta,
              }));
            },
            onAgentDone: (agentId, agentName, answer) => {
              const completedMessage: PanelMessage = {
                id: generateId("msg"),
                round,
                authorType: "agent",
                agentId,
                agentName,
                channel: "panel",
                content: answer,
                createdAt: new Date().toISOString(),
              };
              setThinkingAgents((prev) => ({ ...prev, [agentId]: false }));
              setStreamingContent((prev) => ({ ...prev, [agentId]: "" }));
              setStreamCompletedMessages((prev) => ({
                ...prev,
                [agentId]: completedMessage,
              }));
            },
            onAgentError: (agentId, errorMsg) => {
              hadAgentErrors = true;
              setThinkingAgents((prev) => ({ ...prev, [agentId]: false }));
              setAgentErrors((prev) => ({ ...prev, [agentId]: errorMsg }));
            },
            onDone: (responses) => {
              completedFromServer = responses;
            },
          },
          controller.signal
        );

        if (controller.signal.aborted) return false;

        if (completedFromServer.length === 0) {
          setPanelError(
            "All investor personas failed to respond. Please try again."
          );
          return false;
        }

        const respTime = new Date().toISOString();
        const agentMessages: PanelMessage[] = completedFromServer.map((res) => ({
          id: generateId("msg"),
          round,
          authorType: "agent",
          agentId: res.agent_id,
          agentName: res.agent_name,
          channel: "panel",
          content: res.answer,
          createdAt: respTime,
        }));

        const updated = await panelApi.updateSession(activeSessionId, {
          messages: [...baseMessages, ...agentMessages],
          currentRound: round,
          ...(nextStatus ? { status: nextStatus } : {}),
        });
        setSession(updated);
        setStreamCompletedMessages({});
        setStreamingContent({
          vc_agent: "",
          finance_agent: "",
          market_agent: "",
        });
        setStreamingRound(null);
        return !hadAgentErrors;
      } catch (error) {
        if (controller.signal.aborted) return false;
        setPanelError(
          error instanceof ApiError
            ? error.detail
            : "Failed to reach the investor panel. Your response has been preserved."
        );
        return false;
      } finally {
        if (streamAbortRef.current === controller) {
          streamAbortRef.current = null;
        }
        setIsPanelSending(false);
        setThinkingAgents({
          vc_agent: false,
          finance_agent: false,
          market_agent: false,
        });
      }
    },
    [setSession]
  );

  useEffect(() => {
    if (
      !isLoaded ||
      !session ||
      session.messages.length > 0 ||
      session.currentRound !== 1 ||
      session.status !== "active"
    ) {
      return;
    }
    if (autoStartedSessionRef.current === session.id) {
      return;
    }
    autoStartedSessionRef.current = session.id;

    const initialPrompt = formatPitchPrompt(session.pitch);
    void runPanelStream({
      activeSessionId: session.id,
      prompt: initialPrompt,
      round: 1,
      baseMessages: [],
    });
  }, [isLoaded, session, runPanelStream]);

  async function handleFullPanelSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!session) return;

    const trimmed = panelReply.trim();
    if (!trimmed) {
      setPanelError("Enter your defense before submitting to the full panel.");
      return;
    }

    const nextRound = Math.min(session.currentRound + 1, session.maxRounds);
    const now = new Date().toISOString();

    const founderMessage: PanelMessage = {
      id: generateId("msg"),
      round: nextRound,
      authorType: "founder",
      channel: "panel",
      content: trimmed,
      createdAt: now,
    };

    const panelOnlyHistory = session.messages.filter(
      (m) => m.channel !== "direct"
    );
    const prompt = formatFollowUpPrompt(
      session.pitch,
      panelOnlyHistory,
      trimmed,
      nextRound
    );
    const nextStatus =
      nextRound >= session.maxRounds ? "completed" : session.status;

    const ok = await runPanelStream({
      activeSessionId: session.id,
      prompt,
      round: nextRound,
      baseMessages: [...session.messages, founderMessage],
      nextStatus,
    });
    if (ok) {
      setPanelReply("");
    }
  }

  async function handleConcludeSession() {
    if (!session) return;
    try {
      const updated = await panelApi.updateSession(session.id, {
        status: "completed",
      });
      setSession(updated);
    } catch {
      // Proceed to evaluation view even if status update fails
    }
    router.push(`/evaluation/${session.id}`);
  }

  if (!isLoaded) {
    return (
      <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6 lg:px-8 space-y-5">
        <Skeleton className="h-24 w-full" />
        <div className="grid gap-5 lg:grid-cols-3">
          <Skeleton className="h-[520px]" />
          <Skeleton className="h-[520px]" />
          <Skeleton className="h-[520px]" />
        </div>
      </div>
    );
  }

  if (!session) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-semibold text-primary">
          Pitch Session Not Found
        </h1>
        <p className="text-sm text-secondary">
          This session does not exist in your workspace or has been cleared.
        </p>
        <div className="flex justify-center gap-3 pt-2">
          <Link href="/dashboard">
            <Button variant="outline">Return to Dashboard</Button>
          </Link>
          <Link href="/pitch/new">
            <Button>Submit New Pitch</Button>
          </Link>
        </div>
      </div>
    );
  }

  const progressPct = Math.round(
    (session.currentRound / session.maxRounds) * 100
  );
  const fundingDisplay = convertUsdTextToInr(
    session.pitch.fundingRequirement,
    usdInrRate
  );
  const revenueDisplay = convertUsdTextToInr(
    session.pitch.revenueModel,
    usdInrRate
  );

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6 lg:px-8 space-y-5">
      {/* Top Venture & Session Summary Bar */}
      <header className="rounded-xl border border-border bg-card p-4 sm:p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-1.5 text-xs font-medium text-secondary hover:text-primary transition-colors"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Dashboard
            </Link>
            <span className="text-border">|</span>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base sm:text-lg font-semibold text-primary">
                  {session.pitch.startupName}
                </h1>
                <Badge
                  variant={session.status === "completed" ? "success" : "gold"}
                >
                  {session.status === "completed" ? "Completed" : "Active Panel"}
                </Badge>
              </div>
              <p className="text-xs text-secondary">
                {session.pitch.industry} · {formatDate(session.createdAt)} · Ask:{" "}
                <span className="text-primary font-medium">{fundingDisplay}</span>
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="w-36 space-y-1">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-muted">Round</span>
                <span className="font-semibold text-gold">
                  {session.currentRound} / {session.maxRounds}
                </span>
              </div>
              <Progress value={progressPct} />
            </div>

            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setShowBrief((prev) => !prev)}
            >
              {showBrief ? (
                <>
                  Hide Brief <ChevronUp className="h-3.5 w-3.5" />
                </>
              ) : (
                <>
                  Pitch Brief <ChevronDown className="h-3.5 w-3.5" />
                </>
              )}
            </Button>

            <Button variant="outline" size="sm" onClick={handleConcludeSession}>
              <FileBarChart2 className="h-4 w-4 text-gold" />
              Final Evaluation
            </Button>
          </div>
        </div>

        {showBrief && (
          <div className="grid gap-4 border-t border-border pt-4 text-xs sm:grid-cols-3">
            <div>
              <span className="font-semibold uppercase tracking-wider text-muted text-[10px]">
                Problem Statement
              </span>
              <p className="mt-1 text-secondary leading-relaxed">
                {session.pitch.problemStatement}
              </p>
            </div>
            <div>
              <span className="font-semibold uppercase tracking-wider text-muted text-[10px]">
                Target ICP
              </span>
              <p className="mt-1 text-secondary leading-relaxed">
                {session.pitch.targetAudience}
              </p>
            </div>
            <div>
              <span className="font-semibold uppercase tracking-wider text-muted text-[10px]">
                Revenue Model
              </span>
              <p className="mt-1 text-secondary leading-relaxed">
                {revenueDisplay}
              </p>
            </div>
          </div>
        )}
      </header>

      {/* Side-by-Side 3-Persona Landscape Grid (Stacked on Mobile) */}
      <section
        aria-label="Investor Panel Responses"
        className="grid grid-cols-1 gap-5 lg:grid-cols-3 lg:items-start"
      >
        {AGENT_LIST.map((agent) => {
          const persistedPanelMessages = session.messages.filter(
            (m) =>
              m.channel !== "direct" &&
              m.authorType === "agent" &&
              m.agentId === agent.id
          );
          const completedStreamMsg = streamCompletedMessages[agent.id];
          const panelMessages = completedStreamMsg
            ? [...persistedPanelMessages, completedStreamMsg]
            : persistedPanelMessages;
          const directMessages = session.messages.filter(
            (m) =>
              m.channel === "direct" &&
              (m.targetAgentId === agent.id || m.agentId === agent.id)
          );

          return (
            <PersonaColumn
              key={agent.id}
              agent={agent}
              panelMessages={panelMessages}
              directMessages={directMessages}
              isThinking={thinkingAgents[agent.id]}
              isHighlighted={focusedAgent === agent.id}
              streamingText={streamingContent[agent.id]}
              streamingRound={streamingRound}
              onSendDirect={handleDirectChat}
              onDeleteDirect={handleDeleteDirectChat}
              isDeleting={deletingAgent === agent.id}
              error={agentErrors[agent.id]}
              columnRef={(el) => {
                columnRefs.current[agent.id] = el;
              }}
            />
          );
        })}
      </section>

      {/* Bottom Horizontal Persona Navigation & Full-Panel Defense Bar */}
      <footer className="rounded-xl border border-border bg-card p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
          <span className="text-xs font-semibold uppercase tracking-wider text-muted">
            Panel Navigation
          </span>
          <nav
            aria-label="Persona Navigation"
            className="flex flex-wrap items-center gap-2"
          >
            {AGENT_LIST.map((agent) => {
              const isThinking = thinkingAgents[agent.id];
              const hasResponded = session.messages.some(
                (m) => m.agentId === agent.id
              );
              const isActive = focusedAgent === agent.id;

              return (
                <button
                  key={agent.id}
                  type="button"
                  onClick={() => scrollToPersona(agent.id)}
                  className={cn(
                    "inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer",
                    isActive
                      ? agent.badgeClass
                      : "border-border bg-surface text-secondary hover:text-primary"
                  )}
                >
                  <AgentIcon agentId={agent.id} className="h-3.5 w-3.5" />
                  <span>{agent.code}</span>
                  <span className="text-[10px] opacity-80">
                    {isThinking ? (
                      <Loader2 className="h-3 w-3 animate-spin text-gold" />
                    ) : hasResponded ? (
                      <CheckCircle2 className="h-3 w-3 text-success" />
                    ) : (
                      "Standby"
                    )}
                  </span>
                </button>
              );
            })}
          </nav>
        </div>

        <form onSubmit={handleFullPanelSubmit} className="space-y-2.5">
          {panelError && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-error/40 bg-error/10 p-2.5 text-xs text-error"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{panelError}</span>
            </div>
          )}
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <Textarea
              value={panelReply}
              onChange={(e) => setPanelReply(e.target.value)}
              placeholder="Broadcast a full-panel defense to VERDICT, QUANT, and INSIGHT simultaneously..."
              rows={2}
              disabled={isPanelSending}
              className="flex-1 text-xs"
            />
            <Button
              type="submit"
              disabled={isPanelSending || !panelReply.trim()}
              className="sm:shrink-0"
            >
              {isPanelSending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Deliberating…
                </>
              ) : (
                <>
                  Broadcast to Panel
                  <Send className="h-3.5 w-3.5" />
                </>
              )}
            </Button>
          </div>
        </form>
      </footer>
    </div>
  );
}

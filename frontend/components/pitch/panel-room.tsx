"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  FileBarChart2,
  Loader2,
  Send,
  User,
} from "lucide-react";
import { AGENTS, AGENT_LIST, type AgentId } from "@/config/agents";
import { AgentIcon, AgentIdentityBadge } from "@/components/agents/agent-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useIsHydrated } from "@/hooks/use-sessions";
import { cn, formatDate, formatTime, generateId } from "@/lib/utils";
import { ApiError } from "@/services/api/client";
import { formatFollowUpPrompt, panelApi } from "@/services/api/panel";
import { sessionStore } from "@/services/storage/session-store";
import type { PanelMessage, PitchSession } from "@/types";

type TargetAudienceMode = "all" | AgentId;

export function PanelRoom({ sessionId }: { sessionId: string }) {
  const router = useRouter();
  const isLoaded = useIsHydrated();
  const [sessionOverride, setSessionOverride] = useState<PitchSession | null>(
    null
  );
  const session = isLoaded
    ? (sessionOverride ?? sessionStore.getSession(sessionId) ?? null)
    : null;

  const [replyText, setReplyText] = useState("");
  const [targetMode, setTargetMode] = useState<TargetAudienceMode>("all");
  const [isSending, setIsSending] = useState(false);
  const [activeAgents, setActiveAgents] = useState<AgentId[]>([]);
  const [sendError, setSendError] = useState<string | null>(null);

  const feedEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [session?.messages.length, isSending]);

  async function handleSubmitReply(e: React.FormEvent) {
    e.preventDefault();
    if (!session) return;

    const trimmed = replyText.trim();
    if (!trimmed) {
      setSendError("Enter your response before submitting to the panel.");
      return;
    }

    setSendError(null);
    setIsSending(true);

    const nextRound = Math.min(session.currentRound + 1, session.maxRounds);
    const now = new Date().toISOString();

    const founderMessage: PanelMessage = {
      id: generateId("msg"),
      round: nextRound,
      authorType: "founder",
      content: trimmed,
      createdAt: now,
    };

    const respondingAgents: AgentId[] =
      targetMode === "all"
        ? ["vc_agent", "finance_agent", "market_agent"]
        : [targetMode];
    setActiveAgents(respondingAgents);

    try {
      const prompt = formatFollowUpPrompt(
        session.pitch,
        session.messages,
        trimmed,
        nextRound
      );

      let agentMessages: PanelMessage[] = [];

      if (targetMode === "all") {
        const analysis = await panelApi.analyzePitch(prompt);
        const respTime = new Date().toISOString();
        agentMessages = analysis.responses.map((res) => ({
          id: generateId("msg"),
          round: nextRound,
          authorType: "agent",
          agentId: res.agent_id,
          agentName: res.agent_name,
          content: res.answer,
          createdAt: respTime,
        }));
      } else {
        const single = await panelApi.chatWithAgent(targetMode, prompt);
        agentMessages = [
          {
            id: generateId("msg"),
            round: nextRound,
            authorType: "agent",
            agentId: single.agent_id,
            agentName: single.agent_name,
            content: single.answer,
            createdAt: new Date().toISOString(),
          },
        ];
      }

      const nextStatus =
        nextRound >= session.maxRounds ? "completed" : session.status;

      const updated = sessionStore.appendMessages(
        session.id,
        [founderMessage, ...agentMessages],
        { nextRound, status: nextStatus }
      );

      if (updated) {
        setSessionOverride(updated);
      }
      setReplyText("");
    } catch (error) {
      // Preserve replyText on error so founder never loses their defense
      if (error instanceof ApiError) {
        setSendError(error.detail);
      } else {
        setSendError(
          "Failed to reach the investor panel. Your response has been preserved—please retry."
        );
      }
    } finally {
      setIsSending(false);
      setActiveAgents([]);
    }
  }

  function handleConcludeSession() {
    if (!session) return;
    const updated = sessionStore.updateSession(session.id, (prev) => ({
      ...prev,
      status: "completed",
      updatedAt: new Date().toISOString(),
    }));
    if (updated) setSessionOverride(updated);
    router.push(`/evaluation/${session.id}`);
  }

  if (!isLoaded) {
    return (
      <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6 lg:px-8">
        <div className="grid gap-6 lg:grid-cols-12">
          <Skeleton className="h-[540px] lg:col-span-3" />
          <Skeleton className="h-[540px] lg:col-span-6" />
          <Skeleton className="h-[540px] lg:col-span-3" />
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
          This session does not exist in your local workspace or has been
          cleared.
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

  // Group messages by round for clear round transitions
  const roundsMap = new Map<number, PanelMessage[]>();
  for (const msg of session.messages) {
    const list = roundsMap.get(msg.round) ?? [];
    list.push(msg);
    roundsMap.set(msg.round, list);
  }
  const roundNumbers = Array.from(roundsMap.keys()).sort((a, b) => a - b);

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6 lg:px-8">
      <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
        {/* LEFT SIDEBAR: Session Info, Pitch Details, Round Progress, Navigation */}
        <aside className="space-y-4 lg:col-span-3 lg:sticky lg:top-20">
          <div className="rounded-xl border border-border bg-card p-5 space-y-5">
            <div className="flex items-center justify-between">
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-secondary hover:text-primary transition-colors"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Dashboard
              </Link>
              <Badge
                variant={session.status === "completed" ? "success" : "gold"}
              >
                {session.status === "completed" ? "Completed" : "Active Panel"}
              </Badge>
            </div>

            <div className="space-y-1">
              <h1 className="text-lg font-semibold text-primary leading-snug">
                {session.pitch.startupName}
              </h1>
              <p className="text-xs text-secondary">{session.pitch.industry}</p>
              <p className="text-[11px] text-muted">
                Session {session.id} · {formatDate(session.createdAt)}
              </p>
            </div>

            {/* Round Progress */}
            <div className="space-y-2 border-t border-border pt-4">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-secondary">
                  Interrogation Progress
                </span>
                <span className="font-semibold text-gold">
                  Round {session.currentRound} / {session.maxRounds}
                </span>
              </div>
              <Progress value={progressPct} />
            </div>

            {/* Pitch Details */}
            <div className="space-y-3 border-t border-border pt-4 text-xs">
              <div>
                <span className="font-semibold uppercase tracking-wider text-muted text-[10px]">
                  Funding Ask
                </span>
                <p className="mt-0.5 text-primary font-medium">
                  {session.pitch.fundingRequirement}
                </p>
              </div>
              <div>
                <span className="font-semibold uppercase tracking-wider text-muted text-[10px]">
                  Revenue Model
                </span>
                <p className="mt-0.5 text-secondary leading-relaxed">
                  {session.pitch.revenueModel}
                </p>
              </div>
              <div>
                <span className="font-semibold uppercase tracking-wider text-muted text-[10px]">
                  Problem Statement
                </span>
                <p className="mt-0.5 text-secondary leading-relaxed line-clamp-4">
                  {session.pitch.problemStatement}
                </p>
              </div>
              <div>
                <span className="font-semibold uppercase tracking-wider text-muted text-[10px]">
                  Target ICP
                </span>
                <p className="mt-0.5 text-secondary leading-relaxed">
                  {session.pitch.targetAudience}
                </p>
              </div>
            </div>

            <div className="border-t border-border pt-4 space-y-2">
              <Button
                variant="outline"
                className="w-full"
                onClick={handleConcludeSession}
              >
                <FileBarChart2 className="h-4 w-4 text-gold" />
                View Final Evaluation
              </Button>
            </div>
          </div>
        </aside>

        {/* CENTER PANEL: Investor Conversation & Founder Input */}
        <section
          aria-label="Investor Panel Conversation"
          className="flex flex-col rounded-xl border border-border bg-surface lg:col-span-6 min-h-[680px] max-h-[calc(100vh-7rem)]"
        >
          {/* Panel Header */}
          <div className="flex items-center justify-between border-b border-border bg-card px-5 py-3.5 rounded-t-xl">
            <div>
              <h2 className="text-sm font-semibold text-primary">
                Devil&apos;s Advocate Panel Room
              </h2>
              <p className="text-xs text-muted">
                Defend your assumptions across structured diligence rounds.
              </p>
            </div>
            <Badge variant="default">
              {session.messages.length} Messages
            </Badge>
          </div>

          {/* Conversation Feed */}
          <div className="flex-1 overflow-y-auto px-5 py-5 space-y-6">
            {roundNumbers.map((roundNum) => {
              const msgs = roundsMap.get(roundNum) ?? [];
              return (
                <div key={roundNum} className="space-y-4">
                  {/* Round Transition Divider */}
                  <div className="relative flex items-center py-1">
                    <div className="flex-grow border-t border-border" />
                    <span className="mx-3 rounded-full border border-border bg-card px-3 py-0.5 text-[11px] font-semibold uppercase tracking-widest text-gold">
                      Round {roundNum}
                    </span>
                    <div className="flex-grow border-t border-border" />
                  </div>

                  {msgs.map((msg) => {
                    if (msg.authorType === "founder") {
                      return (
                        <motion.div
                          key={msg.id}
                          initial={{ opacity: 0, y: 6 }}
                          animate={{ opacity: 1, y: 0 }}
                          transition={{ duration: 0.2 }}
                          className="flex justify-end"
                        >
                          <div className="max-w-[88%] rounded-xl border border-gold/35 bg-elevated p-4 space-y-2">
                            <div className="flex items-center justify-between gap-4">
                              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-gold-soft">
                                <User className="h-3.5 w-3.5" />
                                FOUNDER DEFENSE
                              </span>
                              <span className="text-[11px] text-muted">
                                {formatTime(msg.createdAt)}
                              </span>
                            </div>
                            <p className="text-sm text-primary whitespace-pre-wrap leading-relaxed">
                              {msg.content}
                            </p>
                          </div>
                        </motion.div>
                      );
                    }

                    const agentId = msg.agentId ?? "vc_agent";
                    const agent = AGENTS[agentId];
                    return (
                      <motion.div
                        key={msg.id}
                        initial={{ opacity: 0, y: 6 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 0.2 }}
                        className="flex justify-start"
                      >
                        <div
                          className={cn(
                            "max-w-[92%] rounded-xl border bg-card p-4 space-y-2.5",
                            agent.borderClass
                          )}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-3">
                            <AgentIdentityBadge
                              agentId={agentId}
                              showRole
                            />
                            <span className="text-[11px] text-muted">
                              {formatTime(msg.createdAt)}
                            </span>
                          </div>
                          <p className="text-sm text-primary/95 whitespace-pre-wrap leading-relaxed">
                            {msg.content}
                          </p>
                        </div>
                      </motion.div>
                    );
                  })}
                </div>
              );
            })}

            {isSending && (
              <div className="rounded-xl border border-gold/30 bg-card p-4 space-y-2">
                <div className="flex items-center gap-2 text-xs font-semibold text-gold">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Panel Deliberating…
                </div>
                <p className="text-xs text-secondary">
                  {activeAgents
                    .map((id) => `${AGENTS[id].code} (${AGENTS[id].role})`)
                    .join(", ")}{" "}
                  evaluating your response.
                </p>
              </div>
            )}

            <div ref={feedEndRef} />
          </div>

          {/* Founder Response Composer */}
          <form
            onSubmit={handleSubmitReply}
            className="border-t border-border bg-card p-4 rounded-b-xl space-y-3"
          >
            {sendError && (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-lg border border-error/40 bg-error/10 p-3 text-xs text-error"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{sendError}</span>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs text-muted">Address:</span>
              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setTargetMode("all")}
                  className={cn(
                    "rounded-full border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer",
                    targetMode === "all"
                      ? "border-gold/60 bg-gold/15 text-gold-soft"
                      : "border-border bg-surface text-secondary hover:text-primary"
                  )}
                >
                  Full Panel
                </button>
                {AGENT_LIST.map((agent) => (
                  <button
                    key={agent.id}
                    type="button"
                    onClick={() => setTargetMode(agent.id)}
                    className={cn(
                      "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer",
                      targetMode === agent.id
                        ? agent.badgeClass
                        : "border-border bg-surface text-secondary hover:text-primary"
                    )}
                  >
                    <AgentIcon agentId={agent.id} className="h-3 w-3" />
                    {agent.code}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-2">
              <Textarea
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
                placeholder={
                  targetMode === "all"
                    ? "Respond to the investor panel with concrete metrics, unit economics, or GTM evidence..."
                    : `Address ${AGENTS[targetMode].code} (${AGENTS[targetMode].role}) directly...`
                }
                rows={3}
                disabled={isSending}
              />
              <div className="flex items-center justify-between gap-3">
                <span className="text-[11px] text-muted">
                  Round {Math.min(session.currentRound + 1, session.maxRounds)}{" "}
                  response
                </span>
                <Button type="submit" disabled={isSending || !replyText.trim()}>
                  {isSending ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Submitting…
                    </>
                  ) : (
                    <>
                      Submit Response
                      <Send className="h-3.5 w-3.5" />
                    </>
                  )}
                </Button>
              </div>
            </div>
          </form>
        </section>

        {/* RIGHT SIDEBAR: Three Investor Agents & Live Status */}
        <aside className="space-y-4 lg:col-span-3 lg:sticky lg:top-20">
          <div className="rounded-xl border border-border bg-card p-5 space-y-4">
            <div className="space-y-1">
              <h2 className="text-sm font-semibold text-primary">
                Investor Panel Roster
              </h2>
              <p className="text-xs text-muted">
                Click an agent to address them directly in your next response.
              </p>
            </div>

            <div className="space-y-3">
              {AGENT_LIST.map((agent) => {
                const isThinking = activeAgents.includes(agent.id);
                const hasResponded = session.messages.some(
                  (m) => m.agentId === agent.id
                );
                const isSelected = targetMode === agent.id;

                return (
                  <button
                    key={agent.id}
                    type="button"
                    onClick={() =>
                      setTargetMode((prev) =>
                        prev === agent.id ? "all" : agent.id
                      )
                    }
                    className={cn(
                      "w-full text-left rounded-xl border p-3.5 transition-colors cursor-pointer space-y-2",
                      isSelected
                        ? `${agent.borderClass} bg-elevated`
                        : "border-border bg-surface hover:border-muted/60"
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <AgentIdentityBadge agentId={agent.id} />
                      <span className="inline-flex items-center gap-1.5 text-[11px] font-medium">
                        {isThinking ? (
                          <>
                            <Loader2 className="h-3 w-3 animate-spin text-gold" />
                            <span className="text-gold">Analyzing</span>
                          </>
                        ) : hasResponded ? (
                          <>
                            <CheckCircle2 className="h-3 w-3 text-success" />
                            <span className="text-success">Active</span>
                          </>
                        ) : (
                          <span className="text-muted">Standby</span>
                        )}
                      </span>
                    </div>

                    <div>
                      <p className="text-xs font-medium text-primary">
                        {agent.role}
                      </p>
                      <p className="mt-1 text-[11px] text-secondary leading-relaxed">
                        {agent.tagline}
                      </p>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}

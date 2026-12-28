"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Copy,
  Loader2,
  MessageSquare,
  Send,
  Trash2,
  User,
} from "lucide-react";
import type { AgentConfig, AgentId } from "@/config/agents";
import { AgentIdentityBadge } from "@/components/agents/agent-badge";
import { Button } from "@/components/ui/button";
import { MarkdownRenderer } from "@/components/ui/markdown-renderer";
import { Textarea } from "@/components/ui/textarea";
import { cn, formatTime } from "@/lib/utils";
import type { PanelMessage } from "@/types";

interface CopyButtonProps {
  text: string;
  label?: string;
}

function CopyButton({ text, label = "Copy" }: CopyButtonProps) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable
    }
  }

  return (
    <button
      type="button"
      onClick={handleCopy}
      title={copied ? "Copied" : label}
      aria-label={copied ? "Copied" : label}
      className="inline-flex items-center gap-1 rounded-md border border-border bg-surface px-2 py-1 text-[11px] text-secondary hover:text-primary hover:border-muted/70 transition-colors cursor-pointer"
    >
      {copied ? (
        <>
          <Check className="h-3 w-3 text-success" />
          <span className="text-success">Copied</span>
        </>
      ) : (
        <>
          <Copy className="h-3 w-3" />
          <span>Copy</span>
        </>
      )}
    </button>
  );
}

interface PersonaColumnProps {
  agent: AgentConfig;
  panelMessages: PanelMessage[];
  directMessages: PanelMessage[];
  isThinking: boolean;
  isHighlighted: boolean;
  streamingText?: string;
  streamingRound?: number | null;
  onSendDirect: (agentId: AgentId, text: string) => Promise<boolean>;
  onDeleteDirect: (agentId: AgentId) => Promise<void>;
  isDeleting: boolean;
  error: string | null;
  columnRef?: (el: HTMLElement | null) => void;
}

export function PersonaColumn({
  agent,
  panelMessages,
  directMessages,
  isThinking,
  isHighlighted,
  streamingText = "",
  streamingRound = null,
  onSendDirect,
  onDeleteDirect,
  isDeleting,
  error,
  columnRef,
}: PersonaColumnProps) {
  const [draft, setDraft] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const analysisScrollRef = useRef<HTMLDivElement | null>(null);

  const isStreamingActive = Boolean(streamingText) || (isThinking && streamingRound !== null);
  const hasAnyResponse =
    panelMessages.length > 0 || directMessages.length > 0 || Boolean(streamingText);

  useEffect(() => {
    if (isStreamingActive && analysisScrollRef.current) {
      analysisScrollRef.current.scrollTop = analysisScrollRef.current.scrollHeight;
    }
  }, [isStreamingActive, streamingText]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = draft.trim();
    if (!trimmed || isThinking) return;
    const ok = await onSendDirect(agent.id, trimmed);
    if (ok) {
      setDraft("");
    }
  }

  async function handleConfirmDelete() {
    await onDeleteDirect(agent.id);
    setConfirmDelete(false);
  }

  return (
    <article
      ref={columnRef}
      id={`persona-column-${agent.id}`}
      className={cn(
        "flex flex-col rounded-xl border bg-card transition-all",
        agent.borderClass,
        isHighlighted && "ring-1 ring-gold/60"
      )}
    >
      {/* Persona Header */}
      <div className="flex items-start justify-between gap-2 border-b border-border px-4 py-3.5">
        <div className="space-y-1">
          <AgentIdentityBadge agentId={agent.id} showRole />
          <p className="text-[11px] text-muted">{agent.tagline}</p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <span className="inline-flex items-center gap-1 text-[11px] font-medium">
            {isThinking ? (
              <>
                <Loader2 className="h-3 w-3 animate-spin text-gold" />
                <span className="text-gold">Analyzing</span>
              </>
            ) : hasAnyResponse ? (
              <>
                <CheckCircle2 className="h-3 w-3 text-success" />
                <span className="text-success">Active</span>
              </>
            ) : (
              <span className="text-muted">Standby</span>
            )}
          </span>
        </div>
      </div>

      {/* Original & Panel Analysis Section */}
      <div
        ref={analysisScrollRef}
        className="flex-1 space-y-4 overflow-y-auto p-4 max-h-[420px]"
      >
        {panelMessages.length === 0 && !isStreamingActive ? (
          <p className="text-xs text-muted italic">
            No panel analysis recorded yet for {agent.code}.
          </p>
        ) : (
          <>
            {panelMessages.map((msg) => (
              <div
                key={msg.id}
                className="rounded-lg border border-border/80 bg-surface/70 p-3.5 space-y-2.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-gold">
                    Round {msg.round} Analysis
                  </span>
                  <div className="flex items-center gap-2">
                    <span className="text-[11px] text-muted">
                      {formatTime(msg.createdAt)}
                    </span>
                    <CopyButton text={msg.content} label={`Copy ${agent.code} response`} />
                  </div>
                </div>
                <MarkdownRenderer content={msg.content} />
              </div>
            ))}

            {isStreamingActive && (
              <div className="rounded-lg border border-gold/40 bg-surface/70 p-3.5 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-gold">
                    Round {streamingRound ?? 1} Analysis
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-[11px] text-gold">
                    <Loader2 className="h-3 w-3 animate-spin" />
                    <span>Streaming…</span>
                  </span>
                </div>
                {streamingText ? (
                  <MarkdownRenderer content={streamingText} />
                ) : (
                  <div className="flex items-center gap-2 text-xs text-secondary py-1">
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-gold" />
                    <span>Generating {agent.code} analysis…</span>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>

      {/* Individual Persona Follow-Up Chat */}
      <div className="border-t border-border bg-surface/50 p-4 space-y-3 rounded-b-xl">
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-primary">
            <MessageSquare className="h-3.5 w-3.5 text-gold" />
            Chat with {agent.code}
            {directMessages.length > 0 && (
              <span className="text-[11px] font-normal text-muted">
                ({directMessages.length})
              </span>
            )}
          </span>

          {directMessages.length > 0 && !confirmDelete && (
            <button
              type="button"
              onClick={() => setConfirmDelete(true)}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-muted hover:text-error hover:bg-error/10 transition-colors cursor-pointer"
              title={`Delete ${agent.code} conversation`}
            >
              <Trash2 className="h-3 w-3" />
              <span>Clear Chat</span>
            </button>
          )}
        </div>

        {confirmDelete && (
          <div className="flex items-center justify-between gap-2 rounded-lg border border-error/40 bg-error/10 px-3 py-2 text-xs">
            <span className="text-error font-medium">
              Delete {agent.code} chat?
            </span>
            <div className="flex items-center gap-1.5">
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setConfirmDelete(false)}
                disabled={isDeleting}
                className="h-7 px-2 text-[11px]"
              >
                Cancel
              </Button>
              <Button
                type="button"
                size="sm"
                onClick={handleConfirmDelete}
                disabled={isDeleting}
                className="h-7 px-2 text-[11px] bg-error text-white hover:bg-error/90"
              >
                {isDeleting ? "Deleting..." : "Confirm"}
              </Button>
            </div>
          </div>
        )}

        {directMessages.length > 0 && (
          <div className="space-y-2.5 max-h-[260px] overflow-y-auto pr-1">
            {directMessages.map((msg) =>
              msg.authorType === "founder" ? (
                <div
                  key={msg.id}
                  className="ml-4 rounded-lg border border-gold/30 bg-elevated/80 p-3 space-y-1"
                >
                  <div className="flex items-center justify-between gap-2 text-[10px] text-gold-soft font-semibold">
                    <span className="inline-flex items-center gap-1">
                      <User className="h-3 w-3" />
                      YOU
                    </span>
                    <span className="text-muted font-normal">
                      {formatTime(msg.createdAt)}
                    </span>
                  </div>
                  <p className="text-xs text-primary whitespace-pre-wrap leading-relaxed">
                    {msg.content}
                  </p>
                </div>
              ) : (
                <div
                  key={msg.id}
                  className={cn(
                    "mr-2 rounded-lg border bg-card p-3 space-y-2",
                    agent.borderClass
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className={cn("text-[11px] font-semibold", agent.textClass)}>
                      {agent.code}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <span className="text-[10px] text-muted">
                        {formatTime(msg.createdAt)}
                      </span>
                      <CopyButton text={msg.content} label={`Copy ${agent.code} reply`} />
                    </div>
                  </div>
                  <MarkdownRenderer content={msg.content} />
                </div>
              )
            )}
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-error/40 bg-error/10 p-2.5 text-xs text-error"
          >
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-2">
          <Textarea
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder={`Ask ${agent.code} a follow-up...`}
            rows={2}
            disabled={isThinking}
            className="text-xs min-h-[58px]"
          />
          <div className="flex justify-end">
            <Button
              type="submit"
              size="sm"
              disabled={isThinking || !draft.trim()}
              className="h-8 px-3 text-xs"
            >
              {isThinking ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Thinking…
                </>
              ) : (
                <>
                  Send
                  <Send className="h-3 w-3" />
                </>
              )}
            </Button>
          </div>
        </form>
      </div>
    </article>
  );
}

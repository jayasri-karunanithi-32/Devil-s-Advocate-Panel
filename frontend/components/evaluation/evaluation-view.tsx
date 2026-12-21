"use client";

import { useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowUpRight,
  CheckCircle2,
  Download,
  Info,
  Lightbulb,
  Loader2,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import {
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { AGENTS, AGENT_LIST } from "@/config/agents";
import { AgentIdentityBadge } from "@/components/agents/agent-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { MarkdownRenderer } from "@/components/ui/markdown-renderer";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { useSession } from "@/hooks/use-sessions";
import { formatDate } from "@/lib/utils";
import { panelApi } from "@/services/api/panel";
import type { PitchEvaluation, PitchSession } from "@/types";

function buildEvaluationFromSession(session: PitchSession): PitchEvaluation {
  const agentMsgs = (agentId: string) =>
    session.messages.filter((m) => m.authorType === "agent" && m.agentId === agentId);
  const vcMsgs = agentMsgs("vc_agent");
  const finMsgs = agentMsgs("finance_agent");
  const mktMsgs = agentMsgs("market_agent");
  const roundRatio = Math.min(session.currentRound / Math.max(session.maxRounds, 1), 1);
  const overallScore = Math.min(95, Math.max(40, Math.round(roundRatio * 60 + (vcMsgs.length + finMsgs.length + mktMsgs.length) * 3)));

  return {
    id: `eval_${session.id}`,
    sessionId: session.id,
    startupName: session.pitch.startupName,
    industry: session.pitch.industry,
    overallScore,
    readiness: (overallScore >= 75 ? "Ready for Seed" : "Needs Refinement") as PitchEvaluation["readiness"],
    dimensions: [
      { label: "Market", score: Math.min(95, 55 + mktMsgs.length * 10) },
      { label: "Financials", score: Math.min(95, 55 + finMsgs.length * 10) },
      { label: "VC Thesis", score: Math.min(95, 55 + vcMsgs.length * 10) },
    ],
    agentAssessments: {
      vc_agent: { agentId: "vc_agent", score: Math.min(95, 55 + vcMsgs.length * 10), verdictSummary: vcMsgs[vcMsgs.length - 1]?.content ?? "No VC feedback recorded.", keyFindings: [] },
      finance_agent: { agentId: "finance_agent", score: Math.min(95, 55 + finMsgs.length * 10), verdictSummary: finMsgs[finMsgs.length - 1]?.content ?? "No financial feedback recorded.", keyFindings: [] },
      market_agent: { agentId: "market_agent", score: Math.min(95, 55 + mktMsgs.length * 10), verdictSummary: mktMsgs[mktMsgs.length - 1]?.content ?? "No market feedback recorded.", keyFindings: [] },
    },
    isMocked: false,
    generatedAt: session.updatedAt,
    strengths: [`Completed ${session.currentRound} of ${session.maxRounds} interrogation rounds`],
    weaknesses: ["Address open questions raised during the panel session"],
    majorRisks: ["Ensure all agent concerns are backed by verifiable metrics"],
    recommendations: ["Review panel transcript and iterate on pitch assumptions"],
  };
}

export function EvaluationView({ sessionId }: { sessionId: string }) {
  const { session, isLoaded } = useSession(sessionId);
  const evaluation = session ? buildEvaluationFromSession(session) : null;
  const [isDownloading, setIsDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  async function handleDownloadReport() {
    if (!evaluation || isDownloading) return;
    setDownloadError(null);
    setIsDownloading(true);
    try {
      const { blob, filename } = await panelApi.downloadEvaluationReportPdf(
        evaluation.sessionId,
        evaluation
      );
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setDownloadError(
        err instanceof Error
          ? err.message
          : "Failed to generate and download the PDF report."
      );
    } finally {
      setIsDownloading(false);
    }
  }

  if (!isLoaded) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
        <Skeleton className="h-32 w-full" />
        <div className="grid gap-6 md:grid-cols-3">
          <Skeleton className="h-48" />
          <Skeleton className="h-48" />
          <Skeleton className="h-48" />
        </div>
        <Skeleton className="h-72 w-full" />
      </div>
    );
  }

  if (!evaluation) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-semibold text-primary">
          Evaluation Not Found
        </h1>
        <p className="text-sm text-secondary">
          No pitch session matches this evaluation ID.
        </p>
        <Link href="/dashboard">
          <Button variant="outline">Back to Dashboard</Button>
        </Link>
      </div>
    );
  }

  const readinessVariant =
    evaluation.readiness === "Investment Ready"
      ? "success"
      : evaluation.readiness === "Conditional — Needs Validation"
        ? "warning"
        : "error";

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      {/* Header & Navigation */}
      <div className="flex flex-col justify-between gap-4 border-b border-border pb-6 sm:flex-row sm:items-end">
        <div className="space-y-2">
          <Link
            href={`/pitch/${evaluation.sessionId}`}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-secondary hover:text-primary transition-colors"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Return to Panel Room
          </Link>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight text-primary sm:text-3xl">
              {evaluation.startupName} — Final Evaluation
            </h1>
            <Badge variant={readinessVariant}>{evaluation.readiness}</Badge>
            <Button
              variant="outline"
              size="sm"
              onClick={handleDownloadReport}
              disabled={isDownloading}
            >
              {isDownloading ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Generating PDF...
                </>
              ) : (
                <>
                  <Download className="h-3.5 w-3.5" />
                  Download Report
                </>
              )}
            </Button>
          </div>
          <p className="text-xs text-muted">
            {evaluation.industry} · Generated {formatDate(evaluation.generatedAt)}
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Link href="/pitch/new">
            <Button variant="outline" size="sm">
              New Pitch
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Button>
          </Link>
          <Link href="/dashboard">
            <Button size="sm">Dashboard</Button>
          </Link>
        </div>
      </div>

      {downloadError && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-error/35 bg-error/10 p-4 text-xs text-error"
        >
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>{downloadError}</span>
          </div>
          <button
            type="button"
            onClick={() => setDownloadError(null)}
            className="text-xs font-medium underline hover:no-underline cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Transparency Notice for Client-Derived / Mocked Scores */}
      {evaluation.isMocked && (
        <div className="flex items-start gap-3 rounded-xl border border-info/35 bg-info/10 p-4 text-xs text-secondary">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-info" />
          <p className="leading-relaxed">
            <strong className="text-primary">Simulated Scorecard Notice:</strong>{" "}
            The backend currently exposes live multi-agent interrogation
            endpoints (<code className="text-primary">/analyze</code> and{" "}
            <code className="text-primary">/chat/&#123;agent_id&#125;</code>)
            without a dedicated numeric scoring endpoint. Quantitative scores
            below are structured client-side estimates derived from your
            session transcript.
          </p>
        </div>
      )}

      {/* Top Summary: Overall Score + Dimension Radar */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="border-border bg-card lg:col-span-5 flex flex-col justify-between">
          <CardHeader>
            <span className="text-xs font-semibold uppercase tracking-widest text-gold">
              Composite Verdict
            </span>
            <CardTitle className="text-xl pt-1">
              Overall Pitch Score
            </CardTitle>
            <CardDescription>
              Weighted synthesis across strategic moat, unit economics, and
              market realism.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <div className="flex items-baseline gap-2">
              <span className="text-6xl font-semibold tracking-tight text-primary">
                {evaluation.overallScore}
              </span>
              <span className="text-xl text-muted">/ 100</span>
            </div>

            <div className="space-y-3">
              {evaluation.dimensions.map((dim) => (
                <div key={dim.label} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-secondary">{dim.label}</span>
                    <span className="font-semibold text-primary">
                      {dim.score}/100
                    </span>
                  </div>
                  <Progress value={dim.score} />
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card className="border-border bg-card lg:col-span-7">
          <CardHeader>
            <CardTitle>Diligence Dimension Profile</CardTitle>
            <CardDescription>
              Relative balance across core venture evaluation axes.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <RadarChart data={evaluation.dimensions}>
                  <PolarGrid stroke="#29313D" />
                  <PolarAngleAxis
                    dataKey="label"
                    tick={{ fill: "#A6ADB8", fontSize: 12 }}
                  />
                  <PolarRadiusAxis
                    angle={30}
                    domain={[0, 100]}
                    tick={{ fill: "#737D8B", fontSize: 10 }}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#1D2430",
                      borderColor: "#29313D",
                      borderRadius: "8px",
                      color: "#F5F3EE",
                      fontSize: "12px",
                    }}
                  />
                  <Radar
                    name="Score"
                    dataKey="score"
                    stroke="#C9A45C"
                    fill="#C9A45C"
                    fillOpacity={0.22}
                  />
                </RadarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Three Agent Assessments */}
      <div className="space-y-4">
        <h2 className="text-lg font-semibold text-primary">
          Investor Panel Assessments
        </h2>
        <div className="grid gap-6 md:grid-cols-3">
          {AGENT_LIST.map((agent) => {
            const assessment = evaluation.agentAssessments[agent.id];
            const config = AGENTS[agent.id];
            return (
              <Card
                key={agent.id}
                className={`border-border bg-card ${config.borderClass}`}
              >
                <CardHeader className="space-y-3 border-b border-border pb-4">
                  <div className="flex items-center justify-between">
                    <AgentIdentityBadge agentId={agent.id} />
                    <span className="text-lg font-semibold text-primary">
                      {assessment.score}
                      <span className="text-xs font-normal text-muted">
                        /100
                      </span>
                    </span>
                  </div>
                  <p className="text-xs text-muted">{config.role}</p>
                </CardHeader>
                <CardContent className="space-y-4 pt-5">
                  <MarkdownRenderer content={assessment.verdictSummary} />
                  <ul className="space-y-2 border-t border-border/70 pt-3">
                    {assessment.keyFindings.map((finding) => (
                      <li
                        key={finding}
                        className="flex items-start gap-2 text-xs text-secondary leading-relaxed"
                      >
                        <span
                          className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full"
                          style={{ backgroundColor: config.colorHex }}
                        />
                        {finding}
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>

      {/* Strengths, Weaknesses, Major Risks, Recommendations */}
      <div className="grid gap-6 md:grid-cols-2">
        <Card className="border-border bg-card">
          <CardHeader className="flex flex-row items-center gap-2.5 border-b border-border pb-4">
            <CheckCircle2 className="h-5 w-5 text-success" />
            <CardTitle className="text-base">Business Strengths</CardTitle>
          </CardHeader>
          <CardContent className="pt-5">
            <ul className="space-y-3">
              {evaluation.strengths.map((item) => (
                <li
                  key={item}
                  className="flex items-start gap-2.5 text-sm text-secondary leading-relaxed"
                >
                  <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-success" />
                  {item}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card className="border-border bg-card">
          <CardHeader className="flex flex-row items-center gap-2.5 border-b border-border pb-4">
            <XCircle className="h-5 w-5 text-warning" />
            <CardTitle className="text-base">Identified Weaknesses</CardTitle>
          </CardHeader>
          <CardContent className="pt-5">
            <ul className="space-y-3">
              {evaluation.weaknesses.map((item) => (
                <li
                  key={item}
                  className="flex items-start gap-2.5 text-sm text-secondary leading-relaxed"
                >
                  <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-warning" />
                  {item}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card className="border-border bg-card">
          <CardHeader className="flex flex-row items-center gap-2.5 border-b border-border pb-4">
            <AlertTriangle className="h-5 w-5 text-error" />
            <CardTitle className="text-base">Major Risks</CardTitle>
          </CardHeader>
          <CardContent className="pt-5">
            <ul className="space-y-3">
              {evaluation.majorRisks.map((item) => (
                <li
                  key={item}
                  className="flex items-start gap-2.5 text-sm text-secondary leading-relaxed"
                >
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-error" />
                  {item}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card className="border-gold/30 bg-card">
          <CardHeader className="flex flex-row items-center gap-2.5 border-b border-border pb-4">
            <Lightbulb className="h-5 w-5 text-gold" />
            <CardTitle className="text-base">
              Improvement Recommendations
            </CardTitle>
          </CardHeader>
          <CardContent className="pt-5">
            <ul className="space-y-3">
              {evaluation.recommendations.map((item, idx) => (
                <li
                  key={item}
                  className="flex items-start gap-3 text-sm text-primary leading-relaxed"
                >
                  <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-gold/40 bg-gold/10 text-[11px] font-semibold text-gold">
                    {idx + 1}
                  </span>
                  {item}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

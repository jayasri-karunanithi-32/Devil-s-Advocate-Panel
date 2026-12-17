"use client";

import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Clock,
  FileText,
  Layers,
  Plus,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useSessions } from "@/hooks/use-sessions";
import { formatDate } from "@/lib/utils";

function computeSessionReadiness(session: {
  currentRound: number;
  maxRounds: number;
  status: string;
  messages: { authorType: string }[];
}): number {
  const agentReplies = session.messages.filter(
    (m) => m.authorType === "agent"
  ).length;
  const roundRatio = Math.min(session.currentRound / Math.max(session.maxRounds, 1), 1);
  const base = Math.round(roundRatio * 60 + Math.min(agentReplies * 3, 30));
  return session.status === "completed" ? Math.max(base, 70) : Math.max(base, 20);
}

export function DashboardView() {
  const { sessions, isLoaded, error, refetch } = useSessions();

  const totalSessions = sessions.length;
  const activeSessions = sessions.filter((s) => s.status === "active").length;
  const completedSessions = sessions.filter(
    (s) => s.status === "completed"
  ).length;

  const scores = sessions.map((s) => computeSessionReadiness(s));
  const avgScore =
    scores.length > 0
      ? Math.round(scores.reduce((acc, val) => acc + val, 0) / scores.length)
      : 0;

  const chartData = sessions.slice(0, 6).map((session) => ({
    name:
      session.pitch.startupName.length > 14
        ? `${session.pitch.startupName.slice(0, 14)}…`
        : session.pitch.startupName,
    score: computeSessionReadiness(session),
    rounds: session.currentRound,
  }));

  if (!isLoaded) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
        <Skeleton className="h-24 w-full" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
          <Skeleton className="h-28" />
        </div>
        <Skeleton className="h-80 w-full" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <Card className="border-destructive/40 bg-destructive/5">
          <CardHeader>
            <CardTitle className="text-lg text-primary">
              Unable to load pitch sessions
            </CardTitle>
            <CardDescription className="text-secondary">
              {error}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button variant="outline" onClick={() => void refetch()}>
              Retry
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-8">
      {/* Welcome Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-border pb-6 sm:flex-row sm:items-center">
        <div className="space-y-1">
          <span className="text-xs font-semibold uppercase tracking-widest text-gold">
            Founder Command Center
          </span>
          <h1 className="text-2xl font-semibold tracking-tight text-primary sm:text-3xl">
            Pitch Intelligence Dashboard
          </h1>
          <p className="text-sm text-secondary">
            Manage active panel interrogations, review readiness scores, and
            launch new evaluations.
          </p>
        </div>

        <Link href="/pitch/new">
          <Button size="lg">
            <Plus className="h-4 w-4" />
            Start New Pitch
          </Button>
        </Link>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="border-border bg-card">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase tracking-wider text-muted">
              Total Pitch Sessions
            </CardDescription>
            <Layers className="h-4 w-4 text-gold" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-semibold text-primary">
              {totalSessions}
            </div>
            <p className="mt-1 text-xs text-secondary">
              Across active and archived pitches
            </p>
          </CardContent>
        </Card>

        <Card className="border-border bg-card">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase tracking-wider text-muted">
              Active Interrogations
            </CardDescription>
            <Clock className="h-4 w-4 text-info" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-semibold text-primary">
              {activeSessions}
            </div>
            <p className="mt-1 text-xs text-secondary">
              In progress with panel agents
            </p>
          </CardContent>
        </Card>

        <Card className="border-border bg-card">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase tracking-wider text-muted">
              Completed Reviews
            </CardDescription>
            <CheckCircle2 className="h-4 w-4 text-success" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-semibold text-primary">
              {completedSessions}
            </div>
            <p className="mt-1 text-xs text-secondary">
              Full diligence scorecards ready
            </p>
          </CardContent>
        </Card>

        <Card className="border-border bg-card">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="text-xs font-medium uppercase tracking-wider text-muted">
              Avg. Readiness Score
            </CardDescription>
            <BarChart3 className="h-4 w-4 text-gold" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-semibold text-primary">
              {avgScore}
              <span className="text-base font-normal text-muted">/100</span>
            </div>
            <p className="mt-1 text-xs text-secondary">
              Based on session evaluations
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Main Content Grid */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Recent Pitch Sessions */}
        <Card className="border-border bg-card lg:col-span-7">
          <CardHeader className="flex flex-row items-center justify-between border-b border-border pb-4">
            <div>
              <CardTitle>Recent Pitch Sessions</CardTitle>
              <CardDescription>
                Resume interrogation rounds or inspect final evaluations.
              </CardDescription>
            </div>
            <Link href="/pitch/new">
              <Button variant="outline" size="sm">
                New Pitch
              </Button>
            </Link>
          </CardHeader>
          <CardContent className="divide-y divide-border p-0">
            {sessions.length === 0 ? (
              <div className="p-8 text-center space-y-3">
                <p className="text-sm text-secondary">
                  No pitch sessions recorded yet.
                </p>
                <Link href="/pitch/new">
                  <Button size="sm">Submit Your First Pitch</Button>
                </Link>
              </div>
            ) : (
              sessions.map((session) => (
                <div
                  key={session.id}
                  className="flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-center hover:bg-surface/60 transition-colors"
                >
                  <div className="space-y-1.5 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-semibold text-primary truncate">
                        {session.pitch.startupName}
                      </h3>
                      <Badge
                        variant={
                          session.status === "completed" ? "success" : "gold"
                        }
                      >
                        {session.status === "completed"
                          ? "Completed"
                          : `Round ${session.currentRound}/${session.maxRounds}`}
                      </Badge>
                      {session.isDemo && (
                        <Badge variant="default">Sample</Badge>
                      )}
                    </div>
                    <p className="text-xs text-secondary truncate">
                      {session.pitch.industry} ·{" "}
                      {session.pitch.fundingRequirement}
                    </p>
                    <p className="text-[11px] text-muted">
                      Updated {formatDate(session.updatedAt)} ·{" "}
                      {session.messages.length} panel messages
                    </p>
                  </div>

                  <div className="flex shrink-0 items-center gap-2">
                    <Link href={`/pitch/${session.id}`}>
                      <Button variant="secondary" size="sm">
                        Panel Room
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Button>
                    </Link>
                    <Link href={`/evaluation/${session.id}`}>
                      <Button variant="outline" size="sm">
                        <FileText className="h-3.5 w-3.5" />
                        Report
                      </Button>
                    </Link>
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        {/* Readiness Visualization & Summaries */}
        <div className="space-y-6 lg:col-span-5">
          <Card className="border-border bg-card">
            <CardHeader className="border-b border-border pb-4">
              <CardTitle>Readiness Benchmark</CardTitle>
              <CardDescription>
                Overall readiness score across recent pitch sessions.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-6">
              {chartData.length > 0 ? (
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={chartData}
                      margin={{ top: 4, right: 8, left: -18, bottom: 0 }}
                    >
                      <CartesianGrid
                        strokeDasharray="3 3"
                        stroke="#29313D"
                        vertical={false}
                      />
                      <XAxis
                        dataKey="name"
                        tick={{ fill: "#A6ADB8", fontSize: 11 }}
                        axisLine={{ stroke: "#29313D" }}
                        tickLine={false}
                      />
                      <YAxis
                        domain={[0, 100]}
                        tick={{ fill: "#737D8B", fontSize: 11 }}
                        axisLine={false}
                        tickLine={false}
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
                      <Bar
                        dataKey="score"
                        name="Readiness Score"
                        fill="#C9A45C"
                        radius={[4, 4, 0, 0]}
                        maxBarSize={42}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-sm text-secondary py-10 text-center">
                  Submit a pitch to generate benchmark metrics.
                </p>
              )}
            </CardContent>
          </Card>

          <Card className="border-border bg-card">
            <CardHeader className="border-b border-border pb-4">
              <CardTitle>Previous Evaluation Summaries</CardTitle>
            </CardHeader>
            <CardContent className="divide-y divide-border p-0">
              {sessions.slice(0, 3).map((session) => {
                const score = computeSessionReadiness(session);
                return (
                  <Link
                    key={session.id}
                    href={`/evaluation/${session.id}`}
                    className="flex items-center justify-between p-4 hover:bg-surface/60 transition-colors"
                  >
                    <div className="space-y-0.5 min-w-0 pr-3">
                      <p className="text-sm font-medium text-primary truncate">
                        {session.pitch.startupName}
                      </p>
                      <p className="text-xs text-secondary truncate">
                        {session.pitch.industry}
                      </p>
                    </div>
                    <Badge variant={score >= 75 ? "success" : "gold"}>
                      {score}/100
                    </Badge>
                  </Link>
                );
              })}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

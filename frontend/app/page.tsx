import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  FileSpreadsheet,
  Layers,
  MessageSquareWarning,
  ShieldCheck,
  Target,
} from "lucide-react";
import { Navbar } from "@/components/layout/navbar";
import { Footer } from "@/components/layout/footer";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { AgentIcon } from "@/components/agents/agent-badge";
import { AGENT_LIST } from "@/config/agents";
import { SITE_CONFIG } from "@/config/site";

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Structure Your Thesis",
    description:
      "Submit your problem, solution, unit economics, GTM strategy, and funding ask in an institutional briefing format.",
  },
  {
    step: "02",
    title: "Face the Three-Agent Panel",
    description:
      "VERDICT, QUANT, and INSIGHT interrogate your pitch simultaneously, exposing weak assumptions from distinct angles.",
  },
  {
    step: "03",
    title: "Defend Across Rounds",
    description:
      "Respond to sharp follow-up questions in the Panel Room. Every round tests clarity, data rigor, and founder conviction.",
  },
  {
    step: "04",
    title: "Receive Readiness Scorecard",
    description:
      "Review an investment-readiness breakdown with strengths, blind spots, major risks, and concrete next steps.",
  },
];

const PLATFORM_FEATURES = [
  {
    icon: MessageSquareWarning,
    title: "Adversarial Multi-Agent Interrogation",
    description:
      "No sycophantic praise. Each AI investor challenges your thesis with domain-specific scrutiny modeled on real IC meetings.",
  },
  {
    icon: FileSpreadsheet,
    title: "Unit Economics Stress-Testing",
    description:
      "QUANT dissects CAC payback, gross margins, revenue attribution, and capital efficiency before a partner ever sees your deck.",
  },
  {
    icon: Target,
    title: "Market & Distribution Reality Checks",
    description:
      "INSIGHT tests buyer urgency, procurement friction, and incumbent retaliation so your GTM plan holds up under scrutiny.",
  },
  {
    icon: ShieldCheck,
    title: "Structured Investment Readiness",
    description:
      "Convert unstructured feedback into prioritized risks, defensibility gaps, and actionable milestones for your next raise.",
  },
];

export default function LandingPage() {
  return (
    <div className="flex min-h-screen flex-col bg-background text-primary">
      <Navbar />

      <main className="flex-1">
        {/* Hero Section */}
        <section className="relative border-b border-border bg-background">
          <div className="mx-auto max-w-7xl px-4 py-20 sm:px-6 sm:py-28 lg:px-8">
            <div className="grid items-center gap-12 lg:grid-cols-12">
              <div className="space-y-7 lg:col-span-7">
                <Badge variant="gold" className="px-3 py-1">
                  AI Venture Capital Intelligence
                </Badge>

                <div className="space-y-4">
                  <h1 className="text-4xl font-semibold tracking-tight text-primary sm:text-5xl lg:text-6xl leading-[1.1]">
                    {SITE_CONFIG.tagline}
                  </h1>
                  <p className="max-w-2xl text-base text-secondary sm:text-lg leading-relaxed">
                    DEVIL puts your startup pitch through an institutional
                    investment committee before you step into the room. Defend
                    your thesis against three specialized AI investors—VERDICT,
                    QUANT, and INSIGHT.
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-4">
                  <Link href="/pitch/new">
                    <Button size="lg">
                      Enter the Panel Room
                      <ArrowRight className="h-4 w-4" />
                    </Button>
                  </Link>
                  <Link href="/pitch/demo_aether_grid">
                    <Button variant="outline" size="lg">
                      Inspect Sample Session
                    </Button>
                  </Link>
                </div>

                <div className="flex flex-wrap items-center gap-6 pt-2 text-xs text-muted">
                  <span className="inline-flex items-center gap-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5 text-success" />
                    3 Specialized Investor Agents
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5 text-success" />
                    Multi-Round Interrogation
                  </span>
                  <span className="inline-flex items-center gap-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5 text-success" />
                    Structured Readiness Report
                  </span>
                </div>
              </div>

              {/* Executive Panel Preview Card */}
              <div className="lg:col-span-5">
                <Card className="border-border bg-card">
                  <CardHeader className="border-b border-border pb-4">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold uppercase tracking-widest text-gold">
                        Live IC Simulation
                      </span>
                      <Badge variant="default">Round 1 · Active</Badge>
                    </div>
                    <CardTitle className="text-base pt-1">
                      Sample Interrogation Excerpt
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-4 pt-5">
                    <div className="rounded-lg border border-agent-verdict/30 bg-surface p-3.5">
                      <div className="flex items-center gap-2 text-xs font-semibold text-agent-verdict">
                        <AgentIcon agentId="vc_agent" />
                        VERDICT · Skeptical VC
                      </div>
                      <p className="mt-1.5 text-xs text-secondary leading-relaxed">
                        &ldquo;Channel partners prioritize hardware margin over
                        third-party software. What stops incumbents from bundling
                        this away within 12 months?&rdquo;
                      </p>
                    </div>

                    <div className="rounded-lg border border-agent-quant/30 bg-surface p-3.5">
                      <div className="flex items-center gap-2 text-xs font-semibold text-agent-quant">
                        <AgentIcon agentId="finance_agent" />
                        QUANT · Financial Analyst
                      </div>
                      <p className="mt-1.5 text-xs text-secondary leading-relaxed">
                        &ldquo;Your savings-share pricing creates revenue
                        attribution friction. Show your fully loaded CAC and
                        gross margin after onboarding support.&rdquo;
                      </p>
                    </div>

                    <div className="rounded-lg border border-agent-insight/30 bg-surface p-3.5">
                      <div className="flex items-center gap-2 text-xs font-semibold text-agent-insight">
                        <AgentIcon agentId="market_agent" />
                        INSIGHT · Market Realist
                      </div>
                      <p className="mt-1.5 text-xs text-secondary leading-relaxed">
                        &ldquo;Mid-market procurement cycles average 9–14
                        months. Who signs the check, and why now?&rdquo;
                      </p>
                    </div>
                  </CardContent>
                </Card>
              </div>
            </div>
          </div>
        </section>

        {/* Three AI Investor Persona Cards */}
        <section id="panel" className="border-b border-border bg-surface py-20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="max-w-2xl space-y-3">
              <span className="text-xs font-semibold uppercase tracking-widest text-gold">
                The Investment Committee
              </span>
              <h2 className="text-3xl font-semibold tracking-tight text-primary">
                Three lenses. Zero blind spots.
              </h2>
              <p className="text-sm text-secondary sm:text-base leading-relaxed">
                Every pitch is evaluated simultaneously by three distinct AI
                investor personas—each calibrated to probe a critical dimension
                of venture viability.
              </p>
            </div>

            <div className="mt-12 grid gap-6 md:grid-cols-3">
              {AGENT_LIST.map((agent) => (
                <Card
                  key={agent.id}
                  className="flex flex-col justify-between border-border bg-card transition-colors hover:border-muted/60"
                >
                  <CardHeader className="space-y-4">
                    <div className="flex items-center justify-between">
                      <span
                        className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold ${agent.badgeClass}`}
                      >
                        <AgentIcon agentId={agent.id} />
                        {agent.code}
                      </span>
                      <span className="text-xs text-muted">{agent.role}</span>
                    </div>
                    <div className="space-y-2">
                      <CardTitle className="text-lg">{agent.tagline}</CardTitle>
                      <p className="text-sm text-secondary leading-relaxed">
                        {agent.description}
                      </p>
                    </div>
                  </CardHeader>
                  <CardContent className="border-t border-border/70 pt-4">
                    <p className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-muted">
                      Focus Areas
                    </p>
                    <ul className="grid grid-cols-2 gap-2">
                      {agent.focusAreas.map((area) => (
                        <li
                          key={area}
                          className="flex items-center gap-1.5 text-xs text-secondary"
                        >
                          <span
                            className="h-1.5 w-1.5 rounded-full"
                            style={{ backgroundColor: agent.colorHex }}
                          />
                          {area}
                        </li>
                      ))}
                    </ul>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        </section>

        {/* How DEVIL Works */}
        <section
          id="how-it-works"
          className="border-b border-border bg-background py-20"
        >
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="max-w-2xl space-y-3">
              <span className="text-xs font-semibold uppercase tracking-widest text-gold">
                Methodology
              </span>
              <h2 className="text-3xl font-semibold tracking-tight text-primary">
                How DEVIL stress-tests your pitch
              </h2>
              <p className="text-sm text-secondary sm:text-base leading-relaxed">
                A structured four-stage diligence workflow designed to surface
                objections early and sharpen your narrative.
              </p>
            </div>

            <div className="mt-12 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {WORKFLOW_STEPS.map((item) => (
                <Card key={item.step} className="border-border bg-card">
                  <CardHeader className="space-y-3">
                    <span className="text-xs font-semibold tracking-widest text-gold">
                      STEP {item.step}
                    </span>
                    <CardTitle className="text-base">{item.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm text-secondary leading-relaxed">
                      {item.description}
                    </p>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        </section>

        {/* Key Platform Features */}
        <section id="features" className="border-b border-border bg-surface py-20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="max-w-2xl space-y-3">
              <span className="text-xs font-semibold uppercase tracking-widest text-gold">
                Capabilities
              </span>
              <h2 className="text-3xl font-semibold tracking-tight text-primary">
                Built for serious founders
              </h2>
            </div>

            <div className="mt-12 grid gap-6 md:grid-cols-2">
              {PLATFORM_FEATURES.map((feature) => {
                const Icon = feature.icon;
                return (
                  <Card key={feature.title} className="border-border bg-card">
                    <CardHeader className="flex flex-row items-start gap-4 space-y-0">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-gold/25 bg-elevated text-gold">
                        <Icon className="h-5 w-5" />
                      </div>
                      <div className="space-y-1.5">
                        <CardTitle className="text-base">
                          {feature.title}
                        </CardTitle>
                        <p className="text-sm text-secondary leading-relaxed">
                          {feature.description}
                        </p>
                      </div>
                    </CardHeader>
                  </Card>
                );
              })}
            </div>
          </div>
        </section>

        {/* Call to Action */}
        <section className="bg-background py-20">
          <div className="mx-auto max-w-4xl px-4 text-center sm:px-6 lg:px-8">
            <Card className="border-gold/30 bg-card p-8 sm:p-12">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl border border-gold/30 bg-elevated text-gold">
                <Layers className="h-6 w-6" />
              </div>
              <h2 className="mt-6 text-2xl font-semibold tracking-tight text-primary sm:text-3xl">
                Test your thesis before investors do.
              </h2>
              <p className="mx-auto mt-3 max-w-xl text-sm text-secondary sm:text-base leading-relaxed">
                Submit your startup briefing, face the three-agent Devil&apos;s
                Advocate panel, and walk into your next partner meeting
                prepared.
              </p>
              <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
                <Link href="/pitch/new">
                  <Button size="lg">
                    Start Pitch Interrogation
                    <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
                <Link href="/signup">
                  <Button variant="outline" size="lg">
                    Create Founder Account
                  </Button>
                </Link>
              </div>
            </Card>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}

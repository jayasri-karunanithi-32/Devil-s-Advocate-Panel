"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  ShieldAlert,
} from "lucide-react";
import {
  pitchSubmissionSchema,
  type PitchSubmissionFormValues,
} from "@/lib/validation/pitch";
import { formatPitchPrompt, panelApi } from "@/services/api/panel";
import { ApiError } from "@/services/api/client";
import { generateId } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { PanelMessage } from "@/types";

export function PitchSubmissionForm() {
  const router = useRouter();
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [createdSessionId, setCreatedSessionId] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<PitchSubmissionFormValues>({
    resolver: zodResolver(pitchSubmissionSchema),
    defaultValues: {
      startupName: "",
      industry: "",
      problemStatement: "",
      proposedSolution: "",
      targetAudience: "",
      businessModel: "",
      revenueModel: "",
      fundingRequirement: "",
      additionalDescription: "",
    },
  });

  async function onSubmit(values: PitchSubmissionFormValues) {
    setSubmitError(null);

    try {
      const normalizedValues = {
        ...values,
        businessModel: values.businessModel?.trim() || values.revenueModel,
        additionalDescription: values.additionalDescription?.trim() || "",
      };
      const prompt = formatPitchPrompt(normalizedValues);
      const analysis = await panelApi.analyzePitch(prompt);

      const now = new Date().toISOString();
      const roundOneMessages: PanelMessage[] = analysis.responses.map(
        (res) => ({
          id: generateId("msg"),
          round: 1,
          authorType: "agent",
          agentId: res.agent_id,
          agentName: res.agent_name,
          content: res.answer,
          createdAt: now,
          channel: "panel",
        })
      );

      const session = await panelApi.createSession(
        normalizedValues,
        roundOneMessages
      );
      setCreatedSessionId(session.id);

      setTimeout(() => {
        router.push(`/pitch/${session.id}`);
      }, 650);
    } catch (error) {
      if (error instanceof ApiError) {
        setSubmitError(error.detail);
      } else {
        setSubmitError(
          "An unexpected error occurred while contacting the panel. Your form inputs have been preserved."
        );
      }
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-6" noValidate>
      {submitError && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-xl border border-error/40 bg-error/10 p-4 text-sm text-error"
        >
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
          <div className="space-y-1">
            <p className="font-semibold">Unable to launch panel session</p>
            <p className="text-xs text-secondary leading-relaxed">
              {submitError}
            </p>
          </div>
        </div>
      )}

      {createdSessionId && (
        <div
          role="status"
          className="flex items-center gap-3 rounded-xl border border-success/40 bg-success/10 p-4 text-sm text-success"
        >
          <CheckCircle2 className="h-5 w-5 shrink-0" />
          <span>
            Panel briefing accepted. Entering the Investor Panel Room…
          </span>
        </div>
      )}

      {/* Section 1: Core Identity */}
      <Card className="border-border bg-card">
        <CardHeader className="border-b border-border pb-4">
          <CardTitle className="text-base">1. Venture Overview</CardTitle>
          <CardDescription>
            Identify your company and primary market vertical.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-5 pt-6 sm:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor="startupName">Startup Name *</Label>
            <Input
              id="startupName"
              placeholder="e.g., AetherGrid AI"
              {...register("startupName")}
            />
            {errors.startupName && (
              <p className="text-xs text-error">{errors.startupName.message}</p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="industry">Industry / Vertical *</Label>
            <Input
              id="industry"
              placeholder="e.g., B2B FinTech, Climate Infrastructure"
              {...register("industry")}
            />
            {errors.industry && (
              <p className="text-xs text-error">{errors.industry.message}</p>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Section 2: Problem & Solution */}
      <Card className="border-border bg-card">
        <CardHeader className="border-b border-border pb-4">
          <CardTitle className="text-base">2. Thesis & Solution</CardTitle>
          <CardDescription>
            Articulate the market pain and why your product solves it
            differently.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5 pt-6">
          <div className="space-y-2">
            <Label htmlFor="problemStatement">Problem Statement *</Label>
            <Textarea
              id="problemStatement"
              rows={3}
              placeholder="Quantify the inefficiency, cost, or failure mode your target customers face today..."
              {...register("problemStatement")}
            />
            {errors.problemStatement && (
              <p className="text-xs text-error">
                {errors.problemStatement.message}
              </p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="proposedSolution">Proposed Solution *</Label>
            <Textarea
              id="proposedSolution"
              rows={3}
              placeholder="Explain your technical architecture, workflow wedge, or defensible advantage..."
              {...register("proposedSolution")}
            />
            {errors.proposedSolution && (
              <p className="text-xs text-error">
                {errors.proposedSolution.message}
              </p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="targetAudience">Target Audience / ICP *</Label>
            <Input
              id="targetAudience"
              placeholder="e.g., Mid-market logistics CFOs with 50–500 fleet vehicles in India"
              {...register("targetAudience")}
            />
            {errors.targetAudience && (
              <p className="text-xs text-error">
                {errors.targetAudience.message}
              </p>
            )}
          </div>

          <div className="grid gap-5 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="revenueModel">Revenue &amp; Pricing Model *</Label>
              <Textarea
                id="revenueModel"
                rows={2}
                placeholder="e.g., ₹2,00,000/mo SaaS fee + 1.5% transaction take rate..."
                {...register("revenueModel")}
              />
              {errors.revenueModel && (
                <p className="text-xs text-error">
                  {errors.revenueModel.message}
                </p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="fundingRequirement">Funding Ask (INR ₹) *</Label>
              <Input
                id="fundingRequirement"
                placeholder="e.g., ₹1.5 Cr Seed for 18 months runway"
                {...register("fundingRequirement")}
              />
              {errors.fundingRequirement && (
                <p className="text-xs text-error">
                  {errors.fundingRequirement.message}
                </p>
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="flex flex-col-reverse items-stretch justify-between gap-4 sm:flex-row sm:items-center">
        <div className="flex items-center gap-2 text-xs text-muted">
          <ShieldAlert className="h-4 w-4 text-gold shrink-0" />
          <span>
            Your pitch will be evaluated simultaneously by VERDICT, QUANT, and
            INSIGHT.
          </span>
        </div>

        <Button type="submit" size="lg" disabled={isSubmitting}>
          {isSubmitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Convening Investor Panel…
            </>
          ) : (
            <>
              Submit to Panel
              <ArrowRight className="h-4 w-4" />
            </>
          )}
        </Button>
      </div>
    </form>
  );
}

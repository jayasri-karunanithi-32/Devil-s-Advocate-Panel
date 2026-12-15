import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { PitchSubmissionForm } from "@/components/pitch/pitch-form";

export const metadata: Metadata = {
  title: "Submit Pitch",
};

export default function NewPitchPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6 lg:px-8 space-y-6">
      <div className="space-y-2">
        <Link
          href="/dashboard"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-secondary hover:text-primary transition-colors"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Dashboard
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight text-primary sm:text-3xl">
          Submit Startup Briefing
        </h1>
        <p className="text-sm text-secondary">
          Complete the structured memorandum below to initiate Round 1 of your
          DEVIL panel interrogation.
        </p>
      </div>

      <PitchSubmissionForm />
    </div>
  );
}

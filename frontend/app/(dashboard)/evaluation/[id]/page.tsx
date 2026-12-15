import { Suspense } from "react";
import type { Metadata } from "next";
import { EvaluationView } from "@/components/evaluation/evaluation-view";

export const metadata: Metadata = {
  title: "Final Evaluation",
};

async function EvaluationContent({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <EvaluationView sessionId={id} />;
}

export default function EvaluationPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <Suspense fallback={<div className="min-h-screen bg-background" />}>
      <EvaluationContent params={params} />
    </Suspense>
  );
}

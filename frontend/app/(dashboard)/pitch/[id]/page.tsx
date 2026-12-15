import { Suspense } from "react";
import type { Metadata } from "next";
import { PanelRoom } from "@/components/pitch/panel-room";

export const metadata: Metadata = {
  title: "Investor Panel Room",
};

async function PitchPanelContent({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <PanelRoom sessionId={id} />;
}

export default function PitchPanelPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <Suspense fallback={<div className="min-h-screen bg-background" />}>
      <PitchPanelContent params={params} />
    </Suspense>
  );
}

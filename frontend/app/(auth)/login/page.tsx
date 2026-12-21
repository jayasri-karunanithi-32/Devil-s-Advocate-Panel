import { Suspense } from "react";
import type { Metadata } from "next";
import { AuthForm } from "@/components/auth/auth-form";
import { getSafeRedirectPath } from "@/lib/supabase/auth-helpers";

export const metadata: Metadata = {
  title: "Sign In",
};

async function LoginContent({
  searchParams,
}: {
  searchParams: Promise<{
    redirectTo?: string;
    error?: string;
    error_description?: string;
  }>;
}) {
  const params = await searchParams;
  const initialError = params.error_description
    ? params.error_description
    : params.error === "oauth_callback_failed"
      ? "Authentication callback failed. Please try signing in again."
      : params.error ?? null;

  return (
    <AuthForm
      mode="login"
      redirectTo={getSafeRedirectPath(params.redirectTo)}
      initialError={initialError}
    />
  );
}

export default function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{
    redirectTo?: string;
    error?: string;
    error_description?: string;
  }>;
}) {
  return (
    <Suspense fallback={<div className="min-h-screen bg-background" />}>
      <LoginContent searchParams={searchParams} />
    </Suspense>
  );
}

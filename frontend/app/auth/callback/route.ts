import { NextResponse } from "next/server";
import type { EmailOtpType } from "@supabase/supabase-js";
import { processAuthCallback } from "@/lib/supabase/auth-helpers";
import { createServerSupabaseClient } from "@/lib/supabase/server";

export async function GET(request: Request) {
  const { searchParams, origin } = new URL(request.url);
  const supabase = await createServerSupabaseClient();

  const outcome = await processAuthCallback(supabase, {
    code: searchParams.get("code"),
    tokenHash: searchParams.get("token_hash"),
    type: searchParams.get("type") as EmailOtpType | null,
    errorParam: searchParams.get("error"),
    errorDescription: searchParams.get("error_description"),
    nextParam: searchParams.get("next"),
  });

  if (outcome.ok) {
    return NextResponse.redirect(`${origin}${outcome.redirectPath}`);
  }

  const loginUrl = new URL("/login", origin);
  loginUrl.searchParams.set("error", outcome.errorCode);
  loginUrl.searchParams.set("error_description", outcome.errorDescription);
  if (outcome.nextPath && outcome.nextPath !== "/dashboard") {
    loginUrl.searchParams.set("redirectTo", outcome.nextPath);
  }
  return NextResponse.redirect(loginUrl);
}

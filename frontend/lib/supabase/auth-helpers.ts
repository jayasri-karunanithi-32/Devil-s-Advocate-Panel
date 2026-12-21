import type { EmailOtpType, Session, SupabaseClient } from "@supabase/supabase-js";

const AUTH_ROUTES = new Set(["/login", "/signup", "/auth/callback"]);

/**
 * Validate that a post-auth redirect target is a safe relative application path
 * and does not loop back into auth routes.
 */
export function getSafeRedirectPath(
  nextParam: string | null | undefined,
  fallback = "/dashboard"
): string {
  if (!nextParam || !nextParam.startsWith("/") || nextParam.startsWith("//")) {
    return fallback;
  }
  const pathname = nextParam.split("?")[0];
  if (AUTH_ROUTES.has(pathname)) {
    return fallback;
  }
  return nextParam;
}

/**
 * Confirm the Supabase client has an active session persisted before navigating
 * to a middleware-protected route.
 */
export async function ensureSessionEstablished(
  supabase: Pick<SupabaseClient, "auth">,
  initialSession: Session | null | undefined,
  maxAttempts = 5,
  delayMs = 50
): Promise<Session | null> {
  if (initialSession?.access_token) {
    const { data } = await supabase.auth.getSession();
    if (data.session?.access_token) {
      return data.session;
    }
  }

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    const { data, error } = await supabase.auth.getSession();
    if (!error && data.session?.access_token) {
      return data.session;
    }
    if (attempt < maxAttempts - 1) {
      await new Promise((resolve) => setTimeout(resolve, delayMs));
    }
  }

  return initialSession?.access_token ? initialSession : null;
}

export interface PasswordLoginResult {
  ok: boolean;
  error?: string;
  session?: Session;
}

/**
 * Execute email/password sign-in and verify session establishment before
 * allowing navigation.
 */
export async function signInWithPasswordAndVerify(
  supabase: Pick<SupabaseClient, "auth">,
  credentials: { email: string; password: string }
): Promise<PasswordLoginResult> {
  const { data, error } = await supabase.auth.signInWithPassword(credentials);

  if (error) {
    return { ok: false, error: error.message };
  }

  const session = await ensureSessionEstablished(supabase, data.session);
  if (!session?.access_token) {
    return {
      ok: false,
      error:
        "Sign-in completed, but your session could not be established. Please try again.",
    };
  }

  return { ok: true, session };
}

export interface AuthCallbackInput {
  code: string | null;
  tokenHash: string | null;
  type: EmailOtpType | null;
  errorParam: string | null;
  errorDescription: string | null;
  nextParam: string | null;
}

export type AuthCallbackOutcome =
  | { ok: true; redirectPath: string }
  | {
      ok: false;
      errorCode: string;
      errorDescription: string;
      nextPath: string;
    };

/**
 * Process OAuth code exchange or email OTP verification and return a
 * structured redirect outcome.
 */
export async function processAuthCallback(
  supabase: Pick<SupabaseClient, "auth"> | null,
  input: AuthCallbackInput
): Promise<AuthCallbackOutcome> {
  const nextPath = getSafeRedirectPath(input.nextParam);

  if (input.errorParam) {
    return {
      ok: false,
      errorCode: input.errorParam,
      errorDescription:
        input.errorDescription ?? "Authentication provider returned an error.",
      nextPath,
    };
  }

  if (!supabase) {
    return {
      ok: false,
      errorCode: "oauth_callback_failed",
      errorDescription: "Authentication service is not configured.",
      nextPath,
    };
  }

  if (input.code) {
    const { data, error } = await supabase.auth.exchangeCodeForSession(
      input.code
    );
    if (!error && data.session) {
      return { ok: true, redirectPath: nextPath };
    }
    return {
      ok: false,
      errorCode: "oauth_callback_failed",
      errorDescription:
        error?.message ?? "Could not establish session from OAuth callback.",
      nextPath,
    };
  }

  if (input.tokenHash && input.type) {
    const { data, error } = await supabase.auth.verifyOtp({
      token_hash: input.tokenHash,
      type: input.type,
    });
    if (!error && data.session) {
      return { ok: true, redirectPath: nextPath };
    }
    return {
      ok: false,
      errorCode: "oauth_callback_failed",
      errorDescription:
        error?.message ?? "Email verification failed. Please try signing in again.",
      nextPath,
    };
  }

  return {
    ok: false,
    errorCode: "oauth_callback_failed",
    errorDescription:
      "Missing authorization code in callback. Please try signing in again.",
    nextPath,
  };
}

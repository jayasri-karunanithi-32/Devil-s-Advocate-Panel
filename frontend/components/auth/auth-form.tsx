"use client";

import { useState } from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, ArrowRight, Loader2, ShieldCheck } from "lucide-react";
import {
  ensureSessionEstablished,
  getSafeRedirectPath,
  signInWithPasswordAndVerify,
} from "@/lib/supabase/auth-helpers";
import { createClient } from "@/lib/supabase/client";
import { getSupabaseConfig } from "@/lib/supabase/config";
import {
  loginSchema,
  signupSchema,
  type LoginFormValues,
  type SignupFormValues,
} from "@/lib/validation/auth";
import { BrandLogo } from "@/components/layout/brand-logo";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface AuthFormProps {
  mode: "login" | "signup";
  redirectTo?: string;
  initialError?: string | null;
}

export function AuthForm({
  mode,
  redirectTo = "/dashboard",
  initialError = null,
}: AuthFormProps) {
  const { isConfigured } = getSupabaseConfig();
  const [authError, setAuthError] = useState<string | null>(initialError);
  const [authMessage, setAuthMessage] = useState<string | null>(null);
  const [isGoogleLoading, setIsGoogleLoading] = useState(false);
  const [isAuthPending, setIsAuthPending] = useState(false);
  const [isRedirecting, setIsRedirecting] = useState(false);

  const safeRedirectTo = getSafeRedirectPath(redirectTo);
  const isLogin = mode === "login";

  const loginForm = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  const signupForm = useForm<SignupFormValues>({
    resolver: zodResolver(signupSchema),
    defaultValues: {
      fullName: "",
      email: "",
      password: "",
      confirmPassword: "",
    },
  });

  const isSubmitting =
    isAuthPending ||
    isRedirecting ||
    (isLogin
      ? loginForm.formState.isSubmitting
      : signupForm.formState.isSubmitting);

  function navigateAfterAuth() {
    setIsRedirecting(true);
    // Full-document navigation ensures middleware and Server Components
    // read the newly persisted session cookies without Router Cache races.
    window.location.assign(safeRedirectTo);
  }

  async function handleLoginSubmit(values: LoginFormValues) {
    if (isAuthPending || isRedirecting) return;
    setIsAuthPending(true);
    setAuthError(null);
    setAuthMessage(null);

    try {
      const supabase = createClient();
      if (!supabase) {
        setAuthError(
          "Supabase authentication is not configured. Add NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY to .env.local."
        );
        return;
      }

      const result = await signInWithPasswordAndVerify(supabase, {
        email: values.email,
        password: values.password,
      });

      if (!result.ok) {
        setAuthError(result.error ?? "Unable to sign in. Please try again.");
        return;
      }

      navigateAfterAuth();
    } catch (err) {
      setAuthError(
        err instanceof Error
          ? err.message
          : "Unexpected error during sign-in. Please try again."
      );
    } finally {
      setIsAuthPending(false);
    }
  }

  async function handleSignupSubmit(values: SignupFormValues) {
    if (isAuthPending || isRedirecting) return;
    setIsAuthPending(true);
    setAuthError(null);
    setAuthMessage(null);

    try {
      const supabase = createClient();
      if (!supabase) {
        setAuthError(
          "Supabase authentication is not configured. Add NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY to .env.local."
        );
        return;
      }

      const { data, error } = await supabase.auth.signUp({
        email: values.email,
        password: values.password,
        options: {
          data: { full_name: values.fullName },
          emailRedirectTo: `${window.location.origin}/auth/callback?next=${encodeURIComponent(safeRedirectTo)}`,
        },
      });

      if (error) {
        setAuthError(error.message);
        return;
      }

      if (data.session) {
        const session = await ensureSessionEstablished(supabase, data.session);
        if (session?.access_token) {
          navigateAfterAuth();
          return;
        }
      }

      setAuthMessage(
        "Account created. Check your inbox to verify your email before signing in."
      );
    } catch (err) {
      setAuthError(
        err instanceof Error
          ? err.message
          : "Unexpected error during sign-up. Please try again."
      );
    } finally {
      setIsAuthPending(false);
    }
  }

  async function handleGoogleOAuth() {
    if (isAuthPending || isRedirecting || isGoogleLoading) return;
    setIsAuthPending(true);
    setAuthError(null);
    setAuthMessage(null);

    try {
      const supabase = createClient();
      if (!supabase) {
        setAuthError(
          "Supabase authentication is not configured. Configure environment variables to enable Google OAuth."
        );
        return;
      }

      setIsGoogleLoading(true);
      const { data, error } = await supabase.auth.signInWithOAuth({
        provider: "google",
        options: {
          redirectTo: `${window.location.origin}/auth/callback?next=${encodeURIComponent(safeRedirectTo)}`,
        },
      });

      if (error) {
        setAuthError(error.message);
        setIsGoogleLoading(false);
        return;
      }

      if (!data?.url) {
        setAuthError("Unable to start Google sign-in. Please try again.");
        setIsGoogleLoading(false);
      }
    } catch (err) {
      setAuthError(
        err instanceof Error
          ? err.message
          : "Unexpected error starting Google sign-in. Please try again."
      );
      setIsGoogleLoading(false);
    } finally {
      setIsAuthPending(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-background px-4 py-12">
      <div className="mb-8">
        <BrandLogo showTagline />
      </div>

      <Card className="w-full max-w-md border-border bg-card">
        <CardHeader className="space-y-1.5 border-b border-border pb-5">
          <CardTitle className="text-xl">
            {isLogin ? "Sign in to DEVIL" : "Create Founder Account"}
          </CardTitle>
          <CardDescription>
            {isLogin
              ? "Access your pitch sessions, panel transcripts, and readiness reports."
              : "Prepare your startup for institutional scrutiny with the Devil's Advocate Panel."}
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-5 pt-6">
          {!isConfigured && (
            <div className="rounded-lg border border-warning/35 bg-warning/10 p-3.5 text-xs text-secondary space-y-2">
              <div className="flex items-center gap-2 font-semibold text-warning">
                <AlertCircle className="h-4 w-4 shrink-0" />
                Supabase Auth Not Configured
              </div>
              <p className="leading-relaxed">
                Set <code className="text-primary">NEXT_PUBLIC_SUPABASE_URL</code>{" "}
                and{" "}
                <code className="text-primary">
                  NEXT_PUBLIC_SUPABASE_ANON_KEY
                </code>{" "}
                in <code className="text-primary">.env.local</code> to enable
                live authentication.
              </p>
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-1 font-medium text-gold hover:text-gold-soft"
              >
                Continue to Dashboard in local preview
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          )}

          {authError && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-lg border border-error/40 bg-error/10 p-3 text-xs text-error"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{authError}</span>
            </div>
          )}

          {authMessage && (
            <div
              role="status"
              className="flex items-start gap-2.5 rounded-lg border border-success/40 bg-success/10 p-3 text-xs text-success"
            >
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{authMessage}</span>
            </div>
          )}

          <Button
            type="button"
            variant="secondary"
            className="w-full"
            onClick={handleGoogleOAuth}
            disabled={isGoogleLoading || isSubmitting}
          >
            {isGoogleLoading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
                <path
                  fill="currentColor"
                  d="M21.35 11.1h-9.17v2.73h6.51c-.33 3.81-3.5 5.44-6.5 5.44C8.36 19.27 5 16.25 5 12c0-4.1 3.2-7.27 7.2-7.27c3.09 0 4.9 1.97 4.9 1.97L19 4.72S16.56 2 12.1 2C6.42 2 2.03 6.8 2.03 12c0 5.05 4.13 10 10.22 10c5.35 0 9.25-3.67 9.25-9.09c0-1.15-.15-1.81-.15-1.81Z"
                />
              </svg>
            )}
            Continue with Google
          </Button>

          <div className="relative flex items-center py-1">
            <div className="flex-grow border-t border-border" />
            <span className="mx-3 shrink text-xs uppercase tracking-wider text-muted">
              or with email
            </span>
            <div className="flex-grow border-t border-border" />
          </div>

          {isLogin ? (
            <form
              onSubmit={loginForm.handleSubmit(handleLoginSubmit)}
              className="space-y-4"
              noValidate
            >
              <div className="space-y-1.5">
                <Label htmlFor="login-email">Email Address</Label>
                <Input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  placeholder="founder@company.com"
                  {...loginForm.register("email")}
                />
                {loginForm.formState.errors.email && (
                  <p className="text-xs text-error">
                    {loginForm.formState.errors.email.message}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="login-password">Password</Label>
                <Input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="••••••••"
                  {...loginForm.register("password")}
                />
                {loginForm.formState.errors.password && (
                  <p className="text-xs text-error">
                    {loginForm.formState.errors.password.message}
                  </p>
                )}
              </div>

              <Button
                type="submit"
                className="w-full"
                disabled={isSubmitting || isGoogleLoading}
              >
                {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
                Sign In
              </Button>
            </form>
          ) : (
            <form
              onSubmit={signupForm.handleSubmit(handleSignupSubmit)}
              className="space-y-4"
              noValidate
            >
              <div className="space-y-1.5">
                <Label htmlFor="signup-name">Full Name</Label>
                <Input
                  id="signup-name"
                  type="text"
                  autoComplete="name"
                  placeholder="Alex Rivera"
                  {...signupForm.register("fullName")}
                />
                {signupForm.formState.errors.fullName && (
                  <p className="text-xs text-error">
                    {signupForm.formState.errors.fullName.message}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="signup-email">Work Email</Label>
                <Input
                  id="signup-email"
                  type="email"
                  autoComplete="email"
                  placeholder="founder@company.com"
                  {...signupForm.register("email")}
                />
                {signupForm.formState.errors.email && (
                  <p className="text-xs text-error">
                    {signupForm.formState.errors.email.message}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="signup-password">Password</Label>
                <Input
                  id="signup-password"
                  type="password"
                  autoComplete="new-password"
                  placeholder="Min 8 chars, 1 uppercase, 1 number"
                  {...signupForm.register("password")}
                />
                {signupForm.formState.errors.password && (
                  <p className="text-xs text-error">
                    {signupForm.formState.errors.password.message}
                  </p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="signup-confirm">Confirm Password</Label>
                <Input
                  id="signup-confirm"
                  type="password"
                  autoComplete="new-password"
                  placeholder="••••••••"
                  {...signupForm.register("confirmPassword")}
                />
                {signupForm.formState.errors.confirmPassword && (
                  <p className="text-xs text-error">
                    {signupForm.formState.errors.confirmPassword.message}
                  </p>
                )}
              </div>

              <Button
                type="submit"
                className="w-full"
                disabled={isSubmitting || isGoogleLoading}
              >
                {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
                Create Account
              </Button>
            </form>
          )}
        </CardContent>

        <CardFooter className="justify-center border-t border-border pt-5 text-xs text-secondary">
          {isLogin ? (
            <p>
              New to DEVIL?{" "}
              <Link
                href="/signup"
                className="font-semibold text-gold hover:text-gold-soft"
              >
                Create a founder account
              </Link>
            </p>
          ) : (
            <p>
              Already have an account?{" "}
              <Link
                href="/login"
                className="font-semibold text-gold hover:text-gold-soft"
              >
                Sign in
              </Link>
            </p>
          )}
        </CardFooter>
      </Card>
    </div>
  );
}

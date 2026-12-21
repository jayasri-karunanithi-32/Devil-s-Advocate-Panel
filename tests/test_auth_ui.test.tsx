import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { AuthForm } from "@/components/auth/auth-form";
import { loginSchema, signupSchema } from "@/lib/validation/auth";

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

vi.mock("@/lib/supabase/config", () => ({
  getSupabaseConfig: () => ({
    url: "https://example.supabase.co",
    anonKey: "anon-key",
    isConfigured: true,
  }),
}));

vi.mock("@/lib/supabase/client", () => ({
  createClient: () => null,
}));

describe("Authentication Form & Validation", () => {
  it("validates valid login/signup schemas and renders AuthForm in login mode", () => {
    expect(
      loginSchema.safeParse({ email: "founder@example.com", password: "Password123" }).success
    ).toBe(true);
    expect(
      signupSchema.safeParse({
        fullName: "Asha Rao",
        email: "asha@example.com",
        password: "Password123",
        confirmPassword: "Password123",
      }).success
    ).toBe(true);

    render(<AuthForm mode="login" />);

    expect(screen.getByRole("button", { name: /Sign In/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/Email/i)).toBeInTheDocument();
  });

  it("rejects mismatched signup passwords and renders initial auth error", () => {
    const mismatch = signupSchema.safeParse({
      fullName: "Asha Rao",
      email: "asha@example.com",
      password: "Password123",
      confirmPassword: "Different123",
    });
    expect(mismatch.success).toBe(false);

    render(<AuthForm mode="signup" initialError="Invalid verification link" />);

    expect(screen.getByText("Invalid verification link")).toBeInTheDocument();
  });
});

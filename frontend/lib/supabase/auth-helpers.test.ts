import assert from "node:assert/strict";
import { describe, it } from "node:test";
import type { Session } from "@supabase/supabase-js";
import type * as AuthHelpersModule from "./auth-helpers";

const {
  ensureSessionEstablished,
  getSafeRedirectPath,
  processAuthCallback,
  signInWithPasswordAndVerify,
} = (await import(
  new URL("./auth-helpers.ts", import.meta.url).href
)) as typeof AuthHelpersModule;

function makeSession(token = "jwt-access-token"): Session {
  return {
    access_token: token,
    refresh_token: "refresh-token",
    expires_in: 3600,
    token_type: "bearer",
    user: {
      id: "user-123",
      aud: "authenticated",
      role: "authenticated",
      email: "founder@example.com",
      app_metadata: {},
      user_metadata: {},
      created_at: "2026-01-01T00:00:00Z",
    },
  };
}

describe("getSafeRedirectPath", () => {
  it("allows valid relative app routes", () => {
    assert.equal(getSafeRedirectPath("/dashboard"), "/dashboard");
    assert.equal(getSafeRedirectPath("/pitch/new?step=2"), "/pitch/new?step=2");
  });

  it("falls back for external, protocol-relative, or auth routes", () => {
    assert.equal(getSafeRedirectPath(null), "/dashboard");
    assert.equal(getSafeRedirectPath("https://evil.com"), "/dashboard");
    assert.equal(getSafeRedirectPath("//evil.com"), "/dashboard");
    assert.equal(getSafeRedirectPath("/login"), "/dashboard");
    assert.equal(getSafeRedirectPath("/signup"), "/dashboard");
    assert.equal(getSafeRedirectPath("/auth/callback?code=123"), "/dashboard");
  });
});

describe("ensureSessionEstablished", () => {
  it("returns immediately when getSession already sees the established session", async () => {
    const session = makeSession("first-attempt-token");
    const mockClient = {
      auth: {
        async getSession() {
          return { data: { session }, error: null };
        },
      },
    };

    const resolved = await ensureSessionEstablished(mockClient as never, session);
    assert.equal(resolved?.access_token, "first-attempt-token");
  });

  it("waits until getSession reflects the newly persisted session", async () => {
    const session = makeSession("delayed-cookie-token");
    let calls = 0;
    const mockClient = {
      auth: {
        async getSession() {
          calls += 1;
          return {
            data: { session: calls >= 3 ? session : null },
            error: null,
          };
        },
      },
    };

    const resolved = await ensureSessionEstablished(
      mockClient as never,
      null,
      5,
      5
    );
    assert.equal(calls, 3);
    assert.equal(resolved?.access_token, "delayed-cookie-token");
  });
});

describe("signInWithPasswordAndVerify", () => {
  it("succeeds on the first attempt when credentials are valid and session is established", async () => {
    const session = makeSession("token-1");
    const mockClient = {
      auth: {
        async signInWithPassword() {
          return { data: { user: session.user, session }, error: null };
        },
        async getSession() {
          return { data: { session }, error: null };
        },
      },
    };

    const result = await signInWithPasswordAndVerify(mockClient as never, {
      email: "founder@example.com",
      password: "Password123",
    });

    assert.equal(result.ok, true);
    assert.equal(result.session?.access_token, "token-1");
    assert.equal(result.error, undefined);
  });

  it("surfaces failure cleanly and succeeds on retry without needing a page refresh", async () => {
    const session = makeSession("retry-token");
    let attempt = 0;
    const mockClient = {
      auth: {
        async signInWithPassword() {
          attempt += 1;
          if (attempt === 1) {
            return {
              data: { user: null, session: null },
              error: { message: "Invalid login credentials" },
            };
          }
          return { data: { user: session.user, session }, error: null };
        },
        async getSession() {
          return { data: { session: attempt >= 2 ? session : null }, error: null };
        },
      },
    };

    const firstAttempt = await signInWithPasswordAndVerify(mockClient as never, {
      email: "founder@example.com",
      password: "wrong",
    });
    assert.equal(firstAttempt.ok, false);
    assert.equal(firstAttempt.error, "Invalid login credentials");

    const retryAttempt = await signInWithPasswordAndVerify(mockClient as never, {
      email: "founder@example.com",
      password: "Password123",
    });
    assert.equal(retryAttempt.ok, true);
    assert.equal(retryAttempt.session?.access_token, "retry-token");
  });

  it("does not report success when signInWithPassword returns no session", async () => {
    const mockClient = {
      auth: {
        async signInWithPassword() {
          return { data: { user: null, session: null }, error: null };
        },
        async getSession() {
          return { data: { session: null }, error: null };
        },
      },
    };

    const result = await signInWithPasswordAndVerify(mockClient as never, {
      email: "founder@example.com",
      password: "Password123",
    });
    assert.equal(result.ok, false);
    assert.match(result.error ?? "", /session could not be established/i);
  });
});

describe("processAuthCallback", () => {
  it("redirects to sanitized next path when OAuth code exchange establishes a session", async () => {
    const session = makeSession("oauth-token");
    const mockClient = {
      auth: {
        async exchangeCodeForSession(code: string) {
          assert.equal(code, "auth-code-123");
          return { data: { session }, error: null };
        },
      },
    };

    const outcome = await processAuthCallback(mockClient as never, {
      code: "auth-code-123",
      tokenHash: null,
      type: null,
      errorParam: null,
      errorDescription: null,
      nextParam: "/pitch/new",
    });

    assert.deepEqual(outcome, { ok: true, redirectPath: "/pitch/new" });
  });

  it("returns structured error when OAuth code exchange fails or yields no session", async () => {
    const mockClient = {
      auth: {
        async exchangeCodeForSession() {
          return {
            data: { session: null },
            error: { message: "PKCE code verifier not found" },
          };
        },
      },
    };

    const outcome = await processAuthCallback(mockClient as never, {
      code: "stale-code",
      tokenHash: null,
      type: null,
      errorParam: null,
      errorDescription: null,
      nextParam: "/dashboard",
    });

    assert.deepEqual(outcome, {
      ok: false,
      errorCode: "oauth_callback_failed",
      errorDescription: "PKCE code verifier not found",
      nextPath: "/dashboard",
    });
  });

  it("forwards provider error parameters and preserves safe nextPath", async () => {
    const outcome = await processAuthCallback(null, {
      code: null,
      tokenHash: null,
      type: null,
      errorParam: "access_denied",
      errorDescription: "User cancelled Google sign-in",
      nextParam: "/pitch/new",
    });

    assert.deepEqual(outcome, {
      ok: false,
      errorCode: "access_denied",
      errorDescription: "User cancelled Google sign-in",
      nextPath: "/pitch/new",
    });
  });
});

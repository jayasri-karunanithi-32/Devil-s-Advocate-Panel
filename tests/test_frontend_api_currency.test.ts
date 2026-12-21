import { describe, expect, it, vi, beforeEach } from "vitest";
import { convertUsdTextToInr } from "@/lib/currency";
import { ApiError, apiRequest } from "@/services/api/client";

const mockGetSession = vi.fn();

vi.mock("@/lib/supabase/client", () => ({
  createClient: () => ({
    auth: {
      getSession: () => mockGetSession(),
    },
  }),
}));

describe("Frontend API Client & Currency Helper", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("attaches Supabase Bearer JWT on apiRequest and converts USD text to INR", async () => {
    mockGetSession.mockResolvedValue({
      data: { session: { access_token: "jwt-abc-123" } },
    });

    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: "healthy" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    const data = await apiRequest<{ status: string }>("/health");
    expect(data.status).toBe("healthy");
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8000/health",
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: "Bearer jwt-abc-123",
        }),
      })
    );

    const converted = convertUsdTextToInr("Raising $2.0M Seed", 85);
    expect(converted).toContain("₹17.00 Cr");
  });

  it("throws ApiError with backend detail on HTTP error and preserves USD when rate is null", async () => {
    mockGetSession.mockResolvedValue({ data: { session: null } });

    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 400,
      json: async () => ({ detail: "Prompt must be a non-empty string." }),
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiRequest("/analyze", { method: "POST" })).rejects.toMatchObject({
      name: "ApiError",
      status: 400,
      detail: "Prompt must be a non-empty string.",
    } satisfies Partial<ApiError>);

    expect(convertUsdTextToInr("Raising $2.0M Seed", null)).toBe("Raising $2.0M Seed");
  });
});

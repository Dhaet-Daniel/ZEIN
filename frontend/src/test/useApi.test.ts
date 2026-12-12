/** @vitest-environment jsdom */
import { describe, expect, it, vi } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { useApi } from "../lib/useApi";


vi.mock("../context/AuthContext", () => ({ useAuth: () => ({ token: "tok" }) }));
const apiMock = vi.fn();
vi.mock("../lib/api", () => ({ api: (...args: unknown[]) => apiMock(...args) }));

describe("useApi", () => {
  it("loads data then clears loading", async () => {
    apiMock.mockResolvedValueOnce({ ok: true });
    const { result } = renderHook(() => useApi<any>("/x"));
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.data).toEqual({ ok: true });
    expect(result.current.error).toBeNull();
  });

  it("clears stale data on error (no misleading stale display)", async () => {
    apiMock.mockResolvedValueOnce({ ok: true });
    const { result, rerender } = renderHook(({ p }) => useApi<any>(p), { initialProps: { p: "/x1" } });
    await waitFor(() => expect(result.current.data).toEqual({ ok: true }));
    apiMock.mockRejectedValueOnce(new Error("boom"));
    rerender({ p: "/x2" }); // new path triggers effect; ensures stale /x1 data is not shown for /x2
    await waitFor(() => {
      expect(result.current.error).toBe("boom");
      expect(result.current.data).toBeNull();
      expect(result.current.loading).toBe(false);
    });
  });

  it("surfaces 401/403/404/500/network messages", async () => {
    for (const msg of ["Unauthorized", "Forbidden", "Not found", "Server error", "Network unavailable"]) {
      apiMock.mockRejectedValueOnce(new Error(msg));
      const { result } = renderHook(() => useApi<any>("/" + msg));
      await waitFor(() => expect(result.current.loading).toBe(false));
      expect(result.current.error).toBe(msg);
      expect(result.current.data).toBeNull();
    }
  });
});

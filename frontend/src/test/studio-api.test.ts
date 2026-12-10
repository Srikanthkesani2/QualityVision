import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "@/lib/api";

afterEach(() => vi.unstubAllGlobals());

describe("local sprint API", () => {
  it("sends an explicit zero receipt quantity and canonical stage", async () => {
    const fetch = vi.fn().mockResolvedValue(new Response("{}"));
    vi.stubGlobal("fetch", fetch);
    await api.setBatchStatus(12, "received", 0);
    expect(JSON.parse(fetch.mock.calls[0]?.[1].body)).toEqual({
      delivery_status: "Received",
      actual_quantity: 0,
    });
  });

  it("uploads a group image with explicit fixed slots", async () => {
    const fetch = vi.fn().mockResolvedValue(new Response("{}"));
    vi.stubGlobal("fetch", fetch);
    await api.startSession(1, "group", [new File(["image"], "sample.png")], [2, 3]);
    const body = fetch.mock.calls[0]?.[1].body as FormData;
    expect([
      body.get("batch_id"),
      body.get("mode"),
      body.get("layout"),
      body.get("rows"),
      body.get("columns"),
    ]).toEqual(["1", "group", "grid", "2", "3"]);
    expect(body.getAll("files")).toHaveLength(1);
  });

  it("identifies retries by item and reports busy errors", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValue(new Response(JSON.stringify({ error: "CPU is busy" }), { status: 409 }));
    vi.stubGlobal("fetch", fetch);
    await expect(api.advanceSession(8, 3)).rejects.toEqual(new ApiError("CPU is busy", 409));
    expect(fetch.mock.calls[0]?.[0]).toContain("/api/inspection-sessions/8/advance");
    expect(JSON.parse(fetch.mock.calls[0]?.[1].body)).toEqual({ item_id: 3 });
  });
});

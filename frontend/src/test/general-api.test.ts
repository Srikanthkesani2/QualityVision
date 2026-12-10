import { afterEach, expect, it, vi } from "vitest";
import { api } from "@/lib/api";
import { processingGeneral } from "@/lib/general-api";

afterEach(() => vi.unstubAllGlobals());

it("uploads a general request without requiring a calibrated batch profile", async () => {
  const fetch = vi.fn().mockResolvedValue(new Response("{}"));
  vi.stubGlobal("fetch", fetch);
  const body = new FormData();
  body.set("inspection_mode", "general");
  body.set("mode", "video");
  body.set("fps", "1");
  body.append("files", new File(["video fixture"], "clip.avi"));
  await api.startGeneralSession(body);
  expect(fetch.mock.calls[0]?.[0]).toMatch(/\/api\/inspection-sessions$/);
  expect(fetch.mock.calls[0]?.[1]).toMatchObject({ method: "POST", body });
  expect(body.has("batch_id")).toBe(false);
});

it("uses the separate general namespace for resume actions", async () => {
  const fetch = vi.fn().mockResolvedValue(new Response("{}"));
  vi.stubGlobal("fetch", fetch);
  await api.controlGeneralSession(4, "resume");
  expect(fetch.mock.calls[0]?.[0]).toMatch(/\/general\/4\/resume$/);
  expect(fetch.mock.calls[0]?.[1].method).toBe("POST");
  expect(processingGeneral(undefined)).toBe(false);
});

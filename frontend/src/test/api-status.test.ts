import { describe, expect, it } from "vitest";
import { canonicalStatus } from "../lib/api";

describe("Backend status compatibility", () => {
  it.each([
    ["active", "Active"],
    ["inactive", "Inactive"],
    ["dispatched", "Dispatched"],
    ["in_transit", "In transit"],
    ["received", "Received"],
    ["pending", "Pending"],
    ["accepted", "Accepted"],
    ["rejected", "Rejected"],
    ["looks_normal", "Looks normal"],
    ["needs_review", "Needs review"],
    ["In transit", "In transit"],
    ["ACTIVE", "Active"],
    ["invalid", "invalid"],
  ])("converts %s to %s", (input, expected) => {
    expect(canonicalStatus(input)).toBe(expected);
  });
});

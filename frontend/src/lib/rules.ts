// Business rules shared by screens. Backend enum values live here in one place.
export const DELIVERY_STAGES = [
  { value: "dispatched", label: "Dispatched" },
  { value: "in_transit", label: "In transit" },
  { value: "received", label: "Received" },
] as const;

export const DECISIONS = [
  { value: "pending", label: "Pending" },
  { value: "accepted", label: "Accepted" },
  { value: "rejected", label: "Rejected" },
] as const;

export const key = (s: string | null | undefined) => (s ?? "").trim().toLowerCase().replace(/[\s-]+/g, "_");

export function stageIndex(status: string): number {
  return DELIVERY_STAGES.findIndex((s) => s.value === key(status));
}

/** Only the single next forward stage is allowed. */
export function nextStage(status: string) {
  const i = stageIndex(status);
  if (i < 0 || i >= DELIVERY_STAGES.length - 1) return null;
  return DELIVERY_STAGES[i + 1] ?? null;
}

export function isFlagged(aiStatus: string | null | undefined) {
  const k = key(aiStatus);
  return k.includes("review") || k.includes("anomal") || k.includes("defect");
}

export function aiLabel(aiStatus: string | null | undefined) {
  return isFlagged(aiStatus) ? "Needs review" : aiStatus ? "Looks normal" : "N/A";
}

/** Notes are required to reject, and to accept an image the AI flagged. */
export function notesRequired(decision: string, aiStatus: string | null | undefined) {
  const d = key(decision);
  return d === "rejected" || (d === "accepted" && isFlagged(aiStatus));
}

export function labelOf(list: readonly { value: string; label: string }[], v: string | null | undefined) {
  return list.find((x) => x.value === key(v))?.label ?? (v || "N/A");
}

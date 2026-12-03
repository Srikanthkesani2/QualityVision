export const NA = "N/A";
export const num = (v: number | null | undefined, d = 0) =>
  typeof v === "number" && Number.isFinite(v) ? v.toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: d }) : NA;
export const score = (v: number | null | undefined) => (typeof v === "number" ? v.toFixed(4) : NA);
export const pct = (v: number | null | undefined) => {
  if (typeof v !== "number" || !Number.isFinite(v)) return NA;
  const p = v <= 1 ? v * 100 : v;
  return `${p.toFixed(1)}%`;
};
export const ms = (v: number | null | undefined) => (typeof v === "number" ? `${Math.round(v)} ms` : NA);
export const date = (v: string | null | undefined, time = true) => {
  if (!v) return "—";
  const d = new Date(v);
  if (Number.isNaN(d.getTime())) return v;
  return d.toLocaleString(undefined, time ? { dateStyle: "medium", timeStyle: "short" } : { dateStyle: "medium" });
};
/** Normalizes {label: n} or [{name|label|status, count|value}] into pairs. */
export function pairs(d: unknown): { name: string; value: number }[] {
  if (!d) return [];
  if (Array.isArray(d))
    return d.map((r: Record<string, unknown>) => ({
      name: String(r["name"] ?? r["label"] ?? r["status"] ?? r["key"] ?? "?"),
      value: Number(r["count"] ?? r["value"] ?? 0),
    }));
  if (typeof d === "object") return Object.entries(d as Record<string, unknown>).map(([name, v]) => ({ name, value: Number(v) || 0 }));
  return [];
}

import { useEffect, useState } from "react";
import { api, type Inspection } from "@/lib/api";
import { useMut } from "@/lib/queries";
import { DECISIONS, aiLabel, isFlagged, key, notesRequired } from "@/lib/rules";
import { date, ms, score } from "@/lib/format";
import { AiTag, DecisionTag } from "./kit";
import { ImageCompare } from "./ImageCompare";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

export function Metrics({ i }: { i: Inspection }) {
  const rows: [string, string][] = [
    ["Anomaly score", score(i.anomaly_score)],
    ["Calibrated threshold", score(i.threshold)],
    ["AI status", aiLabel(i.ai_status)],
    ["Model version", i.model_version ?? "N/A"],
    ["Processing time", ms(i.processing_time_ms)],
    ["Inspected", date(i.created_at)],
  ];
  const ratio = i.anomaly_score != null && i.threshold ? Math.min(i.anomaly_score / (i.threshold * 2), 1) : null;
  return (
    <div>
      <dl className="grid grid-cols-2 gap-px bg-border">
        {rows.map(([k, v]) => (
          <div key={k} className="bg-surface p-3">
            <dt className="label-mono">{k}</dt>
            <dd className="mt-1 font-mono text-sm">{v}</dd>
          </div>
        ))}
      </dl>
      {ratio !== null && (
        <div className="mt-3">
          <div className="relative h-1.5 bg-muted">
            <div className={cn("h-full", isFlagged(i.ai_status) ? "bg-amber" : "bg-cyan")} style={{ width: `${ratio * 100}%` }} />
            <div className="absolute inset-y-[-4px] left-1/2 w-px bg-foreground" title="Threshold" />
          </div>
          <div className="label-mono mt-1 flex justify-between"><span>0</span><span>threshold</span><span>2×</span></div>
        </div>
      )}
      <p className="mt-3 text-xs text-muted-foreground">Anomaly score is a distance measure compared to the calibrated threshold, not a confidence percentage.</p>
    </div>
  );
}

export function DecisionForm({ i }: { i: Inspection }) {
  const [decision, setDecision] = useState(key(i.manual_decision) || "pending");
  const [notes, setNotes] = useState(i.notes ?? "");
  const [touched, setTouched] = useState(false);
  useEffect(() => {
    setDecision(key(i.manual_decision) || "pending");
    setNotes(i.notes ?? "");
    setTouched(false);
  }, [i.id, i.manual_decision, i.notes]);
  const save = useMut((v: { d: string; n: string }) => api.decide(i.id, v.d, v.n), ["inspections", "inspection", "dashboard", "report", "batches", "analytics", "batch-quality", "supplier-quality"], "Review saved");
  const need = notesRequired(decision, i.ai_status);
  const invalid = need && !notes.trim();
  return (
    <form
      className="space-y-3"
      onSubmit={(e) => {
        e.preventDefault();
        setTouched(true);
        if (!invalid) save.mutate({ d: decision, n: notes.trim() });
      }}
    >
      <div className="label-mono">Manual quality decision</div>
      <div className="grid grid-cols-3 gap-px bg-border" role="radiogroup" aria-label="Decision">
        {DECISIONS.map((d) => (
          <button
            type="button"
            role="radio"
            aria-checked={decision === d.value}
            key={d.value}
            onClick={() => setDecision(d.value)}
            className={cn(
              "bg-surface py-2.5 text-sm transition-colors",
              decision === d.value && d.value === "accepted" && "bg-primary text-primary-foreground",
              decision === d.value && d.value === "rejected" && "bg-signal text-primary-foreground",
              decision === d.value && d.value === "pending" && "bg-accent text-foreground",
            )}
          >
            {d.label}
          </button>
        ))}
      </div>
      <div>
        <label htmlFor={`notes-${i.id}`} className="label-mono">Review notes {need && <span className="text-signal">· required</span>}</label>
        <Textarea id={`notes-${i.id}`} value={notes} onChange={(e) => setNotes(e.target.value)} rows={3} className="mt-1.5 rounded-none" aria-invalid={touched && invalid} />
        {touched && invalid && (
          <p className="mt-1 text-xs text-signal">
            {decision === "rejected" ? "Explain why this image is rejected." : "This image was flagged Needs review — explain why you accept it."}
          </p>
        )}
      </div>
      <div className="flex items-center justify-between gap-3">
        <span className="flex gap-2"><AiTag status={i.ai_status} /><DecisionTag value={(save.data ?? i).manual_decision} /></span>
        <Button type="submit" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save review"}</Button>
      </div>
    </form>
  );
}

export function InspectionDetail({ i }: { i: Inspection }) {
  return (
    <div className="space-y-5">
      <div className="label-mono">{i.inspection_code} · {i.batch_code} · {i.product_name} · {i.supplier_name}</div>
      <ImageCompare original={i.original_image_url} heatmap={i.heatmap_image_url} />
      <Metrics i={i} />
      <DecisionForm i={i} />
    </div>
  );
}

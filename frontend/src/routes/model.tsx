import { useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { useModel } from "@/lib/queries";
import { pageHead } from "@/lib/head";
import { num, pct } from "@/lib/format";
import { EmptyState, ErrorState, Notice, PageHeader, Panel, Reveal, Rows, Tag, tableWrap, td, th } from "@/components/qv/kit";

export const Route = createFileRoute("/model")({
  head: pageHead("AI model", "PatchCore model details, calibration and evaluation metrics."),
  component: Model,
});

const NA = "Not available";
type R = Record<string, unknown>;
const pick = (o: R | null | undefined, ...keys: string[]): unknown => {
  if (!o) return undefined;
  for (const k of keys) if (o[k] !== undefined && o[k] !== null) return o[k];
  const m = o["metrics"];
  if (m && typeof m === "object") for (const k of keys) if ((m as R)[k] != null) return (m as R)[k];
  return undefined;
};
const metric = (v: unknown) => (typeof v === "number" ? pct(v) : NA);
const str = (v: unknown) => (v === undefined || v === null || v === "" ? NA : Array.isArray(v) ? v.join(" × ") : String(v));

function Confusion({ m }: { m: unknown }) {
  let g: number[][] | null = null;
  if (Array.isArray(m) && Array.isArray(m[0])) g = m as number[][];
  else if (m && typeof m === "object") {
    const o = m as R;
    const n = (k: string) => Number(o[k] ?? 0);
    if (["true_negative", "false_positive", "false_negative", "true_positive"].every((k) => k in o))
      g = [[n("true_negative"), n("false_positive")], [n("false_negative"), n("true_positive")]];
    else if (["tn", "fp", "fn", "tp"].every((k) => k in o))
      g = [[n("tn"), n("fp")], [n("fn"), n("tp")]];
  }
  if (!g) return <p className="label-mono">{NA}</p>;
  const max = Math.max(...g.flat(), 1);
  const lab = ["Normal", "Anomalous"];
  return (
    <div className="grid grid-cols-[auto_1fr_1fr] gap-px text-center text-xs">
      <div />
      {lab.map((l) => <div key={l} className="label-mono py-1">Pred · {l}</div>)}
      {g.map((row, i) => (
        <div key={i} className="contents">
          <div className="label-mono flex items-center pr-2">True · {lab[i]}</div>
          {row.map((v, j) => (
            <div key={j} className="border border-border py-6 font-display text-2xl" style={{ background: `color-mix(in oklab, ${i === j ? "var(--lime)" : "var(--signal)"} ${(v / max) * 35}%, transparent)` }}>{v}</div>
          ))}
        </div>
      ))}
    </div>
  );
}

function Model() {
  const [product, setProduct] = useState("bottle");
  const q = useModel(product);
  return (
    <div>
      <PageHeader index="08" title="AI model" lead="Technical profile of the local anomaly-detection engine. All values come from the backend; missing values show as Not available." />
      <div className="mb-6 flex flex-wrap gap-2">
        {["bottle", "screw", "tile"].map((p) => (
          <button key={p}
            aria-pressed={product === p}
            onClick={() => setProduct(p)}
            className={`border px-5 py-2 font-mono text-sm capitalize ${
              product === p
                ? "border-primary bg-primary/10 text-primary"
                : "border-border text-muted-foreground"
            }`}>
            {p}
          </button>
        ))}
      </div>
      {q.isPending ? <Rows n={6} /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : (() => {
        const d = q.data;
        const ev = d.evaluation;
        const cal = d.calibration;
        const spec: [string, string][] = [
          ["Architecture", str(d.model_name)], ["Backbone", str(d.backbone)], ["Framework", str(d.framework)], ["Dataset", str(d.dataset)],
          ["Version", str(d.model_version)], ["Device", str(d.device)], ["Execution", str(d.execution)], ["Image size", str(d.image_size)],
          ["Model size", d.model_size_mb != null ? `${num(d.model_size_mb, 1)} MB` : NA],
          ["Threshold", str(pick(cal, "threshold"))], ["Calibration samples", str(pick(cal, "calibration_images", "sample_count", "samples", "num_samples", "n_samples"))],
        ];
        const metrics: [string, unknown][] = [
          ["Accuracy", pick(ev, "accuracy")], ["Precision", pick(ev, "precision")], ["Recall", pick(ev, "recall")],
          ["F1 score", pick(ev, "f1", "f1_score")], ["Image AUROC", pick(ev, "image_auroc", "image_AUROC")], ["Pixel AUROC", pick(ev, "pixel_auroc", "pixel_AUROC")],
        ];
        const per = pick(ev, "category_results", "per_category", "categories");
        const perRows: R[] = Array.isArray(per) ? (per as R[]) : per && typeof per === "object" ? Object.entries(per as R).map(([category, v]) => ({ category, ...(v as R) })) : [];
        const timing = pick(ev, "inference_time_ms", "mean_inference_ms", "avg_inference_ms", "inference_timing");
        const lim = Array.isArray(d.limitations) ? d.limitations : d.limitations ? [d.limitations] : [];
        return (
          <div className="space-y-6">
            <Reveal className="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
              <Panel title="Pipeline">
                <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
                  {["Image", str(d.image_size), `${str(d.backbone)} features`, "Memory bank", "kNN distance", "Score + heatmap"].map((s, i, a) => (
                    <span key={i} className="flex items-center gap-2"><span className="border border-border px-2.5 py-1.5">{s}</span>{i < a.length - 1 && <span className="text-primary">→</span>}</span>
                  ))}
                </div>
                <dl className="mt-6 grid grid-cols-2 gap-px bg-border sm:grid-cols-3">
                  {spec.map(([k, v]) => <div key={k} className="bg-surface p-3"><dt className="label-mono">{k}</dt><dd className={`mt-1 font-mono text-sm ${v === NA ? "text-muted-foreground" : ""}`}>{v}</dd></div>)}
                </dl>
              </Panel>
              <Panel title="Artifacts">
                <ul className="space-y-3">
                  {[["Model file", d.model_file_exists], ["Calibration", d.calibration_exists], ["Evaluation", d.evaluation_exists], ["All required files", d.required_files_available]].map(([k, v]) => (
                    <li key={String(k)} className="flex justify-between text-sm"><span>{k}</span>{v ? <Tag tone="lime">Available</Tag> : <Tag tone="signal">Missing</Tag>}</li>
                  ))}
                </ul>
              </Panel>
            </Reveal>
            <Reveal i={1}>
              <Panel title="Evaluation metrics" meta={ev ? "from evaluation file" : NA}>
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6">
                  {metrics.map(([k, v]) => (
                    <div key={k} className="border-l border-border px-4 py-3 first:border-l-0">
                      <div className="label-mono">{k}</div>
                      <div className={`mt-2 font-display text-3xl ${typeof v === "number" ? "text-primary" : "text-base text-muted-foreground"}`}>{metric(v)}</div>
                    </div>
                  ))}
                </div>
                <div className="label-mono mt-4">Inference timing: {typeof timing === "number" ? `${num(timing)} ms` : str(timing && typeof timing === "object" ? JSON.stringify(timing) : timing)}</div>
              </Panel>
            </Reveal>
            <div className="grid gap-6 lg:grid-cols-2">
              <Reveal i={2}><Panel title="Confusion matrix"><Confusion m={pick(ev, "confusion_matrix")} /></Panel></Reveal>
              <Reveal i={3}>
                <Panel title="Per-category results">
                  {!perRows.length ? <EmptyState title={NA} /> : (
                    <div className={tableWrap}>
                      <table className="w-full">
                        <thead><tr>{Object.keys(perRows[0]!).map((k) => <th key={k} className={th}>{k.replace(/_/g, " ")}</th>)}</tr></thead>
                        <tbody>{perRows.map((r, i) => <tr key={i} className="border-t border-border">{Object.values(r).map((v, j) => <td key={j} className={`${td} font-mono`}>{typeof v === "number" ? (v <= 1 ? v.toFixed(3) : v) : String(v)}</td>)}</tr>)}</tbody>
                      </table>
                    </div>
                  )}
                </Panel>
              </Reveal>
            </div>
            <Panel title="Limitations">
              {lim.length ? <ul className="list-inside list-disc space-y-1 text-sm text-muted-foreground">{lim.map((l, i) => <li key={i}>{String(l)}</li>)}</ul> : <p className="text-sm text-muted-foreground">{NA}</p>}
              <div className="mt-4"><Notice>Evaluation applies to the selected MVTec AD product category. Anomaly scores are distances, not confidence percentages. Human review is required.</Notice></div>
            </Panel>
          </div>
        );
      })()}
    </div>
  );
}

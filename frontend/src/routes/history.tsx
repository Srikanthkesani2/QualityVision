import { useQuery } from "@tanstack/react-query";
import { Link, createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { api, assetUrl } from "@/lib/api";
import { useBatches, useInspection, useInspections } from "@/lib/queries";
import { DECISIONS } from "@/lib/rules";
import { date, ms, score } from "@/lib/format";
import { pageHead } from "@/lib/head";
import { InspectionDetail } from "@/components/qv/InspectionResult";
import { AiTag, DecisionTag, EmptyState, ErrorState, PageHeader, Rows, tableWrap, td, th, trow } from "@/components/qv/kit";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";

export const Route = createFileRoute("/history")({
  head: pageHead("Inspection history", "All inspections with AI results, manual decisions and heatmaps."),
  component: History,
});
const sel = "h-9 border border-input bg-background px-3 text-sm";

function Detail({ id }: { id: number }) {
  const q = useInspection(id);
  if (q.isPending) return <Rows n={4} />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  return <InspectionDetail i={q.data} />;
}

function History() {
  const [batch, setBatch] = useState("");
  const [ai, setAi] = useState("");
  const [dec, setDec] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const batches = useBatches();
  const general = useQuery({
    queryKey: ["general-history", batch], queryFn: () => api.generalHistory(batch ? Number(batch) : undefined),
  });
  const list = useInspections({ batch_id: batch || undefined, ai_status: ai || undefined, manual_decision: dec || undefined });
  return (
    <div>
      <PageHeader index="06" title="Inspection history" lead="Every inspection submitted to the local model, with its review state." />
      <div className="mb-4 flex flex-wrap gap-3">
        <select aria-label="Batch" className={sel} value={batch} onChange={(e) => setBatch(e.target.value)}>
          <option value="">All batches</option>
          {batches.data?.map((b) => <option key={b.id} value={b.id}>{b.batch_code}</option>)}
        </select>
        <select aria-label="AI status" className={sel} value={ai} onChange={(e) => setAi(e.target.value)}>
          <option value="">All AI results</option><option value="Looks normal">Looks normal</option><option value="Needs review">Needs review</option>
        </select>
        <select aria-label="Manual decision" className={sel} value={dec} onChange={(e) => setDec(e.target.value)}>
          <option value="">All decisions</option>
          {DECISIONS.map((d) => <option key={d.value} value={d.value}>{d.label}</option>)}
        </select>
      </div>
      <details className="mb-4 border border-border p-3">
        <summary>Experimental general session history</summary>
        {general.isPending ? <Rows n={2} /> : general.isError ? <ErrorState error={general.error} /> :
          general.data.length ? <ul className="space-y-1">{general.data.map((run) =>
            <li key={run.id}><Link className="text-primary underline" to="/inspect" search={{ general: run.id }}>
              General #{run.id} · {run.mode} · {run.status}
            </Link> · {run.uncertain} uncertain · {run.human_confirmed_defects} human confirmed</li>
          )}</ul> : <p>No general sessions in this selection.</p>}
      </details>
      {list.isPending ? <Rows /> : list.isError ? <ErrorState error={list.error} retry={() => list.refetch()} /> : !list.data?.length ? <EmptyState title="No inspections match" body="Adjust filters or run an inspection." /> : (
        <div className={tableWrap}>
          <table className="w-full">
            <thead><tr>{["", "Code", "Batch", "Supplier", "Product", "AI", "Decision", "Score", "Time", "Date"].map((h, i) => <th key={i} className={th}>{h}</th>)}</tr></thead>
            <tbody>
              {list.data.map((i) => (
                <tr key={i.id} className={`${trow} cursor-pointer`} onClick={() => setOpen(i.id)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setOpen(i.id)}>
                  <td className="px-3 py-1.5">{i.original_image_url ? <img src={assetUrl(i.original_image_url)!} alt="" className="h-9 w-9 border border-border object-cover" loading="lazy" /> : <span className="block h-9 w-9 border border-border" />}</td>
                  <td className={`${td} font-mono text-primary`}>{i.inspection_code}</td>
                  <td className={`${td} font-mono`}>{i.batch_code}</td>
                  <td className={td}>{i.supplier_name}</td>
                  <td className={td}>{i.product_name}</td>
                  <td className={td}><AiTag status={i.ai_status} /></td>
                  <td className={td}><DecisionTag value={i.manual_decision} /></td>
                  <td className={`${td} font-mono`}>{score(i.anomaly_score)}</td>
                  <td className={`${td} font-mono text-muted-foreground`}>{ms(i.processing_time_ms)}</td>
                  <td className={`${td} text-muted-foreground`}>{date(i.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Sheet open={open !== null} onOpenChange={(o) => !o && setOpen(null)}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-xl">
          <SheetHeader><SheetTitle>Inspection detail</SheetTitle></SheetHeader>
          <div className="mt-4">{open !== null && <Detail id={open} />}</div>
        </SheetContent>
      </Sheet>
    </div>
  );
}

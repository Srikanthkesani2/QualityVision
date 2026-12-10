import { BatchQuality, SupplierQuality } from "@/components/qv/BatchQuality";
import { Link, createFileRoute } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Download, Printer } from "lucide-react";
import { toast } from "sonner";
import { api, assetUrl } from "@/lib/api";
import { useBatches, useReport } from "@/lib/queries";
import { date, ms, score } from "@/lib/format";
import { pageHead } from "@/lib/head";
import { AiTag, DecisionTag, DeliveryTag, EmptyState, ErrorState, Notice, PageHeader, Rows, tableWrap, td, th } from "@/components/qv/kit";
import { Logo } from "@/components/qv/Logo";
import { Button } from "@/components/ui/button";

export const Route = createFileRoute("/reports")({
  validateSearch: (s: Record<string, unknown>): { batch?: number } => (Number(s["batch"]) > 0 ? { batch: Number(s["batch"]) } : {}),
  head: pageHead("Reports", "Batch inspection reports with CSV export and A4 print."),
  component: Reports,
});

const SUMMARY: [string, string][] = [
  ["total_inspections", "Inspections"],
  ["accepted", "Accepted"],
  ["rejected", "Rejected"],
  ["pending", "Pending"],
  ["ai_flagged", "AI flagged"],
];

function Reports() {
  const search = Route.useSearch();
  const navigate = Route.useNavigate();
  const batches = useBatches();
  const id = search.batch ?? null;
  const r = useReport(id);
  const analytics = useQuery({queryKey: ["analytics"], queryFn: api.analytics});
  const [dl, setDl] = useState(false);

  const csv = async () => {
    setDl(true);
    try {
      const blob = await api.csv();
      const u = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = u;
      a.download = "inspections.csv";
      a.click();
      URL.revokeObjectURL(u);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Export failed");
    } finally {
      setDl(false);
    }
  };

  return (
    <div>
      <div className="no-print">
        <PageHeader
          index="07"
          title="Reports"
          lead="Batch-level inspection summaries. Print produces a clean A4 document."
          actions={
            <>
              <Button variant="outline" className="rounded-none" onClick={csv} disabled={dl}><Download className="h-4 w-4" /> {dl ? "Exporting…" : "Export CSV"}</Button>
              <Button className="rounded-none" onClick={() => window.print()} disabled={!r.data}><Printer className="h-4 w-4" /> Print report</Button>
            </>
          }
        />
        <select aria-label="Batch" className="mb-6 h-10 w-full max-w-md border border-input bg-background px-3 text-sm" value={id ?? ""} onChange={(e) => navigate({ search: e.target.value ? { batch: Number(e.target.value) } : {} })}>
          <option value="">{batches.isPending ? "Loading…" : batches.isError ? "Batches unavailable" : "Select a batch"}</option>
          {batches.data?.map((b) => <option key={b.id} value={b.id}>{b.batch_code} — {b.product_name}</option>)}
        </select>
      </div>
      {id === null && <div className="mb-6 space-y-6">
        <SupplierQuality />
        <h2 className="font-display text-2xl">Supplier performance and product trends</h2>
        <Notice>These are observation and review counts. Multiple observations can depict the same physical product.</Notice>
        {analytics.isPending ? <Rows /> : analytics.isError ? <ErrorState error={analytics.error} retry={() => analytics.refetch()} /> : <>
          {analytics.data.suppliers.length ? <div className={tableWrap}><table className="w-full">
            <caption className="pb-2 text-left">Supplier delivery and observation summary</caption>
            <thead><tr>{["Supplier", "Batches", "Received", "Measured receipts", "Shortage", "Excess", "Observations", "AI flagged", "Accepted", "Rejected", "Pending"].map(label => <th key={label} className={th}>{label}</th>)}</tr></thead>
            <tbody>{analytics.data.suppliers.map(supplier => <tr key={supplier.id}>
              {[supplier.name, supplier.batches, supplier.received_batches, supplier.measured_receipts, supplier.shortage, supplier.excess, supplier.observations, supplier.ai_flagged, supplier.accepted, supplier.rejected, supplier.pending].map((value, index) => <td key={index} className={td}>{value}</td>)}
            </tr>)}</tbody>
          </table></div> : <EmptyState title="No supplier activity" />}
          {analytics.data.product_trends.length ? <div className={tableWrap}><table className="w-full">
            <caption className="pb-2 text-left">Daily observations by product</caption>
            <thead><tr>{["Product", "Date (UTC)", "Observations", "AI flagged", "Accepted", "Rejected", "Pending"].map(label => <th key={label} className={th}>{label}</th>)}</tr></thead>
            <tbody>{analytics.data.product_trends.map(row => <tr key={`${row.product_id}-${row.product}-${row.date}`}>
              {[row.product, row.date, row.observations, row.ai_flagged, row.accepted, row.rejected, row.pending].map((value, index) => <td key={index} className={td}>{value}</td>)}
            </tr>)}</tbody>
          </table></div> : <EmptyState title="No product observations" />}
        </>}
      </div>}
      {id === null ? <EmptyState title="Select a batch" body="Choose a batch to build its inspection report." /> : r.isPending ? <Rows /> : r.isError ? <ErrorState error={r.error} retry={() => r.refetch()} /> : (
        <article className="space-y-6">
          <div className="flex items-start justify-between border-b border-border pb-4">
            <div>
              <Logo />
              <h2 className="mt-4 font-display text-3xl">Batch report · <span className="font-mono">{r.data.batch.batch_code}</span></h2>
              <div className="label-mono mt-1">Generated {date(new Date().toISOString())}</div>
            </div>
            <DeliveryTag value={r.data.batch.delivery_status} />
          </div>
          <dl className="grid grid-cols-2 gap-4 text-sm md:grid-cols-4">
            {[["Supplier", `${r.data.batch.supplier_name} (${r.data.batch.supplier_code})`], ["Product", r.data.batch.product_name], ["Expected", String(r.data.batch.expected_quantity)], ["Received", String(r.data.batch.actual_quantity ?? "Unrecorded")], ["Shortage", String(r.data.batch.shortage ?? "Unrecorded")], ["Excess", String(r.data.batch.excess ?? "Unrecorded")], ["Manufactured", date(r.data.batch.manufacture_date, false)]].map(([k, v]) => (
              <div key={k}><dt className="label-mono">{k}</dt><dd className="mt-1">{v}</dd></div>
            ))}
          </dl>
          <div className="grid grid-cols-5 border border-border">
            {SUMMARY.map(([k, l]) => (
              <div key={k} className="border-l border-border p-3 first:border-l-0">
                <div className="label-mono">{l}</div>
                <div className="mt-1 font-display text-2xl">{r.data.summary[k] ?? "N/A"}</div>
              </div>
            ))}
          </div>
          {r.data.sessions.length > 0 && <section>
            <h3 className="font-display text-lg">Inspection sessions</h3>
            <ul>{r.data.sessions.map(session => <li key={session.id}>#{session.id} · {session.mode} · {session.succeeded} successful / {session.failed} failed / {session.total} total · {session.model_version}</li>)}</ul>
          </section>}
          {!!r.data.general_sessions?.length && <section>
            <h3 className="font-display text-lg">Experimental general inspections</h3>
            <ul>{r.data.general_sessions.map(session => <li key={session.id}>
              <Link className="text-primary underline" to="/inspect" search={{ general: session.id }}>General #{session.id}</Link>
              {" · "}{session.status} · {session.uncertain} uncertain · {session.unsupported} unsupported · {session.human_confirmed_defects} human confirmed defects
            </li>)}</ul>
          </section>}
          <BatchQuality key={id} batch={r.data.batch.id} />
          {!r.data.inspections.length ? <EmptyState title="No inspections for this batch" /> : (
            <div className={tableWrap}>
              <table className="w-full">
                <thead><tr>{["Code", "Original", "Heatmap", "AI", "Decision", "Score", "Threshold", "Time", "Notes", "Date"].map((h) => <th key={h} className={th}>{h}</th>)}</tr></thead>
                <tbody>
                  {r.data.inspections.map((i) => (
                    <tr key={i.id} className="border-t border-border">
                      <td className={`${td} font-mono`}>{i.inspection_code}</td>
                      <td className="px-3 py-1.5">{i.original_image_url ? <a href={assetUrl(i.original_image_url)!} target="_blank" rel="noreferrer"><img src={assetUrl(i.original_image_url)!} alt="Original" className="h-10 w-10 object-cover" /></a> : "—"}</td>
                      <td className="px-3 py-1.5">{i.heatmap_image_url ? <a href={assetUrl(i.heatmap_image_url)!} target="_blank" rel="noreferrer"><img src={assetUrl(i.heatmap_image_url)!} alt="Heatmap" className="h-10 w-10 object-cover" /></a> : "—"}</td>
                      <td className={td}><AiTag status={i.ai_status} /></td>
                      <td className={td}><DecisionTag value={i.manual_decision} /></td>
                      <td className={`${td} font-mono`}>{score(i.anomaly_score)}</td>
                      <td className={`${td} font-mono`}>{score(i.threshold)}</td>
                      <td className={`${td} font-mono`}>{ms(i.processing_time_ms)}</td>
                      <td className="max-w-56 px-3 py-2 text-xs text-muted-foreground">{i.notes || "—"}</td>
                      <td className={`${td} text-muted-foreground`}>{date(i.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Notice>{r.data.disclaimer || "Inspection results apply only to the submitted images. They do not certify the entire batch or product authenticity."}</Notice>
        </article>
      )}
    </div>
  );
}

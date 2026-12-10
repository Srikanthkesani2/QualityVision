import { Link, createFileRoute } from "@tanstack/react-router";
import { motion } from "motion/react";
import { useState, type ChangeEvent } from "react";
import { Check } from "lucide-react";
import { api, assetUrl, type Batch } from "@/lib/api";
import { useBatches, useMut } from "@/lib/queries";
import { DELIVERY_STAGES, key, nextStage, stageIndex } from "@/lib/rules";
import { date } from "@/lib/format";
import { pageHead } from "@/lib/head";
import { EmptyState, ErrorState, PageHeader, Rows } from "@/components/qv/kit";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/delivery")({
  head: pageHead("Delivery tracking", "Manual delivery stage tracking from dispatch to receipt."),
  component: Delivery,
});

function Timeline({ b }: { b: Batch }) {
  const idx = Math.max(stageIndex(b.delivery_status), 0);
  const next = nextStage(b.delivery_status);
  const [actual, setActual] = useState("");
  const m = useMut((s: string) => api.setBatchStatus(b.id, s, s === "received" ? Number(actual) : undefined), ["batches", "dashboard"], "Delivery status updated");
  const stamps = DELIVERY_STAGES.map((stage) => b.delivery_events.find((event) => key(event.stage) === stage.value)?.at);
  return (
    <article className="grid gap-6 border border-border bg-surface/60 p-5 lg:grid-cols-[260px_minmax(0,1fr)_auto] lg:items-center">
      <div className="min-w-0">
        <div className="font-mono text-primary">{b.batch_code}</div>
        <div className="mt-1 truncate font-display text-lg">{b.product_name}</div>
        <div className="text-xs text-muted-foreground">{b.supplier_name} · Expected {b.expected_quantity}</div>
        {b.actual_quantity !== null && <div className="text-sm">Received {b.actual_quantity} · Short {b.shortage} · Excess {b.excess}</div>}
        <a className="text-sm text-primary underline" href={assetUrl(b.qr_url) ?? ""} target="_blank" rel="noreferrer">Open printable QR label</a>
      </div>
      <ol className="relative grid grid-cols-3">
        <div className="absolute left-[16.6%] right-[16.6%] top-3 h-px bg-border" />
        <motion.div
          className="absolute left-[16.6%] top-3 h-px bg-primary shadow-[0_0_8px_var(--lime)]"
          initial={{ width: 0 }}
          animate={{ width: `${(idx / 2) * 66.8}%` }}
          transition={{ duration: 0.8, ease: "easeOut" }}
        />
        {DELIVERY_STAGES.map((s, i) => (
          <li key={s.value} className="relative flex flex-col items-center text-center">
            <span className={cn("z-10 flex h-6 w-6 items-center justify-center border bg-background", i <= idx ? "border-primary text-primary" : "border-border text-muted-foreground", i === idx && "glow-lime")}>
              {i < idx ? <Check className="h-3 w-3" /> : <span className="font-mono text-[0.6rem]">{i + 1}</span>}
            </span>
            <span className={cn("mt-2 text-xs", i <= idx ? "text-foreground" : "text-muted-foreground")}>{s.label}</span>
            <span className="label-mono mt-0.5 !text-[0.58rem]">{stamps[i] ? date(stamps[i]) : i === 1 && idx >= 1 ? "Manual update" : "—"}</span>
          </li>
        ))}
      </ol>
      <div className="lg:justify-self-end">
        {next ? (
          <form onSubmit={(event) => { event.preventDefault(); m.mutate(next.value); }}>
            {next.value === "received" && <label className="mb-2 block text-sm">Actual quantity
              <input className="ml-2 w-24 border border-input bg-background p-1" type="number" min={0} step={1} max={2147483647} required value={actual} onChange={(event) => setActual(event.target.value)} />
            </label>}
            <Button type="submit" variant="outline" className="rounded-none" disabled={m.isPending}>Mark {next.label.toLowerCase()}</Button>
          </form>
        ) : (
          <Button asChild variant="outline"><Link to="/inspect" search={{ batch: b.id, capture: "webcam" }}>Start live inspection</Link></Button>
        )}
        {m.isError && <ErrorState error={m.error} />}
      </div>
    </article>
  );
}

function Delivery() {
  const list = useBatches();
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<number | null>(null);
  const scan = useMut(api.decodeQR, [], "Batch QR recognized");
  const scanFile = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) scan.mutate(file, {onSuccess: (batch) => setSelected(batch.id)});
    event.target.value = "";
  };
  const term = search.trim().toLowerCase();
  const filtered = list.data?.filter((batch) =>
    (selected === null || selected === batch.id) &&
    (!term || batch.batch_code.toLowerCase().includes(term) || String(batch.id) === term)) ?? [];
  return (
    <div>
      <PageHeader index="04" title="Delivery tracking" lead="Dispatched → In transit → Received. Updates are manual and move forward one stage at a time." />
      <div className="mb-6 space-y-2">
        <label className="block">Batch ID lookup
          <input className="ml-2 border border-input bg-background p-1" placeholder="Batch code or ID"
            value={search} onChange={(event) => setSearch(event.target.value)} />
        </label>
        <label className="block">Find batch by QR image
          <input className="ml-2" type="file" accept="image/png,image/jpeg" disabled={scan.isPending} onChange={scanFile} />
        </label>
        <label className="block sm:hidden">Photograph QR label
          <input className="ml-2" type="file" accept="image/*" capture="environment" disabled={scan.isPending} onChange={scanFile} />
        </label>
        {scan.isError && <ErrorState error={scan.error} />}
        {selected !== null && <Button variant="outline" onClick={() => setSelected(null)}>Show all batches</Button>}
      </div>
      {list.isPending ? <Rows /> : list.isError ? <ErrorState error={list.error} retry={() => list.refetch()} /> : !filtered.length ? <EmptyState title="No matching batches" /> : (
        <div className="space-y-3">{filtered.map((b) => <Timeline key={b.id} b={b} />)}</div>
      )}
    </div>
  );
}

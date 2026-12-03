import { createFileRoute } from "@tanstack/react-router";
import { motion } from "motion/react";
import { Check } from "lucide-react";
import { api, type Batch } from "@/lib/api";
import { useBatches, useMut } from "@/lib/queries";
import { DELIVERY_STAGES, nextStage, stageIndex } from "@/lib/rules";
import { date } from "@/lib/format";
import { pageHead } from "@/lib/head";
import { EmptyState, ErrorState, Notice, PageHeader, Rows } from "@/components/qv/kit";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/delivery")({
  head: pageHead("Delivery tracking", "Manual delivery stage tracking from dispatch to receipt."),
  component: Delivery,
});

function Timeline({ b }: { b: Batch }) {
  const idx = Math.max(stageIndex(b.delivery_status), 0);
  const next = nextStage(b.delivery_status);
  const m = useMut((s: string) => api.setBatchStatus(b.id, s), ["batches", "dashboard"], "Delivery status updated");
  const stamps = [b.dispatched_at, null, b.received_at];
  return (
    <article className="grid gap-6 border border-border bg-surface/60 p-5 lg:grid-cols-[260px_minmax(0,1fr)_auto] lg:items-center">
      <div className="min-w-0">
        <div className="font-mono text-primary">{b.batch_code}</div>
        <div className="mt-1 truncate font-display text-lg">{b.product_name}</div>
        <div className="text-xs text-muted-foreground">{b.supplier_name} · Qty {b.quantity}</div>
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
          <Button variant="outline" className="rounded-none" disabled={m.isPending} onClick={() => m.mutate(next.value)}>Mark {next.label.toLowerCase()} →</Button>
        ) : (
          <span className="label-mono !text-primary">Delivery complete</span>
        )}
      </div>
    </article>
  );
}

function Delivery() {
  const list = useBatches();
  return (
    <div>
      <PageHeader index="04" title="Delivery tracking" lead="Dispatched → In transit → Received. Updates are manual and move forward one stage at a time." />
      <div className="mb-6"><Notice tone="cyan">No GPS, maps or arrival estimates are used. Timestamps come from manual status updates recorded by the backend.</Notice></div>
      {list.isPending ? <Rows /> : list.isError ? <ErrorState error={list.error} retry={() => list.refetch()} /> : !list.data?.length ? <EmptyState title="No batches to track" /> : (
        <div className="space-y-3">{list.data.map((b) => <Timeline key={b.id} b={b} />)}</div>
      )}
    </div>
  );
}

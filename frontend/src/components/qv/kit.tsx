import { motion } from "motion/react";
import { AlertTriangle, Inbox, PlugZap, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";
import { ApiError, API_BASE } from "@/lib/api";
import { cn } from "@/lib/utils";
import { isFlagged, key } from "@/lib/rules";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

export function PageHeader({ index, title, lead, actions }: { index: string; title: string; lead?: string; actions?: ReactNode }) {
  return (
    <header className="mb-8 grid gap-4 border-b border-border pb-6 md:grid-cols-[minmax(0,1fr)_auto] md:items-end">
      <div className="min-w-0">
        <div className="label-mono mb-3 flex items-center gap-2">
          <span className="text-primary">{index}</span>
          <span className="h-px w-8 bg-border" />
          <span>QualityVision</span>
        </div>
        <h1 className="text-4xl font-medium md:text-5xl">{title}</h1>
        {lead && <p className="mt-3 max-w-2xl text-sm text-muted-foreground">{lead}</p>}
      </div>
      {actions && <div className="no-print flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Panel({ title, meta, className, children }: { title?: string; meta?: ReactNode; className?: string; children: ReactNode }) {
  return (
    <section className={cn("relative border border-border bg-surface/70", className)}>
      <span className="pointer-events-none absolute -left-px -top-px h-2 w-2 border-l border-t border-primary" />
      <span className="pointer-events-none absolute -bottom-px -right-px h-2 w-2 border-b border-r border-primary" />
      {title && (
        <div className="flex items-center justify-between gap-3 border-b border-border px-4 py-3">
          <h2 className="label-mono !text-foreground">{title}</h2>
          {meta && <div className="label-mono">{meta}</div>}
        </div>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Stat({ label, value, hint, tone }: { label: string; value: string; hint?: string; tone?: "lime" | "cyan" | "signal" }) {
  return (
    <div className="border-l border-border px-4 py-3">
      <div className="label-mono">{label}</div>
      <div
        className={cn(
          "mt-2 font-display text-3xl font-medium tabular-nums",
          value === "N/A" && "text-muted-foreground",
          tone === "lime" && "text-primary",
          tone === "cyan" && "text-cyan",
          tone === "signal" && "text-signal",
        )}
      >
        {value}
      </div>
      {hint && <div className="mt-1 text-xs text-muted-foreground">{hint}</div>}
    </div>
  );
}

const toneCls = {
  lime: "border-primary/40 text-primary bg-primary/5",
  cyan: "border-cyan/40 text-cyan bg-cyan/5",
  signal: "border-signal/40 text-signal bg-signal/5",
  amber: "border-amber/40 text-amber bg-amber/5",
  muted: "border-border text-muted-foreground",
};
export function Tag({ tone = "muted", children }: { tone?: keyof typeof toneCls; children: ReactNode }) {
  return (
    <span className={cn("inline-flex items-center gap-1.5 border px-2 py-0.5 font-mono text-[0.68rem] uppercase tracking-wider whitespace-nowrap", toneCls[tone])}>
      <span className="h-1 w-1 rounded-full bg-current" />
      {children}
    </span>
  );
}
export function AiTag({ status }: { status: string | null | undefined }) {
  if (!status) return <Tag>N/A</Tag>;
  return isFlagged(status) ? <Tag tone="amber">Needs review</Tag> : <Tag tone="cyan">Looks normal</Tag>;
}
export function DecisionTag({ value }: { value: string | null | undefined }) {
  const k = key(value);
  if (k === "accepted") return <Tag tone="lime">Accepted</Tag>;
  if (k === "rejected") return <Tag tone="signal">Rejected</Tag>;
  return <Tag>Pending</Tag>;
}
export function DeliveryTag({ value }: { value: string }) {
  const k = key(value);
  if (k === "received") return <Tag tone="lime">Received</Tag>;
  if (k === "in_transit") return <Tag tone="cyan">In transit</Tag>;
  return <Tag tone="amber">Dispatched</Tag>;
}

export function EmptyState({ title, body, action }: { title: string; body?: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 border border-dashed border-border px-6 py-14 text-center">
      <Inbox className="h-6 w-6 text-muted-foreground" aria-hidden />
      <div className="font-display text-lg">{title}</div>
      {body && <p className="max-w-sm text-sm text-muted-foreground">{body}</p>}
      {action}
    </div>
  );
}

export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  const off = error instanceof ApiError && error.disconnected;
  const Icon = off ? PlugZap : AlertTriangle;
  return (
    <div className="flex flex-col items-start gap-3 border border-signal/30 bg-signal/5 p-6" role="alert">
      <div className="flex items-center gap-2 text-signal">
        <Icon className="h-4 w-4" aria-hidden />
        <span className="label-mono !text-signal">{off ? "Backend disconnected" : "Request failed"}</span>
      </div>
      <p className="text-sm text-muted-foreground">
        {off
          ? `The local Flask backend at ${API_BASE} is not reachable. Start it, then retry. No data is shown rather than invented data.`
          : error instanceof Error
            ? error.message
            : "Unexpected error"}
      </p>
      {retry && (
        <Button size="sm" variant="outline" onClick={retry}>
          <RefreshCw className="h-3.5 w-3.5" /> Retry
        </Button>
      )}
    </div>
  );
}

export function Rows({ n = 5 }: { n?: number }) {
  return (
    <div className="space-y-2">
      {Array.from({ length: n }, (_, i) => (
        <Skeleton key={i} className="h-10 w-full rounded-none" />
      ))}
    </div>
  );
}

export function Reveal({ children, i = 0, className }: { children: ReactNode; i?: number; className?: string }) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay: i * 0.06, ease: [0.2, 0.7, 0.2, 1] }}
    >
      {children}
    </motion.div>
  );
}

export function Notice({ children, tone = "amber" }: { children: ReactNode; tone?: "amber" | "cyan" }) {
  return (
    <div className={cn("flex gap-3 border-l-2 px-4 py-3 text-sm", tone === "amber" ? "border-amber bg-amber/5" : "border-cyan bg-cyan/5")}>
      <AlertTriangle className={cn("mt-0.5 h-4 w-4 shrink-0", tone === "amber" ? "text-amber" : "text-cyan")} aria-hidden />
      <div className="text-muted-foreground">{children}</div>
    </div>
  );
}

export const tableWrap = "overflow-x-auto border border-border";
export const th = "label-mono whitespace-nowrap px-3 py-2 text-left font-normal";
export const td = "whitespace-nowrap px-3 py-2.5 text-sm";
export const trow = "border-t border-border transition-colors hover:bg-accent/40";

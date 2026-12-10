import { createFileRoute, Link } from "@tanstack/react-router";
import { lazy, Suspense, useEffect, useState, type MouseEvent } from "react";
import { motion, animate, useMotionValue, useTransform } from "motion/react";
import { ArrowUpRight, ScanSearch } from "lucide-react";
import { useDashboard } from "@/lib/queries";
import { usePrefs } from "@/lib/prefs";
import { date, ms, num, pairs, pct, score } from "@/lib/format";
import { AiTag, DecisionTag, ErrorState, Panel, Reveal, Rows, EmptyState, tableWrap, td, th, trow } from "@/components/qv/kit";
import { Columns, DistBars, Trend } from "@/components/qv/charts";
import { Fallback } from "@/components/qv/Bottle3D";
import { Button } from "@/components/ui/button";

const Bottle3D = lazy(() => import("@/components/qv/Bottle3D"));

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Overview — QualityVision" },
      { name: "description", content: "Quality intelligence command center: suppliers, batches, AI inspections and trends." },
      { property: "og:title", content: "Overview — QualityVision" },
      { property: "og:description", content: "Quality intelligence command center for local AI inspection." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  component: Overview,
});

function Counter({ value }: { value: string }) {
  const n = Number(value.replace(/[^0-9.]/g, ""));
  const suffix = value.replace(/[0-9.,]/g, "");
  const mv = useMotionValue(0);
  const out = useTransform(mv, (v) => (Number.isInteger(n) ? Math.round(v).toLocaleString() : v.toFixed(1)) + suffix);
  useEffect(() => {
    if (!Number.isFinite(n)) return;
    const c = animate(mv, n, { duration: 0.9, ease: "easeOut" });
    return () => c.stop();
  }, [n, mv]);
  if (value === "N/A" || !Number.isFinite(n)) return <span className="text-muted-foreground">N/A</span>;
  return <motion.span>{out}</motion.span>;
}

function Hero() {
  const prefs = usePrefs();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const [spot, setSpot] = useState({ x: 70, y: 40 });
  const onMove = (e: MouseEvent<HTMLElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    setSpot({ x: ((e.clientX - r.left) / r.width) * 100, y: ((e.clientY - r.top) / r.height) * 100 });
  };
  return (
    <section
      onMouseMove={onMove}
      className="relative -mx-4 -mt-8 mb-10 grid min-h-[560px] overflow-hidden border-b border-border md:-mx-8 lg:grid-cols-[1.1fr_1fr]"
      style={{ background: `radial-gradient(600px circle at ${spot.x}% ${spot.y}%, color-mix(in oklab, var(--cyan) 9%, transparent), transparent 60%)` }}
    >
      <div className="tech-grid pointer-events-none absolute inset-0 opacity-40 [mask-image:linear-gradient(to_bottom,black,transparent)]" />
      <div className="pointer-events-none absolute inset-x-0 top-0 h-[9%] bg-linear-to-b from-transparent to-cyan/10 qv-scanline" />
      <div className="relative z-10 flex flex-col justify-between px-4 py-10 md:px-8 lg:py-14">
        <div className="label-mono flex flex-wrap gap-x-6 gap-y-1">
          <span><span className="text-primary">●</span> Optical QC lab</span>
          <span>PatchCore / ResNet-18</span>
          <span>Local CPU inference</span>
        </div>
        <div className="my-10">
          <motion.h1
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, ease: [0.2, 0.7, 0.2, 1] }}
            className="font-display text-[clamp(3rem,7vw,6.5rem)] font-medium leading-[0.9]"
          >
            Quality
            <br />
            <span className="text-primary">Intelligence</span>
            <span className="text-cyan">.</span>
          </motion.h1>
          <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.25 }} className="mt-6 max-w-md text-muted-foreground">
            Register suppliers, trace batches from dispatch to receipt, and run real anomaly detection on product images — with every decision reviewed by a person.
          </motion.p>
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.4 }} className="mt-8 flex flex-wrap gap-3">
            <Button asChild size="lg" className="rounded-none">
              <Link to="/inspect"><ScanSearch className="h-4 w-4" /> Start inspection</Link>
            </Button>
            <Button asChild size="lg" variant="outline" className="rounded-none">
              <Link to="/batches" search={{ new: 1 }}>Register batch <ArrowUpRight className="h-4 w-4" /></Link>
            </Button>
          </motion.div>
        </div>
        <div className="label-mono">Fig. 01 — Procedural visualization. Not a reconstruction of inspected images; no regions shown are AI detections.</div>
      </div>
      <div className="relative h-[420px] lg:h-auto">
        <div className="label-mono absolute left-4 top-6 z-10 space-y-1">
          <div>Specimen · Bottle</div>
          <div className="!text-cyan">Lathe · 72 seg</div>
        </div>
        <div className="label-mono absolute right-4 top-6 z-10 text-right">Drag to rotate<br />Scroll to zoom</div>
        {mounted && prefs.show3D ? (
          <Suspense fallback={<Fallback />}>
            <Bottle3D reduceMotion={prefs.reduceMotion} />
          </Suspense>
        ) : (
          <Fallback />
        )}
      </div>
    </section>
  );
}

function Overview() {
  const q = useDashboard();
  const d = q.data;
  const stats: [string, string][] = d
    ? [
        ["Total suppliers", num(d.total_suppliers)],
        ["Active suppliers", num(d.active_suppliers)],
        ["Total batches", num(d.total_batches)],
        ["Inspections", num(d.total_inspections)],
        ["AI-flagged observations", pct(d.anomaly_rate)],
        ["Acceptance among reviewed observations", pct(d.acceptance_rate)],
        ["Avg processing", ms(d.average_processing_time_ms)],
      ]
    : [];
  return (
    <>
      <Hero />
      {q.isPending ? (
        <Rows n={6} />
      ) : q.isError ? (
        <ErrorState error={q.error} retry={() => q.refetch()} />
      ) : (
        d && (
          <div className="space-y-6">
            <Reveal className="grid grid-cols-2 border-y border-border sm:grid-cols-4 xl:grid-cols-7">
              {stats.map(([k, v], i) => (
                <div key={k} className="border-l border-border px-4 py-5 first:border-l-0">
                  <div className="label-mono">{String(i + 1).padStart(2, "0")} · {k}</div>
                  <div className="mt-3 font-display text-3xl tabular-nums"><Counter value={v} /></div>
                </div>
              ))}
            </Reveal>
            <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
              <Reveal i={1}><Panel title="Inspection activity" meta="per day"><Trend data={d.inspection_trend ?? []} /></Panel></Reveal>
              <Reveal i={2}><Panel title="AI results"><DistBars data={pairs(d.ai_results)} /></Panel></Reveal>
            </div>
            <div className="grid gap-6 lg:grid-cols-2">
              <Reveal i={3}><Panel title="Delivery distribution"><Columns data={pairs(d.delivery_status)} /></Panel></Reveal>
              <Reveal i={4}><Panel title="Manual decisions"><Columns data={pairs(d.manual_decisions)} /></Panel></Reveal>
            </div>
            <Reveal i={5}>
              <Panel title="Recent inspections" meta={<Link to="/history" className="hover:text-primary">View all →</Link>}>
                {!d.recent_inspections?.length ? (
                  <EmptyState title="No inspections yet" body="Run the first inspection from the AI laboratory." />
                ) : (
                  <div className={tableWrap}>
                    <table className="w-full">
                      <thead><tr>{["Code", "Batch", "Product", "AI", "Decision", "Score", "Date"].map((h) => <th key={h} className={th}>{h}</th>)}</tr></thead>
                      <tbody>
                        {d.recent_inspections.map((i) => (
                          <tr key={i.id} className={trow}>
                            <td className={`${td} font-mono`}>{i.inspection_code}</td>
                            <td className={`${td} font-mono`}>{i.batch_code}</td>
                            <td className={td}>{i.product_name}</td>
                            <td className={td}><AiTag status={i.ai_status} /></td>
                            <td className={td}><DecisionTag value={i.manual_decision} /></td>
                            <td className={`${td} font-mono`}>{score(i.anomaly_score)}</td>
                            <td className={`${td} text-muted-foreground`}>{date(i.created_at)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Panel>
            </Reveal>
          </div>
        )
      )}
    </>
  );
}

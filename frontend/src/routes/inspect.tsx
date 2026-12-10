import { WebcamInspection } from "@/components/qv/WebcamInspection";
import { GeneralInspection } from "@/components/qv/GeneralInspection";
import { InspectionStudio } from "@/components/qv/InspectionStudio";
import { createFileRoute } from "@tanstack/react-router";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState, type DragEvent } from "react";
import { ImagePlus, Loader2, ScanSearch, X } from "lucide-react";
import { api, ApiError, assetUrl, type Inspection, type InspectionMode, type Sample } from "@/lib/api";
import { useBatches, useMut, useSamples } from "@/lib/queries";
import { pageHead } from "@/lib/head";
import { DecisionForm, Metrics } from "@/components/qv/InspectionResult";
import { ImageCompare } from "@/components/qv/ImageCompare";
import { AiTag, ErrorState, Notice, Panel } from "@/components/qv/kit";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/inspect")({
  validateSearch: (s: Record<string, unknown>): { batch?: number; general?: number; capture?: "webcam" } => ({
    ...(Number(s["batch"]) > 0 ? { batch: Number(s["batch"]) } : {}),
    ...(Number(s["general"]) > 0 ? { general: Number(s["general"]) } : {}),
    ...(s["capture"] === "webcam" ? { capture: "webcam" as const } : {}),
  }),
  head: pageHead("Inspection Studio", "Inspect product images and recorded video with local models."),
  component: Lab,
});

const TYPES = ["image/png", "image/jpeg"];
const MAX_MB = 9;

function Lab() {
  const search = Route.useSearch();
  const batches = useBatches();
  const received = batches.data?.filter((b) => b.can_inspect) ?? [];
  const [engine, setEngine] = useState<"specialized" | "general">(search.general || search.capture ? "general" : "specialized");
  useEffect(() => {
    if (search.general) setEngine("general");
  }, [search.general]);
  const [mode, setMode] = useState<InspectionMode | "webcam">(search.capture ?? "single");
  const [batchId, setBatchId] = useState<number | null>(search.batch ?? null);
  const selectedBatch = received.find((b) => b.id === batchId);
  const category = selectedBatch?.product_category ?? null;
  const supported = ["bottle", "screw", "tile"].includes(category ?? "");
  const samples = useSamples(supported ? category : null);
  const [sampleCategory, setSampleCategory] = useState("all");
  const [samplePage, setSamplePage] = useState(0);
  const sampleRequest = useRef(0);
  const filteredSamples = (samples.data ?? []).filter(
    (s) => sampleCategory === "all" || s.category === sampleCategory
  );
  const pageSize = 12;
  const pageCount = Math.max(1, Math.ceil(filteredSamples.length / pageSize));
  const visibleSamples = filteredSamples.slice(
    samplePage * pageSize, (samplePage + 1) * pageSize
  );
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [drag, setDrag] = useState(false);
  const [fileErr, setFileErr] = useState<string | null>(null);
  const [result, setResult] = useState<Inspection | null>(null);
  const [loadingSample, setLoadingSample] = useState<string | number | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const run = useMut((v: { b: number; f: File }) => api.startSession(v.b, "single", [v.f]).then(async (session) => {
    const item = session.items[0];
    if (!item) throw new Error("Session returned no image");
    if (item.error) throw new Error(item.error);
    const completed = await api.advanceSession(session.id, item.id);
    const outcome = completed.items[0];
    if (!outcome?.result) throw new Error(outcome?.error ?? "Session is ready to resume");
    return outcome.result;
  }), ["inspections", "dashboard", "batches", "report"], "Inspection complete");

  useEffect(() => {
    if (!file) return setPreview(null);
    const u = URL.createObjectURL(file);
    setPreview(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);

  const accept = (f: File | undefined) => {
    if (run.isPending) return;
    sampleRequest.current += 1;
    setLoadingSample(null);
    setResult(null);
    run.reset();
    if (!f) return;
    if (!TYPES.includes(f.type)) return setFileErr("Only PNG and JPEG images are supported."), setFile(null);
    if (f.size > MAX_MB * 1024 * 1024) return setFileErr(`File exceeds ${MAX_MB} MB.`), setFile(null);
    setFileErr(null);
    setFile(f);
  };
  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDrag(false);
    accept(e.dataTransfer.files[0]);
  };
  const pickSample = async (s: Sample) => {
    const token = ++sampleRequest.current;
    setLoadingSample(s.id);
    try {
      const downloaded = await api.sampleFile(s);
      if (token === sampleRequest.current) accept(downloaded);
    } catch (e) {
      if (token === sampleRequest.current)
        setFileErr(e instanceof ApiError ? e.message : "Could not load sample");
    } finally {
      if (token === sampleRequest.current) setLoadingSample(null);
    }
  };
  const start = () => {
    if (!file || !selectedBatch || batchId === null || run.isPending || loadingSample !== null) return;
    run.mutate({ b: batchId, f: file }, { onSuccess: (r) => setResult(r) });
  };
  const pending = run.isPending;

  return (
    <div className="relative">
      <div className="tech-grid pointer-events-none absolute -inset-x-4 -top-8 h-72 opacity-30 [mask-image:linear-gradient(to_bottom,black,transparent)]" />
      <header className="relative mb-8 grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px] lg:items-end">
        <div>
          <div className="label-mono mb-3"><span className="text-primary">05</span> · Inspection Studio</div>
          <h1 className="font-display text-5xl font-medium leading-[0.95] md:text-6xl">Inspect.<br /><span className="text-cyan">Measure.</span> Decide.</h1>
        </div>
        <Notice>
          {engine === "general" ? "Experimental model scores require independent real-world validation. Review the visible evidence before making a quality decision." : selectedBatch
            ? <>Selected product: <strong className="text-foreground">{selectedBatch.product_name}</strong>. {supported ? `Use ${category} images captured under conditions comparable to the model’s reference data.` : "Use the registered product model and its capture guidelines."} Use General for unfamiliar products, mixed scenes, or cardboard boxes. A uniformly red PatchCore response can indicate a capture mismatch. A heatmap does not verify a defect.</>
            : "Select a received batch to use its product-specific PatchCore model. Bottle, Screw and Tile can use separate local models. Human review is required."}
        </Notice>
      </header>
      <label className="mb-4 block max-w-sm text-sm">Inspection engine
        <select className="mt-1 h-10 w-full border border-input bg-background px-3"
          value={engine} disabled={pending}
          onChange={(event) => setEngine(event.target.value as "specialized" | "general")}>
          <option value="specialized">Specialized · PatchCore</option>
          <option value="general">General · Experimental WinCLIP</option>
        </select>
      </label>
      {engine === "general" ? <GeneralInspection key={search.general ?? "new"} initialBatch={search.batch} initialRun={search.general} initialMode={search.capture ?? "single"} /> : <>
      <div className="mb-6 grid gap-3 sm:grid-cols-2">
        <label className="text-sm">Received batch
          <select className="mt-1 h-10 w-full border border-input bg-background px-3" value={batchId ?? ""} disabled={pending} onChange={(e) => {
            sampleRequest.current += 1;
            setBatchId(e.target.value ? Number(e.target.value) : null);
            setFile(null); setResult(null); setFileErr(null); setLoadingSample(null);
            setSampleCategory("all"); setSamplePage(0); run.reset();
          }}>
            <option value="">{batches.isPending ? "Loading batches…" : "Select a received batch with a ready model"}</option>
            {received.map((b) => <option key={b.id} value={b.id}>{b.batch_code} — {b.product_name}</option>)}
          </select>
        </label>
        <label className="text-sm">Inspection mode
          <select className="mt-1 h-10 w-full border border-input bg-background px-3" value={mode} disabled={pending} onChange={(e) => setMode(e.target.value as InspectionMode | "webcam")}>
            <option value="single">Single image</option>
            <option value="bulk">Bulk images</option>
            <option value="group">Group photograph</option>
            <option value="video">Recorded video</option>
            <option value="webcam">Laptop webcam</option>
          </select>
        </label>
      </div>
      {batches.isError && <ErrorState error={batches.error} retry={() => batches.refetch()} />}
      {mode === "webcam" && <WebcamInspection key={batchId} engine="specialized" batchId={batchId}
        ready={Boolean(selectedBatch)} product={selectedBatch?.product_name} />}
      <InspectionStudio key={`${batchId}-${mode}`} batchId={batchId} ready={Boolean(selectedBatch)} mode={mode === "webcam" ? "single" : mode} />
      {mode === "single" && (

      <div className="relative grid gap-6 lg:grid-cols-[320px_minmax(0,1fr)] 2xl:grid-cols-[340px_minmax(0,1fr)_380px]">
        {/* Column 1: setup */}
        <div className="space-y-6">
          <Panel title="02 · Sample gallery" meta={samples.data ? `${samples.data.length}` : undefined}>
            {!selectedBatch ? <p className="text-xs text-muted-foreground">Select a batch to load its product samples.</p> : !supported ? <p className="text-xs text-muted-foreground">No benchmark gallery for this product. Upload your own image.</p> : samples.isPending ? <p className="label-mono">Loading…</p> : samples.isError ? <p className="text-xs text-muted-foreground">Product samples could not be loaded.</p> : !samples.data?.length ? <p className="text-xs text-muted-foreground">No local samples.</p> : (
              <div className="space-y-3">
                <select aria-label="Filter sample category"
                  className="h-9 w-full border border-input bg-background px-2 text-xs"
                  value={sampleCategory}
                  onChange={(e) => {
                    setSampleCategory(e.target.value);
                    setSamplePage(0);
                  }}>
                  <option value="all">All categories</option>
                  {[...new Set(samples.data.map((s) => s.category))].map((c) =>
                    <option key={c} value={c}>{c.replace(/_/g, " ")}</option>
                  )}
                </select>
                <div className="grid grid-cols-3 gap-2">
                {visibleSamples.map((s) => (
                  <button key={s.id} onClick={() => pickSample(s)} disabled={pending} className="group relative aspect-square overflow-hidden border border-border hover:border-primary" title={`${s.category} · ${s.label}`}>
                    <img src={assetUrl(s.image_url) ?? ""} alt={`${s.category} ${s.label}`} className="h-full w-full object-cover opacity-80 group-hover:opacity-100" loading="lazy" />
                    <span className="absolute inset-x-0 bottom-0 truncate bg-background/85 px-1 font-mono text-[0.55rem] uppercase">{s.label}</span>
                    {loadingSample === s.id && <Loader2 className="absolute inset-0 m-auto h-4 w-4 animate-spin" />}
                  </button>
                ))}
                </div>
                <div className="flex items-center justify-between gap-2">
                  <Button size="sm" variant="outline"
                    disabled={samplePage === 0}
                    onClick={() => setSamplePage((p) => p - 1)}>
                    Prev
                  </Button>
                  <span className="label-mono">{samplePage + 1}/{pageCount}</span>
                  <Button size="sm" variant="outline"
                    disabled={samplePage + 1 >= pageCount}
                    onClick={() => setSamplePage((p) => p + 1)}>
                    Next
                  </Button>
                </div>
                <p className="text-xs text-muted-foreground">
                  {filteredSamples.length} available samples
                </p>
              </div>
            )}
          </Panel>
        </div>

        {/* Column 2: stage */}
        <Panel title="03 · Specimen" meta={file ? `${file.name} · ${(file.size / 1024).toFixed(0)} KB` : "awaiting image"}>
          {result ? (
            <motion.div initial={{ opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.5 }}>
              <ImageCompare original={result.original_image_url} heatmap={result.heatmap_image_url} />
            </motion.div>
          ) : (
            <div
              onDragOver={(e) => (e.preventDefault(), setDrag(true))}
              onDragLeave={() => setDrag(false)}
              onDrop={onDrop}
              className={cn("relative flex aspect-square items-center justify-center overflow-hidden border border-dashed transition-colors", drag ? "border-primary bg-primary/5" : "border-border")}
            >
              {preview ? (
                <img src={preview} alt="Selected specimen preview" className="h-full w-full object-contain" />
              ) : (
                <button onClick={() => input.current?.click()} className="flex flex-col items-center gap-3 p-8 text-center">
                  <ImagePlus className={cn("h-8 w-8", drag ? "text-primary" : "text-muted-foreground")} />
                  <span className="font-display text-lg">Drop a PNG or JPEG</span>
                  <span className="label-mono">or click to browse</span>
                </button>
              )}
              {preview && !pending && (
                <button onClick={() => (setFile(null), setResult(null))} className="absolute right-2 top-2 border border-border bg-background/80 p-1.5" aria-label="Remove image"><X className="h-3.5 w-3.5" /></button>
              )}
              <AnimatePresence>
                {pending && (
                  <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="absolute inset-0 bg-background/30">
                    <div className="tech-grid absolute inset-0 opacity-50" />
                    <div className="qv-sweep absolute inset-x-0 h-0.5 bg-primary shadow-[0_0_24px_6px_var(--lime)]" />
                    <div className="label-mono absolute bottom-3 left-3 !text-primary">Running PatchCore inference…</div>
                    {["left-2 top-2 border-l border-t", "right-2 top-2 border-r border-t", "left-2 bottom-2 border-l border-b", "right-2 bottom-2 border-r border-b"].map((c) => (
                      <span key={c} className={`absolute h-6 w-6 border-cyan ${c}`} />
                    ))}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )}
          <input ref={input} type="file" accept="image/png,image/jpeg" className="hidden" onChange={(e) => (accept(e.target.files?.[0]), (e.target.value = ""))} />
          {fileErr && <p className="mt-2 text-sm text-signal" role="alert">{fileErr}</p>}
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button size="lg" className="rounded-none" onClick={start} disabled={!file || !selectedBatch || pending || loadingSample !== null}>
              {pending ? <Loader2 className="h-4 w-4 animate-spin" /> : <ScanSearch className="h-4 w-4" />} {pending ? "Inspecting…" : "Run inspection"}
            </Button>
            {result && <Button variant="outline" className="rounded-none" onClick={() => (setResult(null), setFile(null))}>New specimen</Button>}
            {batchId === null && <span className="label-mono">Select a batch first</span>}
          </div>
          {run.isError && <div className="mt-4"><ErrorState error={run.error} /></div>}
        </Panel>

        {/* Column 3: readout */}
        <Panel title="04 · Readout" meta={result?.inspection_code} className="lg:col-span-2 2xl:col-span-1">
          {result ? (
            <motion.div initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.45 }} className="space-y-6">
              <div className="flex items-center justify-between">
                <span className="font-display text-2xl">{result.ai_status ? <AiTag status={result.ai_status} /> : "N/A"}</span>
              </div>
              <Metrics i={result} />
              <DecisionForm i={result} />
            </motion.div>
          ) : (
            <div className="space-y-3 py-6">
              {["Anomaly score", "Threshold", "AI status", "Model version", "Processing time"].map((k) => (
                <div key={k} className="flex justify-between border-b border-dashed border-border pb-2">
                  <span className="label-mono">{k}</span><span className="font-mono text-xs text-muted-foreground">—</span>
                </div>
              ))}
              <p className="pt-2 text-xs text-muted-foreground">Results appear only after the backend returns a real inspection.</p>
            </div>
          )}
        </Panel>
      </div>
      )}
      </>}
    </div>
  );
}

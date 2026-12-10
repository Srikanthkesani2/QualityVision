import { WebcamInspection } from "./WebcamInspection";
import { EvidenceTimeline } from "./EvidenceTimeline";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, assetUrl, type InspectionMode } from "@/lib/api";
import { processingGeneral, type GeneralObservation } from "@/lib/general-api";
import { useBatches } from "@/lib/queries";
import { Button } from "@/components/ui/button";
import { ErrorState, Notice, Panel } from "@/components/qv/kit";

const selectClass = "mt-1 block w-full border border-input bg-background p-2 text-sm";

function Review({ item, run }: { item: GeneralObservation; run: number }) {
  const [decision, setDecision] = useState(item.manual_decision);
  const [notes, setNotes] = useState(item.notes ?? "");
  const cache = useQueryClient();
  const save = useMutation({
    mutationFn: () => api.reviewGeneral(run, item.id, decision, notes),
    onSuccess: () => {
      void cache.invalidateQueries({ queryKey: ["general-session", run] });
      void cache.invalidateQueries({ queryKey: ["batch-quality"] });
      void cache.invalidateQueries({ queryKey: ["supplier-quality"] });
      void cache.invalidateQueries({ queryKey: ["general-history"] });
    },
  });
  return (
    <form
      className="space-y-2"
      onSubmit={(event) => {
        event.preventDefault();
        save.mutate();
      }}
    >
      <label className="block">
        Human review
        <select
          className={selectClass}
          value={decision}
          onChange={(event) => setDecision(event.target.value as typeof decision)}
        >
          <option value="Pending">Pending</option>
          <option value="Accepted">Accepted</option>
          <option value="Rejected">Confirmed defect</option>
        </select>
      </label>
      <label className="block">
        Review evidence
        <textarea
          className={selectClass}
          maxLength={2000}
          required={decision !== "Pending"}
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
        />
      </label>
      <Button size="sm" type="submit" disabled={save.isPending}>
        Save human review
      </Button>
      {save.isSuccess && <p role="status">Review saved</p>}
      {save.error && <ErrorState error={save.error} />}
    </form>
  );
}

function Observation({ item, run }: { item: GeneralObservation; run: number }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <details
      className="border border-border p-3"
      onToggle={(event) => setExpanded(event.currentTarget.open)}
    >
      <summary>
        #{item.id} {item.label} · {item.triage?.replaceAll("_", " ") ?? "Queued"}
      </summary>
      {expanded && (
        <div className="mt-2 space-y-3 text-sm">
          <dl className="grid gap-2 sm:grid-cols-2">
            <div>
              <dt>Region source</dt>
              <dd>{item.region_type.replaceAll("_", " ")}</dd>
            </div>
            <div>
              <dt>WinCLIP raw score</dt>
              <dd>{item.raw_anomaly_score?.toFixed(4) ?? "Unavailable"}</dd>
            </div>
            {item.detector_confidence !== null && (
              <div>
                <dt>Object detection confidence</dt>
                <dd>{item.detector_confidence.toFixed(3)}</dd>
              </div>
            )}
            {item.inference_ms !== null && (
              <div>
                <dt>Inference time</dt>
                <dd>{Math.round(item.inference_ms)} ms</dd>
              </div>
            )}
          </dl>
          {item.error && <p role="alert">{item.error}</p>}
          {item.model_version && (
            <p className="break-all text-muted-foreground">{item.model_version} · uncalibrated</p>
          )}
          <div className="grid max-w-lg gap-3 sm:grid-cols-2">
            {item.crop_url && (
              <figure>
                <img loading="lazy" alt={`Crop of ${item.label}`} src={assetUrl(item.crop_url)!} />
                <figcaption>Region crop</figcaption>
              </figure>
            )}
            {item.heatmap_url && (
              <figure>
                <img
                  loading="lazy"
                  alt={`WinCLIP response map for observation ${item.id}`}
                  src={assetUrl(item.heatmap_url)!}
                />
                <figcaption>Uncalibrated response map</figcaption>
              </figure>
            )}
          </div>
          {item.triage && <Review item={item} run={run} />}
        </div>
      )}
    </details>
  );
}

export function GeneralInspection({
  initialBatch,
  initialRun,
  initialMode = "single",
}: {
  initialBatch: number | undefined;
  initialRun: number | undefined;
  initialMode?: InspectionMode | "webcam";
}) {
  const [batchId, setBatchId] = useState<number | null>(initialBatch ?? null);
  const [mode, setMode] = useState<InspectionMode | "webcam">(initialMode);
  const [prompt, setPrompt] = useState("");
  const [grid, setGrid] = useState(false);
  const [selected, setSelected] = useState<number | null>(initialRun ?? null);
  const batches = useBatches();
  const cache = useQueryClient();
  const history = useQuery({
    queryKey: ["general-history"],
    queryFn: () => api.generalHistory(),
    refetchInterval: (query) => (query.state.data?.some(processingGeneral) ? 3000 : false),
  });
  const session = useQuery({
    queryKey: ["general-session", selected],
    queryFn: () => api.generalSession(selected!),
    enabled: selected !== null,
    refetchInterval: (query) => (processingGeneral(query.state.data) ? 1500 : false),
  });
  const start = useMutation({
    mutationFn: api.startGeneralSession,
    onSuccess: (run) => {
      cache.setQueryData(["general-session", run.id], run);
      setSelected(run.id);
      void cache.invalidateQueries({ queryKey: ["general-history"] });
    },
  });
  const control = useMutation({
    mutationFn: ({ id, action }: { id: number; action: "cancel" | "resume" }) =>
      api.controlGeneralSession(id, action),
    onSuccess: (run) => {
      cache.setQueryData(["general-session", run.id], run);
      void cache.invalidateQueries({ queryKey: ["general-history"] });
    },
  });
  const run = session.data;
  const localizes = mode === "group" || mode === "video";

  return (
    <Panel title="General inspection">
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          if (mode === "webcam") return;
          const body = new FormData(event.currentTarget);
          body.set("inspection_mode", "general");
          for (const field of ["files", "references"]) {
            const files = body
              .getAll(field)
              .filter((value) => value instanceof File && value.size > 0);
            body.delete(field);
            for (const file of files) body.append(field, file);
          }
          start.mutate(body);
        }}
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <label>
            Mode
            <select
              name="mode"
              className={selectClass}
              value={mode}
              onChange={(event) => {
                setMode(event.target.value as InspectionMode | "webcam");
                setGrid(false);
              }}
            >
              <option value="single">Single image</option>
              <option value="bulk">Bulk images</option>
              <option value="group">Group photograph</option>
              <option value="video">Recorded video</option>
              <option value="webcam">Laptop webcam</option>
            </select>
          </label>
          <label>
            Received batch (optional)
            <select
              name="batch_id"
              className={selectClass}
              value={batchId ?? ""}
              onChange={(event) => setBatchId(Number(event.target.value) || null)}
            >
              <option value="">Independent inspection</option>
              {batches.data
                ?.filter((batch) => batch.delivery_status === "Received")
                .map((batch) => (
                  <option key={batch.id} value={batch.id}>
                    {batch.batch_code} · {batch.product_name}
                  </option>
                ))}
            </select>
          </label>
          {mode !== "webcam" && (
            <>
              <label>
                Inspection media
                <input
                  key={mode}
                  name="files"
                  type="file"
                  required
                  className={selectClass}
                  multiple={mode === "bulk"}
                  accept={mode === "video" ? ".mp4,.mov,.avi,.webm" : "image/png,image/jpeg"}
                />
              </label>
              <label>
                Normal reference images (optional, 1–4)
                <input
                  name="references"
                  type="file"
                  className={selectClass}
                  accept="image/png,image/jpeg"
                  multiple
                />
              </label>
            </>
          )}
          <label>
            Object description (optional)
            <input
              name="object_description"
              value={prompt}
              onChange={(event) => setPrompt(event.target.value)}
              className={selectClass}
              maxLength={160}
              placeholder="e.g. bottle"
            />
          </label>
          {localizes && (
            <label>
              Object detector
              <select name="detector" className={selectClass}>
                <option value="ssdlite">SSDLite · COCO categories</option>
                <option value="grounding_dino">Grounding DINO Tiny · description required</option>
              </select>
            </label>
          )}
          {mode === "video" && (
            <label>
              Samples per second
              <input
                name="fps"
                className={selectClass}
                type="number"
                min={0.25}
                max={2}
                step="any"
                defaultValue={1}
              />
            </label>
          )}
        </div>
        {localizes && (
          <label className="block text-sm">
            <input
              type="checkbox"
              name="layout"
              value="grid"
              checked={grid}
              onChange={(event) => setGrid(event.target.checked)}
            />{" "}
            Manually inspect fixed grid slots
          </label>
        )}
        {mode === "group" && (
          <p className="text-sm text-muted-foreground">
            Use sharp images with visible, separated objects. Boxes locate candidate objects.
            Response maps do not verify cracks or dents. If no object is supported, use a deliberate
            grid with one visible item per slot.
          </p>
        )}
        {grid && (
          <div className="grid max-w-xs grid-cols-2 gap-3">
            <label>
              Rows{" "}
              <input
                name="rows"
                className={selectClass}
                type="number"
                min={1}
                max={4}
                defaultValue={1}
                required
              />
            </label>
            <label>
              Columns{" "}
              <input
                name="columns"
                className={selectClass}
                type="number"
                min={1}
                max={4}
                defaultValue={2}
                required
              />
            </label>
          </div>
        )}
        {mode === "video" && (
          <p className="text-sm text-muted-foreground">
            Up to 20 seconds, 1080p, 32 MiB per request, and 20 sampled frames. Counts represent
            observations.
          </p>
        )}
        {batches.isError && <ErrorState error={batches.error} />}
        {start.error && <ErrorState error={start.error} />}
        {mode !== "webcam" && (
          <Button type="submit" disabled={start.isPending}>
            {start.isPending ? "Uploading…" : "Start general inspection"}
          </Button>
        )}
      </form>
      {mode === "webcam" && (
        <div className="mt-4">
          <WebcamInspection
            key={batchId}
            engine="general"
            batchId={batchId}
            ready={
              batchId === null ||
              Boolean(
                batches.data?.some(
                  (batch) => batch.id === batchId && batch.delivery_status === "Received",
                ),
              )
            }
            prompt={prompt}
          />
        </div>
      )}
      <label className="mt-5 block">
        General inspection history
        <select
          className={selectClass}
          value={selected ?? ""}
          onChange={(event) => setSelected(Number(event.target.value) || null)}
        >
          <option value="">Select a session</option>
          {run && !history.data?.some((entry) => entry.id === run.id) && (
            <option value={run.id}>
              #{run.id} · {run.mode} · {run.status}
            </option>
          )}
          {history.data?.map((entry) => (
            <option key={entry.id} value={entry.id}>
              #{entry.id} · {entry.mode} · {entry.status}
            </option>
          ))}
        </select>
      </label>
      {history.error && <ErrorState error={history.error} />}
      {session.error && <ErrorState error={session.error} />}
      {control.error && <ErrorState error={control.error} />}
      {run && (
        <div className="mt-4 space-y-4">
          <Notice>
            WinCLIP outputs are uncalibrated. Object detection confidence describes the identified
            region. Verify suspected damage manually.
          </Notice>
          <p role="status">
            #{run.id} · {run.status}
            {run.cancel_requested && processingGeneral(run) ? " · Stopping after current work" : ""}
            {" · "}
            {run.localized_frames}/{run.total_frames} frames prepared · {run.annotated_frames}{" "}
            annotated
          </p>
          <div className="flex flex-wrap gap-3 text-sm">
            <span>Detected {run.detected}</span>
            <span>Scored {run.successfully_inspected}</span>
            <span>Normal-looking {run.looks_normal}</span>
            <span>AI suspected damage {run.suspected_damage}</span>
            <span>Uncertain {run.uncertain}</span>
            <span>Unsupported {run.unsupported}</span>
            <span>Human confirmed defects {run.human_confirmed_defects}</span>
          </div>
          {run.error && <p role="alert">{run.error}</p>}
          <div className="flex flex-wrap items-center gap-3">
            {processingGeneral(run) && (
              <Button
                variant="outline"
                disabled={control.isPending || run.cancel_requested}
                onClick={() => control.mutate({ id: run.id, action: "cancel" })}
              >
                Cancel
              </Button>
            )}
            {(run.status === "cancelled" || run.status === "failed") && (
              <Button
                variant="outline"
                disabled={control.isPending}
                onClick={() => control.mutate({ id: run.id, action: "resume" })}
              >
                Resume
              </Button>
            )}
            <a
              className="text-sm text-primary underline"
              href={assetUrl(`/api/inspection-sessions/general/${run.id}/report.json`)!}
            >
              Download JSON report
            </a>
          </div>
          {run.source_video_url && (
            <a className="text-sm text-primary underline" href={assetUrl(run.source_video_url)!}>
              Download original video
            </a>
          )}
          {run.mode === "video" && (
            <EvidenceTimeline
              video={run.source_video_url}
              markers={run.frames.flatMap((frame) =>
                frame.timestamp_ms === null
                  ? []
                  : [
                      {
                        id: `general-frame-${frame.id}`,
                        timestamp: frame.timestamp_ms,
                        detail: frame.observations.some(
                          (item) => item.manual_decision === "Rejected",
                        )
                          ? "human-confirmed defect"
                          : frame.observations.some((item) => item.triage === "uncertain")
                            ? "uncertain"
                            : frame.error
                              ? "unsupported"
                              : "sampled",
                      },
                    ],
              )}
            />
          )}
          {run.frames.map((frame) => (
            <article
              id={`general-frame-${frame.id}`}
              key={frame.id}
              className="space-y-2 border border-border p-3"
            >
              <h3 className="font-medium">
                {frame.timestamp_ms === null
                  ? `Image ${frame.sequence + 1}`
                  : `Frame at ${(frame.timestamp_ms / 1000).toFixed(2)} s`}
              </h3>
              {frame.error && (
                <p className="text-sm" role="alert">
                  {frame.error}
                </p>
              )}
              {(frame.annotated_url || frame.original_url) && (
                <a
                  href={assetUrl(frame.source_url ?? frame.original_url)!}
                  target="_blank"
                  rel="noreferrer"
                >
                  <img
                    className="max-h-80 w-auto"
                    loading="lazy"
                    alt={frame.annotated_url ? "Annotated evidence" : "Original frame"}
                    src={assetUrl(frame.annotated_url ?? frame.original_url)!}
                  />
                </a>
              )}
              {frame.observations.map((item) => (
                <Observation key={item.id} item={item} run={run.id} />
              ))}
            </article>
          ))}
        </div>
      )}
    </Panel>
  );
}

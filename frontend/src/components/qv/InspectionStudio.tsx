import { EvidenceTimeline } from "./EvidenceTimeline";
import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type InspectionMode, type InspectionRun } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { ErrorState, Panel } from "@/components/qv/kit";
import { DecisionForm, Metrics } from "@/components/qv/InspectionResult";
import { ImageCompare } from "@/components/qv/ImageCompare";

export function InspectionStudio({
  batchId,
  mode,
  ready,
}: {
  batchId: number | null;
  mode: InspectionMode;
  ready: boolean;
}) {
  const [files, setFiles] = useState<File[]>([]);
  const [grid, setGrid] = useState(false);
  const [rows, setRows] = useState(1);
  const [columns, setColumns] = useState(2);
  const [run, setRun] = useState<InspectionRun>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error>();
  const mounted = useRef(true);
  const query = useQueryClient();
  const sessions = useQuery({
    queryKey: ["sessions", batchId],
    enabled: batchId !== null,
    queryFn: () => api.sessions(batchId!),
  });

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  async function execute(load: () => Promise<InspectionRun>, process: boolean) {
    setBusy(true);
    setError(undefined);
    try {
      let session = await load();
      if (mounted.current) setRun(session);
      while (process && !session.complete && mounted.current) {
        const item = session.items.find((candidate) => !candidate.error && !candidate.result);
        if (!item) break;
        const updated = await api.advanceSession(session.id, item.id);
        if (updated.failed + updated.succeeded <= session.failed + session.succeeded) {
          throw new Error("Processing paused. Reload the session to continue.");
        }
        session = updated;
        if (mounted.current) setRun(session);
      }
    } catch (e) {
      if (mounted.current) setError(e instanceof Error ? e : new Error(String(e)));
    } finally {
      if (mounted.current) setBusy(false);
      for (const key of ["inspections", "dashboard", "batches", "report", "sessions", "analytics"])
        void query.invalidateQueries({ queryKey: [key] });
    }
  }

  if (batchId === null) return null;

  return (
    <Panel title={mode === "single" ? "Saved sessions" : "Inspection session"} className="mb-6">
      {mode !== "single" && (
        <form
          className="space-y-3"
          onSubmit={(event) => {
            event.preventDefault();
            void execute(
              () =>
                api.startSession(
                  batchId,
                  mode,
                  files,
                  mode === "group" && grid ? [rows, columns] : undefined,
                ),
              true,
            );
          }}
        >
          <p className="text-sm text-muted-foreground">
            {mode === "bulk" &&
              "Use one product per image. Upload up to 20 PNG or JPEG files, 32 MiB total."}
            {mode === "group" &&
              "Use a plain contrasting background and leave space between products, or place one product in each equal grid slot."}
            {mode === "video" &&
              "Use a fixed camera and plain contrasting background. Maximum 30 seconds, 1080p, 32 MiB. Tracks are approximate and observations do not measure coverage."}
          </p>
          <input
            aria-label="Inspection media"
            type="file"
            required
            multiple={mode === "bulk"}
            disabled={busy}
            accept={mode === "video" ? ".mp4,.mov,.avi,.webm" : "image/png,image/jpeg"}
            onChange={(event) => setFiles(Array.from(event.target.files ?? []))}
          />
          {mode === "group" && (
            <div className="flex flex-wrap gap-3">
              <label>
                <input
                  type="checkbox"
                  checked={grid}
                  onChange={(event) => setGrid(event.target.checked)}
                />{" "}
                Fixed slots
              </label>
              {grid && (
                <>
                  <label>
                    Rows{" "}
                    <input
                      className="w-14 bg-background"
                      type="number"
                      min={1}
                      max={4}
                      required
                      value={rows}
                      onChange={(event) => setRows(event.target.valueAsNumber)}
                    />
                  </label>
                  <label>
                    Columns{" "}
                    <input
                      className="w-14 bg-background"
                      type="number"
                      min={1}
                      max={4}
                      required
                      value={columns}
                      onChange={(event) => setColumns(event.target.valueAsNumber)}
                    />
                  </label>
                </>
              )}
            </div>
          )}
          <Button
            type="submit"
            disabled={!ready || busy || files.length === 0 || files.length > 20}
          >
            Start session
          </Button>
        </form>
      )}
      {sessions.isError && <ErrorState error={sessions.error} retry={() => sessions.refetch()} />}
      <label className="mt-3 block text-sm">
        Open a saved session
        <select
          className="ml-2 max-w-full border border-input bg-background p-2"
          disabled={busy}
          value={run?.id ?? ""}
          onChange={(event) => {
            if (!event.target.value) setRun(undefined);
            else void execute(() => api.session(Number(event.target.value)), false);
          }}
        >
          <option value="">{sessions.isPending ? "Loading…" : "Select a session"}</option>
          {sessions.data?.map((session) => (
            <option key={session.id} value={session.id}>
              #{session.id} · {session.mode} · {session.succeeded + session.failed}/{session.total}
            </option>
          ))}
        </select>
      </label>
      {error && <ErrorState error={error} />}
      {run && (
        <div className="mt-4 space-y-3">
          <div role="status">
            Session #{run.id} · {run.succeeded} successful, {run.failed} failed of {run.total} ·{" "}
            {run.model_version}
          </div>
          <progress
            aria-label="Session processing progress"
            className="w-full"
            value={run.succeeded + run.failed}
            max={run.total}
          />
          {!run.complete && (
            <Button disabled={busy} onClick={() => void execute(() => api.session(run.id), true)}>
              {busy ? "Processing…" : "Resume session"}
            </Button>
          )}
          {run.mode === "video" && <EvidenceTimeline markers={run.items.flatMap((item) => item.timestamp_ms === null ? [] : [{
            id: `specialized-frame-${item.id}`, timestamp: item.timestamp_ms,
            detail: item.result?.manual_decision === "Rejected" ? "human-confirmed defect" :
              item.result?.ai_status === "Needs review" ? "AI flag" : item.error ? "failed" : "sampled",
          }])} />}
          {run.items.map((item) => (
            <details id={`specialized-frame-${item.id}`} key={item.id} className="border border-border p-3">
              <summary>
                {item.label} ·{" "}
                {item.result?.ai_status ?? (item.error ? "Failed" : "Awaiting processing")}
              </summary>
              {item.error && <p role="alert">{item.error}</p>}
              {item.result && (
                <div className="mt-4 grid gap-4 md:grid-cols-2">
                  <ImageCompare
                    original={item.result.original_image_url}
                    heatmap={item.result.heatmap_image_url}
                  />
                  <div>
                    <Metrics i={item.result} />
                    <DecisionForm i={item.result} />
                  </div>
                </div>
              )}
            </details>
          ))}
        </div>
      )}
    </Panel>
  );
}

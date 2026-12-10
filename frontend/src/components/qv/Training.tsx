import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useMut } from "@/lib/queries";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/qv/kit";

export function Training({ productId, active }: { productId: number; active: boolean }) {
  const [files, setFiles] = useState<File[]>([]);
  const query = useQueryClient();
  const state = useQuery({
    queryKey: ["training", productId],
    queryFn: () => api.training(productId),
    refetchInterval: (q) =>
      q.state.data?.compute_busy || q.state.data?.jobs.some((job) => job.status === "Running")
        ? 2000
        : false,
  });
  const upload = useMut(
    (values: File[]) => api.uploadReferences(productId, values),
    ["training"],
    "Reference upload processed",
  );
  const train = useMut(() => api.startTraining(productId), ["training"], "Local training started");
  const activate = useMut(
    (id: number) => api.activateModel(productId, id),
    ["training", "products", "batches"],
    "Model version activated",
  );
  const latest = state.data?.jobs[0];

  useEffect(() => {
    if (latest?.status === "Complete") {
      void query.invalidateQueries({ queryKey: ["products"] });
      void query.invalidateQueries({ queryKey: ["batches"] });
    }
  }, [latest?.id, latest?.status, query]);

  if (state.isError) return <ErrorState error={state.error} retry={() => state.refetch()} />;
  if (!state.data) return <p role="status">Loading training information…</p>;
  const data = state.data;
  const running = latest?.status === "Running" || data.compute_busy;

  return (
    <div className="mt-3 space-y-3 text-sm">
      <p>
        Upload 30–80 distinct normal images taken under the same capture conditions. The latest
        successful model version becomes active. A held-out normal split calibrates alerts.
      </p>
      {!data.weights_available && (
        <p role="status">
          The local ResNet-18 weights are missing. See the installation guide before starting
          training.
        </p>
      )}
      <form
        className="flex flex-wrap items-center gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          const form = event.currentTarget;
          upload.mutate(files, {
            onSuccess: () => {
              setFiles([]);
              form.reset();
            },
          });
        }}
      >
        <label>
          Normal reference images{" "}
          <input
            type="file"
            required
            multiple
            accept="image/png,image/jpeg"
            disabled={running}
            onChange={(event) => setFiles(Array.from(event.target.files ?? []))}
          />
        </label>
        <Button
          type="submit"
          variant="outline"
          disabled={running || upload.isPending || files.length === 0 || files.length > 20}
        >
          Upload references
        </Button>
      </form>
      {upload.data?.errors.map((entry, index) => (
        <p role="alert" key={index}>
          {entry.file} · {entry.error}
        </p>
      ))}
      {upload.isError && <ErrorState error={upload.error} />}
      <p>{data.reference_count} normal reference images stored</p>
      <Button
        disabled={
          !active ||
          running ||
          train.isPending ||
          !data.weights_available ||
          data.reference_count < 30
        }
        onClick={() => train.mutate(undefined)}
      >
        Train local version
      </Button>
      {train.isError && <ErrorState error={train.error} />}
      {data.jobs.map((job) => (
        <details key={job.id} open={job.id === latest?.id}>
          <summary>
            {job.version} · {job.status}
          </summary>
          <pre className="max-h-56 overflow-auto whitespace-pre-wrap border border-border p-2">
            {job.log || "Waiting for training output…"}
          </pre>
        </details>
      ))}
      {activate.isError && <ErrorState error={activate.error} />}
      {data.models.length > 0 && (
        <ul>
          {data.models.map((model) => (
            <li key={model.id} className="flex flex-wrap items-center gap-2">
              {model.version} · {model.status}
              {model.status !== "Ready" && (
                <Button
                  size="sm"
                  variant="outline"
                  disabled={running || activate.isPending}
                  onClick={() => activate.mutate(model.id)}
                >
                  Validate and activate
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

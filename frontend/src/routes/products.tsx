import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { api } from "@/lib/api";
import { useProducts, useMut } from "@/lib/queries";
import { PageHeader, Panel, ErrorState } from "@/components/qv/kit";
import { Training } from "@/components/qv/Training";
import { Button } from "@/components/ui/button";
export const Route = createFileRoute("/products")({ component: Products });
function Products() {
  const q = useProducts();
  const [training, setTraining] = useState<number | null>(null);
  const [f, setF] = useState({ sku: "", name: "", category: "" });
  const add = useMut(api.createProduct, ["products"], "Product registered");
  const update = useMut(
    (v: { id: number; status: string }) => api.updateProduct(v.id, { status: v.status }),
    ["products", "batches"],
    "Product updated",
  );
  return (
    <div>
      <PageHeader index="10" title="Products" lead="Manage the local product catalogue." />
      <Panel title="Register product">
        <form
          className="flex flex-wrap gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            add.mutate(f, { onSuccess: () => setF({ sku: "", name: "", category: "" }) });
          }}
        >
          {(["sku", "name", "category"] as const).map((k) => (
            <input
              key={k}
              required
              aria-label={k}
              placeholder={k}
              className="border bg-background p-2"
              value={f[k]}
              onChange={(e) => setF({ ...f, [k]: e.target.value })}
            />
          ))}
          <Button disabled={add.isPending}>Register</Button>
        </form>
      </Panel>
      {q.isError ? (
        <ErrorState error={q.error} />
      ) : (
        q.data?.map((p) => (
          <article key={p.id} className="my-3 border p-4">
            <strong>
              {p.name} · {p.sku}
            </strong>
            <p>
              {p.category} · {p.status} · {p.model_version ?? "No ready model"} · {p.batch_count}{" "}
              batches
            </p>
            <Button
              variant="outline"
              disabled={update.isPending}
              onClick={() =>
                update.mutate({ id: p.id, status: p.status === "Active" ? "Inactive" : "Active" })
              }
            >
              {p.status === "Active" ? "Deactivate" : "Activate"}
            </Button>
            <Button
              variant="ghost"
              aria-expanded={training === p.id}
              onClick={() => setTraining(training === p.id ? null : p.id)}
            >
              Reference images and training
            </Button>
            {training === p.id && <Training productId={p.id} active={p.status === "Active"} />}
          </article>
        ))
      )}
    </div>
  );
}

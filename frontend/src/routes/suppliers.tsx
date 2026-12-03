import { createFileRoute } from "@tanstack/react-router";
import { useState, type FormEvent } from "react";
import { Plus, Search } from "lucide-react";
import { api, type Supplier, type SupplierInput } from "@/lib/api";
import { useMut, useSuppliers } from "@/lib/queries";
import { date } from "@/lib/format";
import { newSearch, pageHead } from "@/lib/head";
import { EmptyState, ErrorState, PageHeader, Rows, Tag, tableWrap, td, th, trow } from "@/components/qv/kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";

export const Route = createFileRoute("/suppliers")({
  validateSearch: newSearch,
  head: pageHead("Suppliers", "Supplier directory with registration, editing and activation."),
  component: Suppliers,
});

function SupplierForm({ initial, onDone }: { initial?: Supplier; onDone: () => void }) {
  const [f, setF] = useState<SupplierInput>({
    name: initial?.name ?? "",
    email: initial?.email ?? "",
    phone: initial?.phone ?? "",
    address: initial?.address ?? "",
  });
  const create = useMut(api.createSupplier, ["suppliers", "dashboard"], "Supplier registered");
  const update = useMut((b: SupplierInput) => api.updateSupplier(initial!.id, b), ["suppliers", "dashboard"], "Supplier updated");
  const m = initial ? update : create;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    m.mutate(f, { onSuccess: onDone });
  };
  const field = (k: keyof SupplierInput, label: string, type = "text", required = false) => (
    <div className="space-y-1.5">
      <Label htmlFor={`s-${k}`}>{label}</Label>
      <Input id={`s-${k}`} type={type} required={required} value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} className="rounded-none" />
    </div>
  );
  return (
    <form onSubmit={submit} className="space-y-4">
      {field("name", "Supplier name", "text", true)}
      {field("email", "Email", "email")}
      {field("phone", "Phone", "tel")}
      <div className="space-y-1.5">
        <Label htmlFor="s-address">Address</Label>
        <Textarea id="s-address" value={f.address} onChange={(e) => setF({ ...f, address: e.target.value })} className="rounded-none" />
      </div>
      <Button type="submit" disabled={m.isPending} className="w-full rounded-none">{m.isPending ? "Saving…" : initial ? "Save changes" : "Register supplier"}</Button>
    </form>
  );
}

function Suppliers() {
  const search = Route.useSearch();
  const navigate = Route.useNavigate();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [sel, setSel] = useState<Supplier | null>(null);
  const [editing, setEditing] = useState(false);
  const list = useSuppliers({ search: q || undefined, status: status || undefined });
  const toggle = useMut((s: Supplier) => api.updateSupplier(s.id, { status: s.status === "active" ? "inactive" : "active" }), ["suppliers", "dashboard"], "Status updated");
  const creating = !!search.new;

  return (
    <div>
      <PageHeader
        index="02"
        title="Suppliers"
        lead="Directory of registered suppliers. Suppliers can be deactivated but not permanently deleted."
        actions={<Button className="rounded-none" onClick={() => navigate({ search: { new: 1 } })}><Plus className="h-4 w-4" /> Register supplier</Button>}
      />
      <div className="mb-4 flex flex-wrap gap-3">
        <div className="relative min-w-60 flex-1">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input aria-label="Search suppliers" placeholder="Search name, code, email…" value={q} onChange={(e) => setQ(e.target.value)} className="rounded-none pl-9" />
        </div>
        <div className="flex border border-border" role="group" aria-label="Status filter">
          {[["", "All"], ["active", "Active"], ["inactive", "Inactive"]].map(([v, l]) => (
            <button key={v} onClick={() => setStatus(v!)} aria-pressed={status === v} className={`px-4 text-sm ${status === v ? "bg-accent text-foreground" : "text-muted-foreground"}`}>{l}</button>
          ))}
        </div>
      </div>
      {list.isPending ? <Rows /> : list.isError ? <ErrorState error={list.error} retry={() => list.refetch()} /> : !list.data?.length ? (
        <EmptyState title="No suppliers found" body="Register a supplier to begin tracking batches." />
      ) : (
        <div className={tableWrap}>
          <table className="w-full">
            <thead><tr>{["Code", "Name", "Contact", "Batches", "Status", "Created", ""].map((h) => <th key={h} className={th}>{h}</th>)}</tr></thead>
            <tbody>
              {list.data.map((s) => (
                <tr key={s.id} className={`${trow} cursor-pointer`} onClick={() => (setSel(s), setEditing(false))}>
                  <td className={`${td} font-mono text-primary`}>{s.supplier_code}</td>
                  <td className={td}>{s.name}</td>
                  <td className={`${td} text-muted-foreground`}>{s.email || s.phone || "—"}</td>
                  <td className={`${td} font-mono`}>{s.batch_count}</td>
                  <td className={td}>{s.status === "active" ? <Tag tone="lime">Active</Tag> : <Tag>Inactive</Tag>}</td>
                  <td className={`${td} text-muted-foreground`}>{date(s.created_at, false)}</td>
                  <td className={td}><Button size="sm" variant="ghost" onClick={(e) => (e.stopPropagation(), setSel(s), setEditing(false))}>Details</Button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Sheet open={creating} onOpenChange={(o) => !o && navigate({ search: {} })}>
        <SheetContent className="overflow-y-auto">
          <SheetHeader><SheetTitle>Register supplier</SheetTitle></SheetHeader>
          <div className="mt-6"><SupplierForm onDone={() => navigate({ search: {} })} /></div>
        </SheetContent>
      </Sheet>

      <Sheet open={!!sel} onOpenChange={(o) => !o && setSel(null)}>
        <SheetContent className="overflow-y-auto">
          {sel && (
            <>
              <SheetHeader><SheetTitle className="font-display">{sel.name}</SheetTitle></SheetHeader>
              <div className="label-mono mt-1">{sel.supplier_code}</div>
              {editing ? (
                <div className="mt-6"><SupplierForm initial={sel} onDone={() => setSel(null)} /></div>
              ) : (
                <div className="mt-6 space-y-5">
                  <dl className="grid gap-4 text-sm">
                    {[["Email", sel.email], ["Phone", sel.phone], ["Address", sel.address], ["Batches", String(sel.batch_count)], ["Created", date(sel.created_at)]].map(([k, v]) => (
                      <div key={k}><dt className="label-mono">{k}</dt><dd className="mt-1">{v || "—"}</dd></div>
                    ))}
                  </dl>
                  <div className="flex gap-2">
                    <Button variant="outline" className="rounded-none" onClick={() => setEditing(true)}>Edit</Button>
                    <Button
                      variant={sel.status === "active" ? "destructive" : "default"}
                      className="rounded-none"
                      disabled={toggle.isPending}
                      onClick={() => toggle.mutate(sel, { onSuccess: () => setSel(null) })}
                    >
                      {sel.status === "active" ? "Deactivate" : "Activate"}
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </SheetContent>
      </Sheet>
    </div>
  );
}

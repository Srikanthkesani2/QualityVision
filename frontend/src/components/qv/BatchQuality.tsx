import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, assetUrl } from "@/lib/api";
import { type CategoryPolicy, type QualityObservation } from "@/lib/quality-api";
import { Button } from "@/components/ui/button";
import {
  EmptyState,
  ErrorState,
  Notice,
  Panel,
  Rows,
  tableWrap,
  td,
  th,
} from "@/components/qv/kit";

const real = (value: number | null) => (value === null ? "Not measurable" : value.toLocaleString());
const percent = (value: number | null) =>
  value === null ? "Not measurable" : `${(value * 100).toFixed(1)}%`;
const key = (item: QualityObservation) => `${item.engine}:${item.id}`;
const input = "mt-1 block w-full border border-input bg-background p-2";

function UnitLink({
  item,
  batch,
  saved,
}: {
  item: QualityObservation;
  batch: number;
  saved: () => void;
}) {
  const [code, setCode] = useState(item.unit_code ?? "");
  const link = useMutation({
    mutationFn: () => api.linkUnit(batch, item.engine, item.id, code),
    onSuccess: saved,
  });
  return (
    <form
      className="flex flex-wrap items-end gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        link.mutate();
      }}
    >
      <label className="text-xs">
        Physical unit ID for {item.engine} {item.id}
        <input
          className={input}
          maxLength={80}
          value={code}
          onChange={(event) => setCode(event.target.value)}
          placeholder="Read from this physical unit"
        />
      </label>
      <Button
        type="submit"
        variant="outline"
        size="sm"
        disabled={link.isPending || code.trim().toUpperCase() === (item.unit_code ?? "")}
      >
        {code.trim() ? "Save unit link" : "Remove unit link"}
      </Button>
      {link.error && <ErrorState error={link.error} />}
      {link.isSuccess && <span role="status">Unit link saved</span>}
    </form>
  );
}

const POLICY_FIELDS = [
  ["min_coverage", "Minimum verified coverage", 0, 100, 0.1, 100],
  ["max_defect_rate", "Maximum observed unit defect rate", 0, 100, 0.1, 100],
  ["discrepancy_tolerance", "Receipt discrepancy tolerance (units)", 0, 1_000_000, 1, 1],
  ["hold_confirmed_observations", "Hold at confirmed defect observations", 1, 1_000_000, 1, 1],
] as const;

function PolicyEditor({ policy, saved }: { policy: CategoryPolicy; saved: () => void }) {
  const mutation = useMutation({
    mutationFn: (values: FormData) =>
      api.savePolicy(policy.category, policy.version, {
        min_coverage: Number(values.get("min_coverage")) / 100,
        max_defect_rate: Number(values.get("max_defect_rate")) / 100,
        discrepancy_tolerance: Number(values.get("discrepancy_tolerance")),
        hold_confirmed_observations: Number(values.get("hold_confirmed_observations")),
      }),
    onSuccess: saved,
  });
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    mutation.mutate(new FormData(event.currentTarget));
  }
  return (
    <details className="no-print space-y-2">
      <summary>
        Category policy · {policy.category} v{policy.version}
      </summary>
      <form className="grid gap-2 sm:grid-cols-2" onSubmit={submit}>
        {POLICY_FIELDS.map(([field, label, min, max, step, scale]) => (
          <label key={field} className="text-sm">
            {label}
            {scale === 100 ? " (%)" : ""}
            <input
              name={field}
              className={input}
              type="number"
              required
              min={min}
              max={max}
              step={step}
              defaultValue={Number((policy.limits[field] * scale).toFixed(3))}
            />
          </label>
        ))}
        <Button type="submit" variant="outline" disabled={mutation.isPending}>
          Save new policy version
        </Button>
      </form>
      {mutation.error && <ErrorState error={mutation.error} />}
    </details>
  );
}

export function BatchQuality({ batch }: { batch: number }) {
  const cache = useQueryClient();
  const result = useQuery({
    queryKey: ["batch-quality", batch],
    queryFn: () => api.assessment(batch),
  });
  const incidents = useQuery({
    queryKey: ["incidents", batch],
    queryFn: () => api.incidents(batch),
  });
  const [selected, setSelected] = useState<string[]>([]);
  const refresh = () => {
    void cache.invalidateQueries({ queryKey: ["batch-quality", batch] });
    void cache.invalidateQueries({ queryKey: ["supplier-quality"] });
  };
  const create = useMutation({
    mutationFn: (observations: { engine: QualityObservation["engine"]; id: number }[]) =>
      api.createIncident(batch, observations),
    onSuccess: () => {
      setSelected([]);
      void cache.invalidateQueries({ queryKey: ["incidents", batch] });
    },
  });
  if (result.isPending) return <Rows n={2} />;
  if (result.isError) return <ErrorState error={result.error} retry={() => result.refetch()} />;
  const data = result.data;
  const confirmed = data.observations.filter((item) => item.decision === "Rejected");
  const checked = confirmed.filter((item) => selected.includes(key(item)));
  return (
    <Panel title="Batch assessment">
      <div className="space-y-4">
        <p className="font-display text-xl">{data.recommendation}</p>
        <ul className="list-disc space-y-1 pl-5 text-sm">
          {data.reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
        <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
          {[
            ["Actual received", real(data.actual_quantity)],
            ["Verified units", real(data.verified_units)],
            ["Verified unit coverage", percent(data.coverage)],
            ["Observed defect rate among verified units", percent(data.observed_unit_defect_rate)],
            ["Units with no recorded inspection evidence", real(data.uninspected_units)],
            ["Total observations", data.counts.observations],
            ["AI flagged observations", data.counts.ai_flagged],
            ["Uncertain or unsupported observations", data.counts.uncertain],
            ["Human-confirmed defect observations", data.counts.human_confirmed_defects],
          ].map(([label, value]) => (
            <div key={label}>
              <dt className="label-mono">{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
        <Notice>
          Link a reviewed observation only to a physical ID read or reliably assigned by the
          operator. Reuse the same ID for repeated images or frames of that unit. Recommendations do
          not approve a batch.
        </Notice>
        <PolicyEditor
          key={data.category + data.policy.version}
          policy={data.policy}
          saved={refresh}
        />
        <details className="no-print">
          <summary>Link reviewed observations to physical units</summary>
          <ul className="space-y-2">
            {data.observations
              .filter((item) => item.decision !== "Pending")
              .map((item) => (
                <li key={key(item) + item.unit_code} className="border-b border-border py-2">
                  <div className="flex gap-2 text-sm">
                    <span>
                      {item.label} ·{" "}
                      {item.decision === "Rejected" ? "Human confirmed defect" : "Accepted"}
                    </span>
                    {item.crop_url && (
                      <a
                        className="text-primary underline"
                        href={assetUrl(item.crop_url)!}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Evidence
                      </a>
                    )}
                  </div>
                  <UnitLink item={item} batch={batch} saved={refresh} />
                </li>
              ))}
          </ul>
        </details>
        <div className="no-print space-y-2">
          <h3 className="font-display text-lg">Nonconformance reports (NCR)</h3>
          {confirmed.length ? (
            <>
              {confirmed.map((item) => (
                <label key={key(item)} className="block text-sm">
                  <input
                    type="checkbox"
                    checked={selected.includes(key(item))}
                    onChange={(event) =>
                      setSelected((current) =>
                        event.target.checked
                          ? [...current, key(item)]
                          : current.filter((id) => id !== key(item)),
                      )
                    }
                  />{" "}
                  {item.engine} #{item.id} · {item.label}
                </label>
              ))}
              <Button
                type="button"
                disabled={!checked.length || checked.length > 50 || create.isPending}
                onClick={() => create.mutate(checked.map(({ engine, id }) => ({ engine, id })))}
              >
                Create NCR snapshot
              </Button>
            </>
          ) : (
            <p className="text-sm text-muted-foreground">
              Available after a human confirms a defect on this batch.
            </p>
          )}
          {create.error && <ErrorState error={create.error} />}
          {incidents.isError && <ErrorState error={incidents.error} />}
          {incidents.data?.map((incident) => (
            <div key={incident.id} className="flex flex-wrap gap-3 text-sm">
              <span>
                {incident.number} · {incident.findings.length} confirmed observations
              </span>
              {["pdf", "csv"].map((extension) => (
                <a
                  key={extension}
                  className="text-primary underline"
                  href={assetUrl(`/api/quality/incidents/${incident.id}.${extension}`)!}
                >
                  {extension.toUpperCase()} {incident.number}
                </a>
              ))}
            </div>
          ))}
        </div>
      </div>
    </Panel>
  );
}

export function SupplierQuality() {
  const quality = useQuery({ queryKey: ["supplier-quality"], queryFn: api.supplierQuality });
  const [category, setCategory] = useState("");
  if (quality.isPending) return <Rows n={2} />;
  if (quality.isError) return <ErrorState error={quality.error} retry={() => quality.refetch()} />;
  const groups = quality.data.groups;
  if (!groups.length) return <EmptyState title="No supplier batch evidence" />;
  const categories = [...new Set(groups.map((group) => group.category))].sort();
  const selected = category || categories[0];
  return (
    <Panel title="Supplier quality by category">
      <div className="space-y-3">
        <label className="block max-w-xs text-sm">
          Compare suppliers in one category
          <select
            className={input}
            value={selected}
            onChange={(event) => setCategory(event.target.value)}
          >
            {categories.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </label>
        <p className="text-sm text-muted-foreground">
          Rates describe reviewed, explicitly identified units only. Trend months follow batch
          receipt dates. Held counts use current policy.
        </p>
        <div className={tableWrap}>
          <table className="w-full">
            <thead>
              <tr>
                {[
                  "Supplier",
                  "Batches",
                  "Measured receipts",
                  "Short / excess",
                  "Held",
                  "Reviewed observations",
                  "Confirmed defect observations",
                  "Verified units",
                  "Confirmed defective units",
                  "Observed rate",
                  "Monthly trend",
                ].map((value) => (
                  <th key={value} className={th}>
                    {value}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {groups
                .filter((group) => group.category === selected)
                .map((group) => (
                  <tr key={group.supplier_id}>
                    {[
                      group.supplier,
                      group.batches,
                      group.measured_receipts,
                      `${group.shortage} / ${group.excess}`,
                      group.held_batches,
                      group.reviewed_observations,
                      group.confirmed_observations,
                      group.verified_units,
                      group.confirmed_defective_units,
                      percent(group.observed_unit_defect_rate),
                    ].map((value, index) => (
                      <td key={index} className={td}>
                        {value}
                      </td>
                    ))}
                    <td className={td}>
                      <details>
                        <summary>Receipt months</summary>
                        {group.trend.length ? (
                          group.trend.map((month) => (
                            <p key={month.month} className="whitespace-nowrap">
                              {month.month} · {month.received_batches} batches ·{" "}
                              {month.verified_units} verified ·{" "}
                              {percent(month.observed_unit_defect_rate)}
                            </p>
                          ))
                        ) : (
                          <p>No recorded receipt dates</p>
                        )}
                      </details>
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </div>
    </Panel>
  );
}

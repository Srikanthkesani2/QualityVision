import { createFileRoute } from "@tanstack/react-router";
import { API_BASE } from "@/lib/api";
import { useHealth } from "@/lib/queries";
import { setPrefs, usePrefs } from "@/lib/prefs";
import { pageHead } from "@/lib/head";
import { ErrorState, Notice, PageHeader, Panel, Tag } from "@/components/qv/kit";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";

export const Route = createFileRoute("/settings")({
  head: pageHead("Settings", "Backend connection, system status and display preferences."),
  component: Settings,
});

const APP_VERSION = "1.0.0";
const yes = (v: unknown) => (v === true || String(v).toLowerCase() === "ok" || String(v).toLowerCase() === "connected" ? <Tag tone="lime">Available</Tag> : <Tag tone="signal">Unavailable</Tag>);

function Settings() {
  const h = useHealth();
  const p = usePrefs();
  return (
    <div>
      <PageHeader index="09" title="Settings" lead="Connection status and local display preferences. Preferences are stored in this browser." />
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title="Backend" meta={<Button size="sm" variant="ghost" onClick={() => h.refetch()}>Recheck</Button>}>
          <div className="mb-4"><div className="label-mono">API base URL</div><div className="mt-1 font-mono text-sm">{API_BASE}</div></div>
          {h.isError ? <ErrorState error={h.error} /> : h.isPending ? <p className="label-mono">Checking…</p> : (
            <ul className="space-y-3 text-sm">
              <li className="flex justify-between"><span>Application</span><span className="font-mono">{h.data.application}</span></li>
              <li className="flex justify-between"><span>Status</span><span className="font-mono">{h.data.status}</span></li>
              <li className="flex justify-between"><span>Database</span>{yes(h.data.database)}</li>
              <li className="flex justify-between"><span>Model file</span>{yes(h.data.model_file_exists)}</li>
              <li className="flex justify-between"><span>Calibration</span>{yes(h.data.calibration_file_exists)}</li>
              <li className="flex justify-between"><span>Evaluation</span>{yes(h.data.evaluation_file_exists)}</li>
            </ul>
          )}
        </Panel>
        <Panel title="Preferences">
          <ul className="space-y-5">
            <li className="flex items-center justify-between gap-4">
              <label htmlFor="p-motion"><div className="text-sm">Reduce motion</div><div className="text-xs text-muted-foreground">Disable scan sweeps, idle rotation and transitions.</div></label>
              <Switch id="p-motion" checked={p.reduceMotion} onCheckedChange={(v) => setPrefs({ reduceMotion: v })} />
            </li>
            <li className="flex items-center justify-between gap-4">
              <label htmlFor="p-3d"><div className="text-sm">3D visualization</div><div className="text-xs text-muted-foreground">Show the interactive bottle on the overview.</div></label>
              <Switch id="p-3d" checked={p.show3D} onCheckedChange={(v) => setPrefs({ show3D: v })} />
            </li>
          </ul>
        </Panel>
        <Panel title="Local execution">
          <ul className="space-y-2 text-sm text-muted-foreground">
            <li>Inference runs on the local Flask backend (CPU). No cloud services or external AI APIs are called.</li>
            <li>Data is stored in the backend's local SQLite database.</li>
            <li className="font-mono text-foreground">App version {APP_VERSION}</li>
          </ul>
        </Panel>
        <Panel title="System limitations">
          <div className="space-y-3">
            <Notice>QualityVision includes separately evaluated Bottle, Screw and Tile models. Inspection requires an available product-specific model. Human review is required.</Notice>
            <Notice>Batch tracking does not prove authenticity; reports cover submitted images only.</Notice>
            <Notice tone="cyan">Backup and reset are not available because the backend does not provide them.</Notice>
          </div>
        </Panel>
      </div>
    </div>
  );
}

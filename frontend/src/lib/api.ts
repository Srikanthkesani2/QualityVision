import { key } from "./rules";
// Centralized typed client for the local QualityVision Flask backend.
export const API_BASE: string = (
  (import.meta.env["VITE_API_BASE_URL"] as string | undefined) || "http://127.0.0.1:8000"
).replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
  get disconnected() {
    return this.status === 0;
  }
}

export type Dist = Record<string, number> | Array<Record<string, unknown>>;

export interface Health {
  application: string;
  status: string;
  database: string | boolean;
  model_file_exists: boolean;
  calibration_file_exists: boolean;
  evaluation_file_exists: boolean;
}
export interface Supplier {
  id: number;
  supplier_code: string;
  name: string;
  email: string | null;
  phone: string | null;
  address: string | null;
  status: string;
  batch_count: number;
  created_at: string;
}
export interface SupplierInput {
  name: string;
  email: string;
  phone: string;
  address: string;
  status?: string;
}
export interface Batch {
  id: number;
  batch_code: string;
  supplier_id: number;
  supplier_name: string;
  supplier_code: string;
  product_name: string;
  product_id: number | null;
  product_category: string | null;
  model_ready: boolean;
  quantity: number;
  manufacture_date: string;
  delivery_status: string;
  dispatched_at: string | null;
  received_at: string | null;
  created_at: string;
  inspection_count: number;
  can_inspect: boolean;
}
export interface Product { id: number; sku: string; name: string; category: string; status: string; model_ready: boolean; model_version: string | null; batch_count: number; }
export interface BatchInput {
  product_id?: number;
  supplier_id: number;
  product_name?: string;
  quantity: number;
  manufacture_date: string;
}
export interface Inspection {
  id: number;
  inspection_code: string;
  batch_id: number;
  batch_code: string;
  product_name: string;
  supplier_name: string;
  anomaly_score: number | null;
  threshold: number | null;
  ai_status: string;
  model_version: string | null;
  processing_time_ms: number | null;
  manual_decision: string;
  notes: string | null;
  original_image_url: string | null;
  heatmap_image_url: string | null;
  created_at: string;
  reviewed_at: string | null;
}
export interface Dashboard {
  total_suppliers: number | null;
  active_suppliers: number | null;
  total_batches: number | null;
  total_inspections: number | null;
  delivery_status: Dist | null;
  ai_results: Dist | null;
  manual_decisions: Dist | null;
  acceptance_rate: number | null;
  anomaly_rate: number | null;
  average_processing_time_ms: number | null;
  inspection_trend: Array<{ date: string; count: number }> | null;
  recent_inspections: Inspection[] | null;
}
export interface BatchReport {
  batch: Batch;
  summary: Record<string, number | null>;
  inspections: Inspection[];
  disclaimer: string;
}
export interface ModelInfo {
  model_name: string | null;
  model_version: string | null;
  backbone: string | null;
  framework: string | null;
  dataset: string | null;
  image_size: number | string | number[] | null;
  device: string | null;
  execution: string | null;
  model_file_exists: boolean;
  calibration_exists: boolean;
  evaluation_exists: boolean;
  required_files_available: boolean;
  model_size_mb: number | null;
  calibration: Record<string, unknown> | null;
  evaluation: Record<string, unknown> | null;
  limitations: string[] | string | null;
}
export interface Sample {
  id: string | number;
  category: string;
  label: string;
  filename: string;
  image_url: string;
}


// Convert frontend enum values to Flask's canonical values.
const STATUS_MAP: Record<string, string> = {
  active: "Active",
  inactive: "Inactive",
  dispatched: "Dispatched",
  in_transit: "In transit",
  received: "Received",
  pending: "Pending",
  accepted: "Accepted",
  rejected: "Rejected",
  looks_normal: "Looks normal",
  needs_review: "Needs review",
};

export function canonicalStatus(value: string): string {
  const normalized = key(value);
  return STATUS_MAP[normalized] ?? value;
}

type Query = Record<string, string | number | undefined | null>;
function qs(q?: Query) {
  if (!q) return "";
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    if (v === undefined || v === null || v === "") continue;
    const isStatus = ["status", "delivery_status", "manual_decision", "ai_status"].includes(k);
    if (isStatus && String(v).toLowerCase() === "all") continue;
    p.set(k, isStatus ? canonicalStatus(String(v)) : String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}

async function raw(path: string, init?: RequestInit): Promise<Response> {
  let res: Response;
  try {
    res = await fetch(API_BASE + path, init);
  } catch {
    throw new ApiError(`Backend unreachable at ${API_BASE}`, 0);
  }
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = (await res.json()) as Record<string, unknown>;
      const m = body["error"] ?? body["message"] ?? body["detail"];
      if (m) msg = String(m);
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(msg, res.status);
  }
  return res;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await raw(path, init);
  const text = await res.text();
  if (!text) return null as T;
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new ApiError("Backend returned invalid JSON", res.status);
  }
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export function assetUrl(u: string | null | undefined): string | null {
  if (!u) return null;
  if (/^(https?:|data:|blob:)/.test(u)) return u;
  return API_BASE + (u.startsWith("/") ? u : `/${u}`);
}

export const api = {
  products: () => request<Product[]>("/api/products"),
  createProduct: (b: {sku:string;name:string;category:string}) => request<Product>("/api/products", json("POST",b)),
  updateProduct: (id:number,b:{name?:string;status?:string}) => request<Product>(`/api/products/${id}`,json("PATCH",b)),
  health: () => request<Health>("/api/health"),
  suppliers: (q?: Query) => request<Supplier[]>(`/api/suppliers${qs(q)}`),
  supplier: (id: number) => request<Supplier>(`/api/suppliers/${id}`),
  createSupplier: (b: SupplierInput) => request<Supplier>("/api/suppliers", json("POST", b)),
  updateSupplier: (id: number, b: Partial<SupplierInput>) =>
    request<Supplier>(`/api/suppliers/${id}`, json("PATCH", b)),
  batches: (q?: Query) => request<Batch[]>(`/api/batches${qs(q)}`),
  batch: (id: number) => request<Batch>(`/api/batches/${id}`),
  createBatch: (b: BatchInput) => request<Batch>("/api/batches", json("POST", b)),
  setBatchStatus: (id: number, delivery_status: string) =>
    request<Batch>(`/api/batches/${id}/status`, json("PATCH", { delivery_status: canonicalStatus(delivery_status) })),
  inspections: (q?: Query) => request<Inspection[]>(`/api/inspections${qs(q)}`),
  inspection: (id: number) => request<Inspection>(`/api/inspections/${id}`),
  inspect: (batch_id: number, image: File) => {
    const fd = new FormData();
    fd.append("batch_id", String(batch_id));
    fd.append("image", image);
    return request<Inspection>("/api/inspections", { method: "POST", body: fd });
  },
  decide: (id: number, manual_decision: string, notes: string) =>
    request<Inspection>(`/api/inspections/${id}/decision`, json("PATCH", { manual_decision: canonicalStatus(manual_decision), notes })),
  dashboard: () => request<Dashboard>("/api/dashboard"),
  report: (id: number) => request<BatchReport>(`/api/reports/batch/${id}`),
  csv: async () => (await raw("/api/reports/inspections.csv")).blob(),
  model: (product = "bottle") =>
    request<ModelInfo>(`/api/system/model${qs({ product })}`),
  samples: (product = "bottle") =>
    request<Sample[]>(`/api/system/samples${qs({ product })}`),
  sampleFile: async (s: Sample) => {
    const url = assetUrl(s.image_url);
    if (!url) throw new ApiError("Sample has no image URL", 400);
    let res: Response;
    try {
      res = await fetch(url);
    } catch {
      throw new ApiError("Could not download sample image", 0);
    }
    if (!res.ok) throw new ApiError(`Sample download failed (${res.status})`, res.status);
    const blob = await res.blob();
    return new File([blob], s.filename, { type: blob.type || "image/png" });
  },
};

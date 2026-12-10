import { type InspectionMode } from "./api";

export interface GeneralObservation {
  id: number;
  label: string;
  region_type: string;
  box: [number, number, number, number] | null;
  detector_confidence: number | null;
  detector_version: string | null;
  engine_type: string;
  model_version: string | null;
  checkpoint_version: string | null;
  raw_anomaly_score: number | null;
  calibration_status: "uncalibrated";
  threshold: null;
  inference_ms: number | null;
  triage: "looks_normal" | "suspected_damage" | "uncertain" | "unsupported" | null;
  error: string | null;
  crop_url: string | null;
  heatmap_url: string | null;
  raw_map_url: string | null;
  manual_decision: "Pending" | "Accepted" | "Rejected";
  notes: string | null;
}

export interface GeneralSummary {
  id: number;
  batch_id: number | null;
  inspection_mode: "general";
  mode: InspectionMode;
  prompt: string;
  detector: string;
  status: "queued" | "running" | "completed" | "cancelled" | "failed";
  error: string | null;
  cancel_requested: boolean;
  created_at: string;
  fps: number | null;
  source_video_url: string | null;
  reference_count: number;
  total_frames: number;
  localized_frames: number;
  annotated_frames: number;
  detected: number;
  successfully_inspected: number;
  looks_normal: number;
  suspected_damage: number;
  uncertain: number;
  unsupported: number;
  pending: number;
  human_confirmed_defects: number;
}

export interface GeneralSession extends GeneralSummary {
  frames: {
    id: number;
    sequence: number;
    timestamp_ms: number | null;
    original_url: string | null;
    source_url: string | null;
    annotated_url: string | null;
    error: string | null;
    observations: GeneralObservation[];
  }[];
}

export const processingGeneral = (run: GeneralSummary | undefined) =>
  run?.status === "queued" || run?.status === "running";

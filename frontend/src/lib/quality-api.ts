export type QualityEngine = "specialized" | "general";

export interface QualityObservation {
  engine: QualityEngine;
  id: number;
  label: string;
  decision: "Pending" | "Accepted" | "Rejected";
  unit_code: string | null;
  ai_status: string | null;
  notes: string | null;
  observed_at: string;
  timestamp_ms: number | null;
  crop_url: string | null;
  heatmap_url: string | null;
}

export interface PolicyLimits {
  min_coverage: number;
  max_defect_rate: number;
  discrepancy_tolerance: number;
  hold_confirmed_observations: number;
}

export interface CategoryPolicy {
  category: string;
  version: number;
  limits: PolicyLimits;
}

export interface Assessment {
  batch_id: number;
  batch_code: string;
  category: string;
  policy: CategoryPolicy;
  expected_quantity: number;
  actual_quantity: number | null;
  quantity_difference: number | null;
  verified_units: number | null;
  confirmed_defective_units: number | null;
  coverage: number | null;
  observed_unit_defect_rate: number | null;
  uninspected_units: number | null;
  recommendation: string;
  reasons: string[];
  observations: QualityObservation[];
  counts: {
    observations: number;
    reviewed_observations: number;
    human_confirmed_defects: number;
    ai_flagged: number;
    uncertain: number;
  };
}

export interface SupplierCategory {
  supplier_id: number;
  supplier: string;
  category: string;
  batches: number;
  held_batches: number;
  measured_receipts: number;
  shortage: number;
  excess: number;
  reviewed_observations: number;
  confirmed_observations: number;
  verified_units: number;
  confirmed_defective_units: number;
  observed_unit_defect_rate: number | null;
  trend: {
    month: string;
    received_batches: number;
    verified_units: number;
    confirmed_defective_units: number;
    observed_unit_defect_rate: number | null;
  }[];
}

export interface Incident {
  id: number;
  number: string;
  created_at: string;
  findings: QualityObservation[];
}

export interface DistrictInfo {
  name: string;
  kn: string;
  zone: string;
}

export interface CropRDF {
  crop_code: string;
  crop_name_en: string;
  crop_name_kn: string;
  crop_type: string;
  is_legume: boolean;
  rdf_n_kg_ha: number;
  rdf_p2o5_kg_ha: number;
  rdf_k2o_kg_ha: number;
  source: string;
}

export interface ShapFactor {
  feature: string;
  label_en: string;
  label_kn: string;
  value: number | string | null;
  shap_value: number;
  abs_shap: number;
  direction: "increases" | "decreases";
}

export interface ShapExplanation {
  predicted_class: string;
  top_factors: ShapFactor[];
  factors_increasing: ShapFactor[];
  factors_decreasing: ShapFactor[];
  summary_en: string;
  summary_kn: string;
}

export interface SplitStage {
  stage: string;
  dap_kg_acre: number;
  urea_kg_acre: number;
  mop_kg_acre: number;
  dap_kg_total: number;
  urea_kg_total: number;
  mop_kg_total: number;
}

export interface SoilAlert {
  code: string;
  severity: string;
  title_en: string;
  title_kn: string;
  message_en: string;
  message_kn: string;
}

export interface FertilizerAdvisory {
  crop_code: string;
  crop_name_en?: string;
  crop_name_kn?: string;
  is_legume?: boolean;
  nitrogen_status: "LOW" | "MEDIUM" | "HIGH";
  farm_size_acres: number;
  fertilizer_kg_ha: { DAP: number; Urea: number; MOP: number };
  fertilizer_kg_acre: { DAP: number; Urea: number; MOP: number };
  fertilizer_total_farm_kg: { DAP: number; Urea: number; MOP: number };
  split_schedule_en: SplitStage[];
  split_schedule_kn: SplitStage[];
  soil_alerts: SoilAlert[];
  explanation_en: string;
  explanation_kn: string;
  source?: string;
  guidance_type_en: string;
  guidance_type_kn: string;
}

export interface PredictionResult {
  predicted_status: "LOW" | "MEDIUM" | "HIGH";
  confidence: number;
  probabilities: Record<string, number>;
  model_mode: "full" | "minimal";
  model_name: string;
  model_version?: string;
  agro_climatic_zone?: string;
  low_confidence_warning: boolean;
  confidence_note_en: string | null;
  confidence_note_kn: string | null;
  shap_explanation: ShapExplanation | null;
}

export interface SoilPredictPayload {
  farmer_id?: number;
  district: string;
  taluk?: string;
  village?: string;
  crop_code: string;
  farm_size_acres: number;
  P?: number | null;
  K?: number | null;
  OC: number;
  pH: number;
  EC: number;
  S?: number | null;
  Zn?: number | null;
  Fe?: number | null;
  B?: number | null;
  Cu?: number | null;
  Mn?: number | null;
  mode: "auto" | "full" | "minimal";
  save_to_db: boolean;
}

export interface SavedReportBundle {
  soil_report_id?: number | null;
  prediction_id?: number | null;
  advisory_id?: number | null;
  local_id?: string;
  created_at?: string;
  input?: SoilPredictPayload;
  prediction: PredictionResult;
  advisory: FertilizerAdvisory;
}

export interface FarmerRecord {
  id: number;
  name: string;
  phone?: string;
  village?: string;
  taluk?: string;
  district: string;
  preferred_language: "en" | "kn";
  farms?: Array<{ id: number; farm_name: string; size_acres: number; primary_crop_code: string }>;
}

export interface FeedbackRecord {
  id: number;
  rating: number;
  helpful: boolean;
  language: string;
  comments?: string;
  created_at: string;
}

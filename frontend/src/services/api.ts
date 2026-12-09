import {
  cacheCrops,
  cacheDistricts,
  cacheReports,
  enqueueOfflineReport,
  getCachedCrops,
  getCachedDistricts,
  getCachedReports,
  getSyncQueue,
  removeQueuedItem,
} from "../offline/db";
import type {
  CropRDF,
  DistrictInfo,
  FarmerRecord,
  FeedbackRecord,
  SavedReportBundle,
  SoilPredictPayload,
} from "../types";

const API_BASE = "/api/v1";

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export async function fetchCrops(): Promise<CropRDF[]> {
  try {
    const data = await fetchJson<CropRDF[]>(`${API_BASE}/crops`);
    await cacheCrops(data);
    return data;
  } catch {
    return getCachedCrops();
  }
}

export async function fetchDistricts(): Promise<DistrictInfo[]> {
  try {
    const data = await fetchJson<DistrictInfo[]>(`${API_BASE}/locations/districts`);
    await cacheDistricts(data);
    return data;
  } catch {
    return getCachedDistricts();
  }
}

export async function submitPrediction(
  payload: SoilPredictPayload
): Promise<{ queuedOffline: boolean; result?: SavedReportBundle }> {
  if (!navigator.onLine) {
    await enqueueOfflineReport(payload);
    return { queuedOffline: true };
  }
  try {
    const data = await fetchJson<SavedReportBundle>(`${API_BASE}/predictions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const bundle: SavedReportBundle = {
      ...data,
      created_at: new Date().toISOString(),
      input: payload,
    };
    await cacheReports([bundle]);
    return { queuedOffline: false, result: bundle };
  } catch (err) {
    // If network failed unexpectedly, queue offline
    if (!navigator.onLine || err instanceof TypeError) {
      await enqueueOfflineReport(payload);
      return { queuedOffline: true };
    }
    throw err;
  }
}

export async function fetchReportsHistory(): Promise<SavedReportBundle[]> {
  try {
    const rows = await fetchJson<
      Array<{
        soil_report: {
          id: number;
          district: string;
          taluk?: string;
          village?: string;
          agro_climatic_zone?: string;
          crop_code: string;
          farm_size_acres: number;
          P?: number;
          K?: number;
          OC: number;
          pH: number;
          EC: number;
          created_at: string;
        };
        prediction: SavedReportBundle["prediction"] & { id: number };
        shap_explanation: SavedReportBundle["prediction"]["shap_explanation"];
        advisory: SavedReportBundle["advisory"] & { id: number };
      }>
    >(`${API_BASE}/reports`);

    const bundles: SavedReportBundle[] = rows
      .filter((r) => r.prediction && r.advisory)
      .map((r) => ({
        soil_report_id: r.soil_report.id,
        prediction_id: r.prediction.id,
        advisory_id: r.advisory.id,
        created_at: r.soil_report.created_at,
        input: {
          district: r.soil_report.district,
          taluk: r.soil_report.taluk,
          village: r.soil_report.village,
          crop_code: r.soil_report.crop_code,
          farm_size_acres: r.soil_report.farm_size_acres,
          P: r.soil_report.P,
          K: r.soil_report.K,
          OC: r.soil_report.OC,
          pH: r.soil_report.pH,
          EC: r.soil_report.EC,
          mode: r.prediction.model_mode,
          save_to_db: true,
        },
        prediction: {
          ...r.prediction,
          agro_climatic_zone: r.soil_report.agro_climatic_zone,
          shap_explanation: r.shap_explanation,
        },
        advisory: r.advisory,
      }));
    await cacheReports(bundles);
    return bundles;
  } catch {
    return getCachedReports();
  }
}

export async function syncQueuedReports(): Promise<number> {
  if (!navigator.onLine) return 0;
  const queue = await getSyncQueue();
  let synced = 0;
  for (const item of queue) {
    try {
      const data = await fetchJson<SavedReportBundle>(`${API_BASE}/predictions`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(item.payload),
      });
      await cacheReports([{ ...data, created_at: new Date().toISOString(), input: item.payload }]);
      await removeQueuedItem(item.id);
      synced += 1;
    } catch {
      break;
    }
  }
  return synced;
}

export async function uploadSoilCsv(file: File) {
  const form = new FormData();
  form.append("file", file);
  return fetchJson<{
    file_name: string;
    valid_rows: number;
    preview_records: Array<Record<string, unknown>>;
  }>(`${API_BASE}/soil-reports/upload-csv`, {
    method: "POST",
    body: form,
  });
}

export async function fetchModelsReport(): Promise<Record<string, unknown>> {
  return fetchJson<Record<string, unknown>>(`${API_BASE}/models`);
}

export async function fetchFarmers(): Promise<FarmerRecord[]> {
  return fetchJson<FarmerRecord[]>(`${API_BASE}/farmers`);
}

export async function createFarmer(payload: {
  name: string;
  phone?: string;
  village?: string;
  taluk?: string;
  district: string;
  preferred_language: "en" | "kn";
  farm_size_acres: number;
  primary_crop_code: string;
}): Promise<FarmerRecord> {
  return fetchJson<FarmerRecord>(`${API_BASE}/farmers`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function registerFarmer(payload: {
  name: string;
  phone: string;
  password: string;
  village?: string;
  taluk?: string;
  district: string;
  preferred_language: "en" | "kn";
  farm_size_acres: number;
  primary_crop_code: string;
}): Promise<{ access_token: string; farmer: FarmerRecord }> {
  return fetchJson<{ access_token: string; farmer: FarmerRecord }>(`${API_BASE}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function loginFarmer(payload: {
  phone: string;
  password: string;
}): Promise<{ access_token: string; farmer: FarmerRecord }> {
  return fetchJson<{ access_token: string; farmer: FarmerRecord }>(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function fetchFeedback(): Promise<FeedbackRecord[]> {
  return fetchJson<FeedbackRecord[]>(`${API_BASE}/feedback`);
}

export async function submitFeedback(payload: {
  rating: number;
  helpful: boolean;
  language: "en" | "kn";
  comments?: string;
  prediction_id?: number | null;
}) {
  return fetchJson(`${API_BASE}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

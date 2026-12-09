import { openDB, type DBSchema, type IDBPDatabase } from "idb";
import type { CropRDF, DistrictInfo, SavedReportBundle, SoilPredictPayload } from "../types";

export interface QueuedSubmission {
  id: string;
  payload: SoilPredictPayload;
  queuedAt: string;
}

interface SoilSenseDB extends DBSchema {
  reports: {
    key: string;
    value: SavedReportBundle & { id: string };
  };
  crops: {
    key: string;
    value: CropRDF;
  };
  districts: {
    key: string;
    value: DistrictInfo;
  };
  sync_queue: {
    key: string;
    value: QueuedSubmission;
  };
  meta: {
    key: string;
    value: { key: string; data: unknown };
  };
}

let dbPromise: Promise<IDBPDatabase<SoilSenseDB>> | null = null;

function getDB() {
  if (!dbPromise) {
    dbPromise = openDB<SoilSenseDB>("soilsense-offline-db", 1, {
      upgrade(db) {
        if (!db.objectStoreNames.contains("reports")) {
          db.createObjectStore("reports", { keyPath: "id" });
        }
        if (!db.objectStoreNames.contains("crops")) {
          db.createObjectStore("crops", { keyPath: "crop_code" });
        }
        if (!db.objectStoreNames.contains("districts")) {
          db.createObjectStore("districts", { keyPath: "name" });
        }
        if (!db.objectStoreNames.contains("sync_queue")) {
          db.createObjectStore("sync_queue", { keyPath: "id" });
        }
        if (!db.objectStoreNames.contains("meta")) {
          db.createObjectStore("meta", { keyPath: "key" });
        }
      },
    });
  }
  return dbPromise;
}

export async function cacheReports(bundles: SavedReportBundle[]) {
  const db = await getDB();
  const tx = db.transaction("reports", "readwrite");
  for (const b of bundles) {
    const id = b.soil_report_id ? `srv_${b.soil_report_id}` : b.local_id || `loc_${Date.now()}`;
    await tx.store.put({ ...b, id });
  }
  await tx.done;
}

export async function getCachedReports(): Promise<SavedReportBundle[]> {
  const db = await getDB();
  const all = await db.getAll("reports");
  return all.sort((a, b) => (b.created_at || "").localeCompare(a.created_at || ""));
}

export async function cacheCrops(crops: CropRDF[]) {
  const db = await getDB();
  const tx = db.transaction("crops", "readwrite");
  for (const c of crops) await tx.store.put(c);
  await tx.done;
}

export async function getCachedCrops(): Promise<CropRDF[]> {
  const db = await getDB();
  return db.getAll("crops");
}

export async function cacheDistricts(districts: DistrictInfo[]) {
  const db = await getDB();
  const tx = db.transaction("districts", "readwrite");
  for (const d of districts) await tx.store.put(d);
  await tx.done;
}

export async function getCachedDistricts(): Promise<DistrictInfo[]> {
  const db = await getDB();
  return db.getAll("districts");
}

export async function enqueueOfflineReport(payload: SoilPredictPayload): Promise<QueuedSubmission> {
  const db = await getDB();
  const item: QueuedSubmission = {
    id: `q_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
    payload,
    queuedAt: new Date().toISOString(),
  };
  await db.put("sync_queue", item);
  return item;
}

export async function getSyncQueue(): Promise<QueuedSubmission[]> {
  const db = await getDB();
  return db.getAll("sync_queue");
}

export async function removeQueuedItem(id: string) {
  const db = await getDB();
  await db.delete("sync_queue", id);
}

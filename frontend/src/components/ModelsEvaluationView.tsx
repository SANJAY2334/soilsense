import { useEffect, useState } from "react";
import { fetchModelsReport } from "../services/api";
import { TRANSLATIONS, type Lang } from "../locales/translations";

interface EvalMetrics {
  accuracy: number;
  macro_f1: number;
  low_recall: number;
  confusion_matrix?: number[][];
}

export function ModelsEvaluationView({ lang }: { lang: Lang }) {
  const t = TRANSLATIONS[lang];
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchModelsReport()
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  if (error) {
    return <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm text-amber-800">{error}</div>;
  }
  if (!data) {
    return <div className="text-sm text-slate-500 p-4">Loading evaluation metrics...</div>;
  }

  const evalRep = (data.evaluation_report || {}) as Record<string, unknown>;
  const geoSplit = (evalRep.geographic_split || {}) as Record<string, unknown>;
  const baseline = (evalRep.baseline_oc_rule || {}) as Record<string, EvalMetrics>;
  const fullModels = (evalRep.full_feature_models || {}) as Record<string, Record<string, EvalMetrics>>;
  const minModels = (evalRep.minimal_feature_models || {}) as Record<string, Record<string, EvalMetrics>>;
  const selected = (evalRep.selected_models || {}) as Record<string, { model_name: string; geo_test_metrics: EvalMetrics }>;

  return (
    <div className="space-y-5">
      <div className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm">
        <h2 className="text-lg font-bold text-soil-900">{t.modelsTitle}</h2>
        <p className="text-sm text-slate-600 mt-1">{t.modelsSub}</p>
        {Boolean(geoSplit.group_column) && (
          <div className="mt-3 text-xs bg-soil-50 border border-soil-200 rounded-lg p-3 space-y-1">
            <p>
              <strong>Geographic Split ({String(geoSplit.group_column)}):</strong>{" "}
              Train ({String(geoSplit.train_rows)}) | Val ({String(geoSplit.val_rows)}) | Unseen Test ({String(geoSplit.test_rows)})
            </p>
            <p className="text-slate-600">
              Unseen Test Group(s): {(geoSplit.test_groups as string[])?.join(", ")}
            </p>
          </div>
        )}
      </div>

      {/* Model Comparison Table */}
      <div className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm overflow-x-auto">
        <h3 className="text-base font-bold text-soil-900 mb-3">
          Full-Feature vs Minimal-Input vs OC-Rule Baseline (Unseen Held-out Test)
        </h3>
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr className="bg-soil-100 text-soil-900 text-left">
              <th className="p-2 border border-soil-200">Model</th>
              <th className="p-2 border border-soil-200">Feature Set</th>
              <th className="p-2 border border-soil-200">Accuracy</th>
              <th className="p-2 border border-soil-200">Macro F1</th>
              <th className="p-2 border border-soil-200">LOW Recall</th>
            </tr>
          </thead>
          <tbody>
            {baseline.geo_test && (
              <tr className="bg-slate-50">
                <td className="p-2 border border-slate-200 font-medium">OC-Rating Rule Baseline</td>
                <td className="p-2 border border-slate-200">OC only</td>
                <td className="p-2 border border-slate-200">{(baseline.geo_test.accuracy * 100).toFixed(2)}%</td>
                <td className="p-2 border border-slate-200">{baseline.geo_test.macro_f1.toFixed(4)}</td>
                <td className="p-2 border border-slate-200">{(baseline.geo_test.low_recall * 100).toFixed(2)}%</td>
              </tr>
            )}
            {Object.entries(fullModels).map(([name, m]) => (
              <tr key={`full_${name}`}>
                <td className="p-2 border border-slate-200 font-medium">{name}</td>
                <td className="p-2 border border-slate-200">Full (Lab + Zone)</td>
                <td className="p-2 border border-slate-200">{(m.geo_test.accuracy * 100).toFixed(2)}%</td>
                <td className="p-2 border border-slate-200">{m.geo_test.macro_f1.toFixed(4)}</td>
                <td className="p-2 border border-slate-200">{(m.geo_test.low_recall * 100).toFixed(2)}%</td>
              </tr>
            ))}
            {Object.entries(minModels).map(([name, m]) => (
              <tr key={`min_${name}`} className="bg-earth-50/50">
                <td className="p-2 border border-slate-200 font-medium">{name}</td>
                <td className="p-2 border border-slate-200">Minimal (pH, EC, OC, Zone)</td>
                <td className="p-2 border border-slate-200">{(m.geo_test.accuracy * 100).toFixed(2)}%</td>
                <td className="p-2 border border-slate-200">{m.geo_test.macro_f1.toFixed(4)}</td>
                <td className="p-2 border border-slate-200">{(m.geo_test.low_recall * 100).toFixed(2)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Selected Confusion Matrix */}
      {selected.full?.geo_test_metrics?.confusion_matrix && (
        <div className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm">
          <h3 className="text-base font-bold text-soil-900 mb-2">
            Selected Full Model ({selected.full.model_name}) — Unseen Test Confusion Matrix
          </h3>
          <div className="overflow-x-auto">
            <table className="text-sm border-collapse">
              <thead>
                <tr className="bg-slate-100">
                  <th className="p-2 border border-slate-200">Actual \ Pred</th>
                  <th className="p-2 border border-slate-200">LOW</th>
                  <th className="p-2 border border-slate-200">MEDIUM</th>
                  <th className="p-2 border border-slate-200">HIGH</th>
                </tr>
              </thead>
              <tbody>
                {["LOW", "MEDIUM", "HIGH"].map((lbl, rIdx) => (
                  <tr key={lbl}>
                    <td className="p-2 border border-slate-200 font-semibold bg-slate-50">{lbl}</td>
                    {(selected.full.geo_test_metrics.confusion_matrix?.[rIdx] || [0, 0, 0]).map((val, cIdx) => (
                      <td key={cIdx} className="p-2 border border-slate-200 text-center">
                        {val}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

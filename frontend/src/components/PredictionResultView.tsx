import { AlertTriangle, Download, Printer, Volume2, VolumeX } from "lucide-react";
import { TRANSLATIONS, type Lang } from "../locales/translations";
import type { SavedReportBundle } from "../types";
import { useSpeech } from "../hooks/useSpeech";

interface Props {
  bundle: SavedReportBundle;
  lang: Lang;
}

const CROP_LABELS: Record<string, { en: string; kn: string }> = {
  paddy: { en: "Paddy (Rice)", kn: "ಭತ್ತ" },
  maize: { en: "Maize", kn: "ಮೆಕ್ಕೆಜೋಳ" },
  ragi: { en: "Ragi (Finger Millet)", kn: "ರಾಗಿ" },
  jowar: { en: "Jowar (Sorghum)", kn: "ಜೋಳ" },
  groundnut: { en: "Groundnut", kn: "ಶೇಂಗಾ (ನೆಲಗಡಲೆ)" },
  red_gram: { en: "Red Gram (Tur / Pigeonpea)", kn: "ತೊಗರಿ" },
};

export function PredictionResultView({ bundle, lang }: Props) {
  const t = TRANSLATIONS[lang];
  const { prediction, advisory, soil_report_id } = bundle;
  const { speaking, voiceNote, speak, stop } = useSpeech();

  const statusColors: Record<string, string> = {
    LOW: "bg-red-100 text-red-800 border-red-300",
    MEDIUM: "bg-amber-100 text-amber-800 border-amber-300",
    HIGH: "bg-emerald-100 text-emerald-800 border-emerald-300",
  };

  const statusLabel =
    prediction.predicted_status === "LOW"
      ? t.statusLOW
      : prediction.predicted_status === "MEDIUM"
      ? t.statusMEDIUM
      : t.statusHIGH;

  const cropFallback = CROP_LABELS[advisory.crop_code];
  const cropTitle =
    lang === "kn"
      ? advisory.crop_name_kn || cropFallback?.kn || advisory.crop_code
      : advisory.crop_name_en || cropFallback?.en || advisory.crop_code;
  const splits = lang === "kn" ? advisory.split_schedule_kn : advisory.split_schedule_en;
  const shap = prediction.shap_explanation;

  const buildVoiceSummary = () => {
    const { DAP, Urea, MOP } = advisory.fertilizer_kg_acre;
    if (lang === "kn") {
      const alertTxt = advisory.soil_alerts.map((a) => a.message_kn).join(" ");
      return `ಬೆಳೆ ${cropTitle}. ಮಣ್ಣಿನ ಸಾರಜನಕ ಸ್ಥಿತಿ ${statusLabel}. ಪ್ರತಿ ಎಕರೆಗೆ ${DAP} ಕೆಜಿ ಡಿಎಪಿ, ${Urea} ಕೆಜಿ ಯೂರಿಯಾ, ಮತ್ತು ${MOP} ಕೆಜಿ ಎಂಒಪಿ ಬಳಸಿ. ${advisory.explanation_kn} ${alertTxt}`;
    }
    const alertTxt = advisory.soil_alerts.map((a) => a.message_en).join(" ");
    return `Crop ${cropTitle}. Predicted nitrogen status is ${statusLabel}. Per acre apply ${DAP} kg DAP, ${Urea} kg Urea, and ${MOP} kg MOP. ${advisory.explanation_en} ${alertTxt}`;
  };

  const maxAbsShap = shap?.top_factors.reduce((m, f) => Math.max(m, f.abs_shap), 0.0001) || 0.0001;

  return (
    <div className="space-y-5">
      {/* Header & Actions */}
      <div className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500 font-semibold">{t.nitrogenStatus}</p>
            <div className="mt-1 flex items-center gap-3 flex-wrap">
              <span className={`px-3 py-1 rounded-full text-sm font-bold border ${statusColors[prediction.predicted_status]}`}>
                {statusLabel}
              </span>
              <span className="text-sm text-slate-600">
                {t.confidence}: <strong>{(prediction.confidence * 100).toFixed(1)}%</strong>
              </span>
              <span className="text-xs bg-soil-50 border border-soil-200 px-2.5 py-0.5 rounded text-soil-800">
                {t.modelUsed}: {prediction.model_name} ({prediction.model_mode})
              </span>
            </div>
          </div>

          <div className="flex flex-wrap gap-2 no-print">
            <button
              type="button"
              onClick={() => (speaking ? stop() : speak(buildVoiceSummary(), lang))}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-soil-600 hover:bg-soil-700 text-white text-sm font-medium"
            >
              {speaking ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
              {speaking ? t.stopReading : t.readAloud}
            </button>
            {soil_report_id && navigator.onLine && (
              <a
                href={`/api/v1/reports/${soil_report_id}/pdf`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-soil-300 bg-white hover:bg-soil-50 text-soil-800 text-sm font-medium"
              >
                <Download className="w-4 h-4" />
                {t.downloadPdf}
              </a>
            )}
            <button
              type="button"
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-sm font-medium"
            >
              <Printer className="w-4 h-4" />
              {t.printCard}
            </button>
          </div>
        </div>

        {voiceNote && (
          <p className="mt-2 text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded px-2.5 py-1.5">
            {voiceNote}
          </p>
        )}

        {prediction.low_confidence_warning && (
          <div className="mt-3 flex items-start gap-2 rounded-lg bg-amber-50 border border-amber-300 p-3 text-sm text-amber-900">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">{t.lowConfidenceTitle}</p>
              <p>{lang === "kn" ? prediction.confidence_note_kn : prediction.confidence_note_en}</p>
            </div>
          </div>
        )}
      </div>

      {/* Soil Alerts */}
      {advisory.soil_alerts.length > 0 && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 space-y-2">
          <h3 className="text-sm font-bold text-red-900 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-red-600" />
            {t.soilAlerts}
          </h3>
          {advisory.soil_alerts.map((al) => (
            <div key={al.code} className="bg-white/80 rounded-lg p-3 border border-red-100 text-sm">
              <p className="font-semibold text-red-800">{lang === "kn" ? al.title_kn : al.title_en}</p>
              <p className="text-slate-700 mt-0.5">{lang === "kn" ? al.message_kn : al.message_en}</p>
            </div>
          ))}
        </div>
      )}

      {/* Fertilizer Quantities */}
      <div className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <h3 className="text-base font-bold text-soil-900">
            {t.fertilizerTitle} — {cropTitle} ({advisory.farm_size_acres} {lang === "kn" ? "ಎಕರೆ" : "acre(s)"})
          </h3>
          <span className="text-xs text-slate-500">
            {lang === "kn" ? advisory.guidance_type_kn : advisory.guidance_type_en}
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {(["DAP", "Urea", "MOP"] as const).map((fert) => (
            <div key={fert} className="rounded-lg border border-soil-200 bg-soil-50 p-4">
              <p className="text-xs font-semibold text-soil-700 uppercase">
                {fert === "DAP" ? "DAP (18-46-0)" : fert === "Urea" ? "Urea (46% N)" : "MOP (60% K₂O)"}
              </p>
              <p className="text-2xl font-bold text-soil-900 mt-1">
                {advisory.fertilizer_kg_acre[fert]} <span className="text-sm font-normal">kg</span>
              </p>
              <p className="text-xs text-slate-600 mt-1">
                {t.perAcre} | {t.totalFarm}: <strong>{advisory.fertilizer_total_farm_kg[fert]} kg</strong>
              </p>
              <p className="text-[11px] text-slate-500">
                {t.perHectare}: {advisory.fertilizer_kg_ha[fert]} kg/ha
              </p>
            </div>
          ))}
        </div>

        <p className="mt-3 text-sm text-slate-700 bg-earth-50 border border-earth-100 rounded-lg p-3">
          {lang === "kn" ? advisory.explanation_kn : advisory.explanation_en}
        </p>

        {/* Split Schedule */}
        <div className="mt-4">
          <h4 className="text-sm font-bold text-slate-800 mb-2">{t.splitSchedule}</h4>
          <div className="overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="bg-soil-100 text-soil-900 text-left">
                  <th className="p-2 border border-soil-200">{t.stage}</th>
                  <th className="p-2 border border-soil-200">DAP (kg/acre)</th>
                  <th className="p-2 border border-soil-200">Urea (kg/acre)</th>
                  <th className="p-2 border border-soil-200">MOP (kg/acre)</th>
                </tr>
              </thead>
              <tbody>
                {splits.map((sp, i) => (
                  <tr key={i} className="odd:bg-white even:bg-slate-50">
                    <td className="p-2 border border-slate-200 font-medium">{sp.stage}</td>
                    <td className="p-2 border border-slate-200">{sp.dap_kg_acre}</td>
                    <td className="p-2 border border-slate-200">{sp.urea_kg_acre}</td>
                    <td className="p-2 border border-slate-200">{sp.mop_kg_acre}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* SHAP Explainability */}
      {shap && (
        <div className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm">
          <h3 className="text-base font-bold text-soil-900">{t.shapTitle}</h3>
          <p className="text-sm text-slate-600 mt-1">
            {lang === "kn" ? shap.summary_kn : shap.summary_en}
          </p>

          <div className="mt-4 space-y-2.5">
            {shap.top_factors.slice(0, 7).map((f) => {
              const pct = Math.min(100, Math.round((f.abs_shap / maxAbsShap) * 100));
              const isPos = f.shap_value >= 0;
              return (
                <div key={f.feature} className="text-xs sm:text-sm">
                  <div className="flex justify-between mb-1">
                    <span className="font-medium text-slate-800">
                      {lang === "kn" ? f.label_kn : f.label_en}{" "}
                      <span className="text-slate-500">({f.value ?? "N/A"})</span>
                    </span>
                    <span className={isPos ? "text-emerald-700 font-semibold" : "text-red-700 font-semibold"}>
                      {f.shap_value >= 0 ? "+" : ""}
                      {f.shap_value.toFixed(4)}
                    </span>
                  </div>
                  <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full ${isPos ? "bg-emerald-600" : "bg-red-500"}`}
                      style={{ width: `${Math.max(4, pct)}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

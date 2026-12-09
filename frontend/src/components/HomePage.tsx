import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  FlaskConical,
  Languages,
  LogIn,
  ShieldCheck,
  Sprout,
  UserPlus,
  WifiOff,
} from "lucide-react";
import type { Lang } from "../locales/translations";

interface Props {
  lang: Lang;
  onToggleLang: () => void;
  onGoLogin: () => void;
  onGoRegister: () => void;
  onContinueGuest: () => void;
}

export function HomePage({ lang, onToggleLang, onGoLogin, onGoRegister, onContinueGuest }: Props) {
  const isKn = lang === "kn";

  const features = isKn
    ? [
        {
          icon: <FlaskConical className="w-5 h-5 text-soil-700" />,
          title: "AI ಮಣ್ಣಿನ ಸಾರಜನಕ ಅಂದಾಜು",
          desc: "ಮಣ್ಣು ಆರೋಗ್ಯ ಕಾರ್ಡ್ ದತ್ತಾಂಶದಿಂದ ಸಾರಜನಕ ಸ್ಥಿತಿಯನ್ನು ಕಡಿಮೆ / ಮಧ್ಯಮ / ಹೆಚ್ಚು ಎಂದು ಅಂದಾಜಿಸುತ್ತದೆ.",
        },
        {
          icon: <BarChart3 className="w-5 h-5 text-soil-700" />,
          title: "SHAP ವಿವರಣೆ (ಕಾರಣದ ಪಾರದರ್ಶಕತೆ)",
          desc: "ಯಾವ ಮಣ್ಣಿನ ಅಂಶಗಳು ಸಾರಜನಕ ಅಂದಾಜಿಗೆ ಕಾರಣವಾಗಿವೆ ಎಂಬುದನ್ನು ಸ್ಪಷ್ಟವಾಗಿ ತೋರಿಸುತ್ತದೆ.",
        },
        {
          icon: <Sprout className="w-5 h-5 text-soil-700" />,
          title: "ಎಕರೆಗೆ ರಸಗೊಬ್ಬರ ಲೆಕ್ಕಾಚಾರ",
          desc: "ಭತ್ತ, ಮೆಕ್ಕೆಜೋಳ, ರಾಗಿ, ಜೋಳ, ಶೇಂಗಾ ಮತ್ತು ತೊಗರಿಗೆ ಎಕರೆಗೆ ಬೇಕಾದ DAP, ಯೂರಿಯಾ ಮತ್ತು MOP ಪ್ರಮಾಣ.",
        },
        {
          icon: <WifiOff className="w-5 h-5 text-soil-700" />,
          title: "ಆಫ್‌ಲೈನ್‌ನಲ್ಲೂ ಕಾರ್ಯನಿರ್ವಹಿಸುತ್ತದೆ",
          desc: "ಹಳ್ಳಿಗಳಲ್ಲಿ ಇಂಟರ್ನೆಟ್ ಇಲ್ಲದಿದ್ದರೂ ಹಳೆಯ ವರದಿಗಳನ್ನು ನೋಡಬಹುದು ಮತ್ತು ಹೊಸ ಪರೀಕ್ಷೆಗಳನ್ನು ಉಳಿಸಬಹುದು.",
        },
      ]
    : [
        {
          icon: <FlaskConical className="w-5 h-5 text-soil-700" />,
          title: "AI Soil Nitrogen Prediction",
          desc: "Predicts soil nitrogen status (LOW / MEDIUM / HIGH) from full lab reports or minimal portable-kit inputs (pH, EC, OC).",
        },
        {
          icon: <BarChart3 className="w-5 h-5 text-soil-700" />,
          title: "Explainable AI with SHAP",
          desc: "Shows the exact soil parameters pushing your nitrogen status up or down for every prediction.",
        },
        {
          icon: <Sprout className="w-5 h-5 text-soil-700" />,
          title: "Per-Acre Fertilizer Advisory",
          desc: "Converts crop RDFs into exact kg/acre quantities of DAP, Urea, and MOP with split schedules and pH/EC alerts.",
        },
        {
          icon: <WifiOff className="w-5 h-5 text-soil-700" />,
          title: "Offline-First Kannada & English PWA",
          desc: "Works in low-connectivity rural areas with IndexedDB caching, voice readout, and printable advisory cards.",
        },
      ];

  const steps = isKn
    ? [
        "1. ರೈತ ಖಾತೆಗೆ ಸೈನ್ ಇನ್ ಮಾಡಿ ಅಥವಾ ನೋಂದಾಯಿಸಿ",
        "2. ಮಣ್ಣು ಪರೀಕ್ಷಾ ವರದಿ ಮತ್ತು ಬೆಳೆ ವಿವರ ನಮೂದಿಸಿ",
        "3. AI ಸಾರಜನಕ ಸ್ಥಿತಿ, SHAP ಕಾರಣ ಮತ್ತು ಗೊಬ್ಬರ ಪಟ್ಟಿ ಪಡೆಯಿರಿ",
      ]
    : [
        "1. Sign in or create your farmer account",
        "2. Enter soil test values & select your crop",
        "3. Get AI nitrogen status, SHAP reasons & per-acre fertilizer quantities",
      ];

  return (
    <div
      className="min-h-screen flex flex-col bg-soil-50 bg-cover bg-center bg-fixed relative"
      style={{ backgroundImage: "url('/farming-bg.jpg')" }}
    >
      {/* Subtle dark/earthy scrim for crisp readability over the background photo */}
      <div className="fixed inset-0 bg-soil-900/45 backdrop-blur-[1px] pointer-events-none" />

      {/* Top Header */}
      <header className="relative z-10 bg-soil-800/90 backdrop-blur-sm text-white shadow-sm">
        <div className="max-w-6xl mx-auto px-4 py-3.5 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Sprout className="w-7 h-7 text-soil-200" />
            <div>
              <h1 className="text-lg font-bold leading-tight">
                {isKn ? "ಸಾಯಿಲ್‌ಸೆನ್ಸ್ (SoilSense)" : "SoilSense"}
              </h1>
              <p className="text-xs text-soil-200">
                {isKn ? "AI ಮಣ್ಣಿನ ಸಾರಜನಕ ಮತ್ತು ರಸಗೊಬ್ಬರ ಸಲಹೆ" : "ML Soil Nitrogen & Fertilizer Advisory"}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onToggleLang}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-soil-800 hover:bg-soil-900 text-xs font-semibold border border-soil-500"
            >
              <Languages className="w-4 h-4" />
              {isKn ? "English" : "ಕನ್ನಡ"}
            </button>
            <button
              type="button"
              onClick={onGoLogin}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-white text-soil-900 hover:bg-soil-100 text-xs sm:text-sm font-semibold"
            >
              <LogIn className="w-4 h-4" />
              {isKn ? "ಸೈನ್ ಇನ್" : "Sign In"}
            </button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <main className="relative z-10 flex-1 max-w-6xl w-full mx-auto px-4 py-8 sm:py-12 space-y-10">
        <section className="bg-white/95 backdrop-blur-sm rounded-2xl border border-soil-200 p-6 sm:p-10 shadow-lg">
          <div className="max-w-3xl space-y-4">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-soil-100 text-soil-800 text-xs font-semibold">
              <ShieldCheck className="w-4 h-4" />
              {isKn
                ? "ಕರ್ನಾಟಕ ಸಣ್ಣ ಮತ್ತು ಅತಿ ಸಣ್ಣ ರೈತರಿಗಾಗಿ"
                : "Built for Small & Marginal Farmers in Karnataka"}
            </span>
            <h2 className="text-2xl sm:text-4xl font-extrabold text-soil-900 leading-tight">
              {isKn
                ? "ನಿಮ್ಮ ಮಣ್ಣಿನ ಸಾರಜನಕ ಸ್ಥಿತಿಯನ್ನು ತಿಳಿಯಿರಿ, ಸರಿಯಾದ ಪ್ರಮಾಣದ ಗೊಬ್ಬರ ಬಳಸಿ"
                : "Know Your Soil Nitrogen Status. Apply the Exact Fertilizer Your Crop Needs."}
            </h2>
            <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
              {isKn
                ? "ಸಾಯಿಲ್‌ಸೆನ್ಸ್ ಸರ್ಕಾರದ ಮಣ್ಣು ಆರೋಗ್ಯ ಕಾರ್ಡ್ ದತ್ತಾಂಶದ ಮೇಲೆ ತರಬೇತಿ ಪಡೆದ ಯಂತ್ರ ಕಲಿಕೆ (ML) ಮಾದರಿಗಳನ್ನು ಬಳಸಿ ಮಣ್ಣಿನ ಸಾರಜನಕವನ್ನು ಅಂದಾಜಿಸುತ್ತದೆ, SHAP ಮೂಲಕ ಕಾರಣವನ್ನು ವಿವರಿಸುತ್ತದೆ ಮತ್ತು ಪ್ರತಿ ಎಕರೆಗೆ ಬೇಕಾದ DAP, ಯೂರಿಯಾ ಮತ್ತು MOP ಪ್ರಮಾಣವನ್ನು ಕನ್ನಡ ಹಾಗೂ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ನೀಡುತ್ತದೆ."
                : "SoilSense uses machine learning models trained on Karnataka Soil Health Card data to predict nitrogen status, explain every prediction with SHAP, and compute crop-specific per-acre quantities of DAP, Urea, and MOP in Kannada and English."}
            </p>

            <div className="pt-2 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={onGoLogin}
                className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-soil-600 hover:bg-soil-700 text-white font-semibold text-sm shadow-sm"
              >
                <LogIn className="w-4 h-4" />
                {isKn ? "ರೈತ ಲಾಗಿನ್ (Sign In)" : "Farmer Sign In"}
                <ArrowRight className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={onGoRegister}
                className="inline-flex items-center gap-2 px-5 py-3 rounded-xl border border-soil-300 bg-soil-50 hover:bg-soil-100 text-soil-900 font-semibold text-sm"
              >
                <UserPlus className="w-4 h-4" />
                {isKn ? "ಹೊಸ ಖಾತೆ ತೆರೆಯಿರಿ" : "Create Farmer Account"}
              </button>
              <button
                type="button"
                onClick={onContinueGuest}
                className="inline-flex items-center gap-1.5 px-4 py-3 rounded-xl text-slate-600 hover:text-soil-800 hover:bg-white text-sm font-medium"
              >
                {isKn ? "ಅತಿಥಿಯಾಗಿ ಮುಂದುವರಿಯಿರಿ →" : "Continue as Guest →"}
              </button>
            </div>
          </div>
        </section>

        {/* How It Works Flow */}
        <section className="bg-soil-800 text-white rounded-2xl p-6 shadow-sm">
          <h3 className="text-base font-bold text-soil-100 mb-3">
            {isKn ? "ಬಳಸುವ ವಿಧಾನ (3 ಸರಳ ಹಂತಗಳು)" : "How SoilSense Works (3 Simple Steps)"}
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {steps.map((s) => (
              <div key={s} className="bg-soil-700/80 border border-soil-600 rounded-xl p-4 flex items-start gap-2.5">
                <CheckCircle2 className="w-5 h-5 text-soil-200 shrink-0 mt-0.5" />
                <p className="text-sm font-medium">{s}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Feature Grid */}
        <section className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {features.map((f) => (
            <div key={f.title} className="bg-white/95 backdrop-blur-sm rounded-xl border border-soil-200 p-5 shadow-md flex items-start gap-3.5">
              <div className="p-2.5 rounded-lg bg-soil-100 shrink-0">{f.icon}</div>
              <div>
                <h4 className="font-bold text-soil-900 text-sm sm:text-base">{f.title}</h4>
                <p className="text-xs sm:text-sm text-slate-600 mt-1">{f.desc}</p>
              </div>
            </div>
          ))}
        </section>
      </main>
    </div>
  );
}

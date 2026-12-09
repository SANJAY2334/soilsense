import { useEffect, useState } from "react";
import {
  BarChart3,
  CheckCircle2,
  ClipboardList,
  FlaskConical,
  Home,
  Languages,
  LogOut,
  MessageSquare,
  RefreshCw,
  Sprout,
  Upload,
  User,
  Wifi,
  WifiOff,
} from "lucide-react";
import { TRANSLATIONS, type Lang } from "./locales/translations";
import type {
  CropRDF,
  DistrictInfo,
  FarmerRecord,
  FeedbackRecord,
  SavedReportBundle,
} from "./types";
import {
  createFarmer,
  fetchCrops,
  fetchDistricts,
  fetchFarmers,
  fetchFeedback,
  fetchReportsHistory,
  submitFeedback,
  submitPrediction,
  syncQueuedReports,
  uploadSoilCsv,
} from "./services/api";
import { getSyncQueue } from "./offline/db";
import { PredictionResultView } from "./components/PredictionResultView";
import { ModelsEvaluationView } from "./components/ModelsEvaluationView";
import { HomePage } from "./components/HomePage";
import { AuthPage } from "./components/AuthPage";

type Tab = "dashboard" | "analyze" | "reports" | "models" | "profile" | "feedback";
type Screen = "home" | "auth" | "app";

export default function App() {
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem("soilsense_lang") as Lang) || "en");
  const [currentUser, setCurrentUser] = useState<FarmerRecord | null>(() => {
    try {
      const raw = localStorage.getItem("soilsense_auth_user");
      return raw ? (JSON.parse(raw) as FarmerRecord) : null;
    } catch {
      return null;
    }
  });
  const [screen, setScreen] = useState<Screen>(() => (localStorage.getItem("soilsense_auth_user") ? "app" : "home"));
  const [authInitialMode, setAuthInitialMode] = useState<"login" | "register">("login");
  const [tab, setTab] = useState<Tab>("dashboard");
  const [online, setOnline] = useState<boolean>(navigator.onLine);
  const [pendingSync, setPendingSync] = useState<number>(0);
  const [syncing, setSyncing] = useState(false);

  const [crops, setCrops] = useState<CropRDF[]>([]);
  const [districts, setDistricts] = useState<DistrictInfo[]>([]);
  const [reports, setReports] = useState<SavedReportBundle[]>([]);
  const [activeResult, setActiveResult] = useState<SavedReportBundle | null>(null);
  const [farmers, setFarmers] = useState<FarmerRecord[]>([]);
  const [feedbackList, setFeedbackList] = useState<FeedbackRecord[]>([]);

  // Soil form state
  const [inputMode, setInputMode] = useState<"full" | "minimal">("full");
  const [district, setDistrict] = useState("Chitradurga");
  const [taluk, setTaluk] = useState("Hosadurga");
  const [village, setVillage] = useState("");
  const [cropCode, setCropCode] = useState("ragi");
  const [farmSize, setFarmSize] = useState("1.0");
  const [oc, setOc] = useState("0.42");
  const [ph, setPh] = useState("7.2");
  const [ec, setEc] = useState("0.25");
  const [pVal, setPVal] = useState("22");
  const [kVal, setKVal] = useState("170");
  const [sVal, setSVal] = useState("18");
  const [znVal, setZnVal] = useState("0.65");
  const [feVal, setFeVal] = useState("4.1");
  const [bVal, setBVal] = useState("0.35");
  const [cuVal, setCuVal] = useState("0.75");
  const [mnVal, setMnVal] = useState("3.2");

  const [submitting, setSubmitting] = useState(false);
  const [formNotice, setFormNotice] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  // Farmer profile form
  const [farmerName, setFarmerName] = useState("");
  const [farmerPhone, setFarmerPhone] = useState("");
  const [farmerVillage, setFarmerVillage] = useState("");
  const [farmerDistrict, setFarmerDistrict] = useState("Chitradurga");
  const [farmerAcres, setFarmerAcres] = useState("2.0");
  const [farmerCrop, setFarmerCrop] = useState("ragi");

  // Feedback form
  const [fbRating, setFbRating] = useState(5);
  const [fbHelpful, setFbHelpful] = useState(true);
  const [fbComments, setFbComments] = useState("");

  const t = TRANSLATIONS[lang];

  const refreshAll = async () => {
    const [c, d, r, q] = await Promise.all([
      fetchCrops(),
      fetchDistricts(),
      fetchReportsHistory(),
      getSyncQueue(),
    ]);
    setCrops(c);
    setDistricts(d);
    setReports(r);
    setPendingSync(q.length);
    if (r.length > 0 && !activeResult) setActiveResult(r[0]);
    if (navigator.onLine) {
      fetchFarmers().then(setFarmers).catch(() => {});
      fetchFeedback().then(setFeedbackList).catch(() => {});
    }
  };

  useEffect(() => {
    refreshAll();
    const onOnline = async () => {
      setOnline(true);
      const count = await syncQueuedReports();
      if (count > 0) refreshAll();
    };
    const onOffline = () => setOnline(false);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, []);

  const toggleLang = () => {
    const next: Lang = lang === "en" ? "kn" : "en";
    setLang(next);
    localStorage.setItem("soilsense_lang", next);
  };

  const handleAuthSuccess = (farmer: FarmerRecord, token: string) => {
    setCurrentUser(farmer);
    localStorage.setItem("soilsense_auth_user", JSON.stringify(farmer));
    localStorage.setItem("soilsense_auth_token", token);
    if (farmer.district) setDistrict(farmer.district);
    if (farmer.taluk) setTaluk(farmer.taluk);
    if (farmer.village) setVillage(farmer.village);
    if (farmer.farms?.[0]) {
      setFarmSize(String(farmer.farms[0].size_acres));
      setCropCode(farmer.farms[0].primary_crop_code);
    }
    setScreen("app");
    setTab("dashboard");
    refreshAll();
  };

  const handleSignOut = () => {
    setCurrentUser(null);
    localStorage.removeItem("soilsense_auth_user");
    localStorage.removeItem("soilsense_auth_token");
    setScreen("home");
  };

  const handleSyncNow = async () => {
    setSyncing(true);
    try {
      await syncQueuedReports();
      await refreshAll();
    } finally {
      setSyncing(false);
    }
  };

  const handlePredictSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setFormNotice(null);
    setSubmitting(true);
    try {
      const payload = {
        farmer_id: currentUser?.id,
        district,
        taluk: taluk || undefined,
        village: village || undefined,
        crop_code: cropCode,
        farm_size_acres: parseFloat(farmSize) || 1.0,
        OC: parseFloat(oc),
        pH: parseFloat(ph),
        EC: parseFloat(ec),
        P: inputMode === "full" && pVal !== "" ? parseFloat(pVal) : null,
        K: inputMode === "full" && kVal !== "" ? parseFloat(kVal) : null,
        S: inputMode === "full" && sVal !== "" ? parseFloat(sVal) : null,
        Zn: inputMode === "full" && znVal !== "" ? parseFloat(znVal) : null,
        Fe: inputMode === "full" && feVal !== "" ? parseFloat(feVal) : null,
        B: inputMode === "full" && bVal !== "" ? parseFloat(bVal) : null,
        Cu: inputMode === "full" && cuVal !== "" ? parseFloat(cuVal) : null,
        Mn: inputMode === "full" && mnVal !== "" ? parseFloat(mnVal) : null,
        mode: inputMode,
        save_to_db: true,
      };
      const res = await submitPrediction(payload);
      if (res.queuedOffline) {
        setFormNotice(t.offlineQueuedMsg);
        const q = await getSyncQueue();
        setPendingSync(q.length);
      } else if (res.result) {
        setActiveResult(res.result);
        await refreshAll();
      }
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Prediction failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setFormError(null);
    try {
      const res = await uploadSoilCsv(file);
      const first = res.preview_records?.[0];
      if (first) {
        if (first.district) setDistrict(String(first.district));
        if (first.taluk) setTaluk(String(first.taluk));
        if (first.village) setVillage(String(first.village));
        if (first.OC != null) setOc(String(first.OC));
        if (first.pH != null) setPh(String(first.pH));
        if (first.EC != null) setEc(String(first.EC));
        if (first.P != null) setPVal(String(first.P));
        if (first.K != null) setKVal(String(first.K));
        if (first.S != null) setSVal(String(first.S));
        if (first.Zn != null) setZnVal(String(first.Zn));
        if (first.Fe != null) setFeVal(String(first.Fe));
        if (first.B != null) setBVal(String(first.B));
        if (first.Cu != null) setCuVal(String(first.Cu));
        if (first.Mn != null) setMnVal(String(first.Mn));
        setFormNotice(`Loaded first valid record from ${res.file_name} (${res.valid_rows} valid rows).`);
      }
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "CSV upload failed");
    }
  };

  const handleSaveFarmer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!farmerName.trim()) return;
    await createFarmer({
      name: farmerName,
      phone: farmerPhone || undefined,
      village: farmerVillage || undefined,
      district: farmerDistrict,
      preferred_language: lang,
      farm_size_acres: parseFloat(farmerAcres) || 1.0,
      primary_crop_code: farmerCrop,
    });
    setFarmerName("");
    setFarmerPhone("");
    setFarmerVillage("");
    setFarmers(await fetchFarmers());
  };

  const handleFeedbackSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await submitFeedback({
      rating: fbRating,
      helpful: fbHelpful,
      language: lang,
      comments: fbComments || undefined,
      prediction_id: activeResult?.prediction_id || null,
    });
    setFbComments("");
    setFeedbackList(await fetchFeedback());
  };

  const navItems: Array<{ id: Tab; label: string; icon: JSX.Element }> = [
    { id: "dashboard", label: t.navDashboard, icon: <Home className="w-4 h-4" /> },
    { id: "analyze", label: t.navAnalyze, icon: <FlaskConical className="w-4 h-4" /> },
    { id: "reports", label: t.navReports, icon: <ClipboardList className="w-4 h-4" /> },
    { id: "models", label: t.navModels, icon: <BarChart3 className="w-4 h-4" /> },
    { id: "profile", label: t.navProfile, icon: <User className="w-4 h-4" /> },
    { id: "feedback", label: t.navFeedback, icon: <MessageSquare className="w-4 h-4" /> },
  ];

  if (screen === "home") {
    return (
      <HomePage
        lang={lang}
        onToggleLang={toggleLang}
        onGoLogin={() => {
          setAuthInitialMode("login");
          setScreen("auth");
        }}
        onGoRegister={() => {
          setAuthInitialMode("register");
          setScreen("auth");
        }}
        onContinueGuest={() => {
          setScreen("app");
          setTab("dashboard");
        }}
      />
    );
  }

  if (screen === "auth") {
    return (
      <AuthPage
        lang={lang}
        initialMode={authInitialMode}
        districts={districts}
        crops={crops}
        onToggleLang={toggleLang}
        onBackHome={() => setScreen("home")}
        onSuccess={handleAuthSuccess}
      />
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-soil-50">
      {/* Top Navbar */}
      <header className="bg-soil-700 text-white shadow-sm no-print">
        <div className="max-w-6xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Sprout className="w-7 h-7 text-soil-200" />
            <div>
              <h1 className="text-lg font-bold leading-tight">{t.appName}</h1>
              <p className="text-xs text-soil-200">{t.tagline}</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium ${
                online ? "bg-emerald-800 text-emerald-100" : "bg-amber-700 text-amber-100"
              }`}
            >
              {online ? <Wifi className="w-3.5 h-3.5" /> : <WifiOff className="w-3.5 h-3.5" />}
              {online ? t.online : t.offline}
            </span>

            {pendingSync > 0 && (
              <button
                type="button"
                onClick={handleSyncNow}
                disabled={!online || syncing}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-500 text-slate-950 text-xs font-semibold disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${syncing ? "animate-spin" : ""}`} />
                {pendingSync} {t.syncPending}
              </button>
            )}

            <button
              type="button"
              onClick={toggleLang}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-soil-800 hover:bg-soil-900 text-xs font-semibold border border-soil-500"
            >
              <Languages className="w-4 h-4" />
              {lang === "en" ? "ಕನ್ನಡ" : "English"}
            </button>

            {currentUser ? (
              <div className="flex items-center gap-2">
                <span className="hidden sm:inline text-xs text-soil-100 font-medium">
                  {currentUser.name}
                </span>
                <button
                  type="button"
                  onClick={handleSignOut}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-soil-800 hover:bg-soil-900 text-xs font-semibold border border-soil-500"
                >
                  <LogOut className="w-3.5 h-3.5" />
                  {lang === "kn" ? "ಲಾಗ್‌ಔಟ್" : "Sign Out"}
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => {
                  setAuthInitialMode("login");
                  setScreen("auth");
                }}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-white text-soil-900 hover:bg-soil-100 text-xs font-semibold"
              >
                {lang === "kn" ? "ಸೈನ್ ಇನ್" : "Sign In"}
              </button>
            )}
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav className="bg-soil-800/70 border-t border-soil-600">
          <div className="max-w-6xl mx-auto px-2 flex overflow-x-auto gap-1 py-1.5">
            {navItems.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs sm:text-sm font-medium whitespace-nowrap transition ${
                  tab === item.id
                    ? "bg-white text-soil-900 shadow-sm"
                    : "text-soil-100 hover:bg-soil-700"
                }`}
              >
                {item.icon}
                {item.label}
              </button>
            ))}
          </div>
        </nav>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 py-6">
        {tab === "dashboard" && (
          <div className="space-y-6">
            <div className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
              <div className="max-w-2xl">
                <h2 className="text-xl font-bold text-soil-900">{t.welcomeTitle}</h2>
                <p className="text-sm text-slate-600 mt-1">{t.welcomeSub}</p>
              </div>
              <button
                type="button"
                onClick={() => setTab("analyze")}
                className="px-4 py-2.5 rounded-lg bg-soil-600 hover:bg-soil-700 text-white text-sm font-semibold"
              >
                {t.quickStart}
              </button>
            </div>

            {activeResult ? (
              <PredictionResultView bundle={activeResult} lang={lang} />
            ) : (
              <div className="bg-white rounded-xl border border-soil-200 p-8 text-center text-sm text-slate-600">
                {t.noReportsYet}
              </div>
            )}
          </div>
        )}

        {tab === "analyze" && (
          <div className="space-y-6">
            <form onSubmit={handlePredictSubmit} className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="text-lg font-bold text-soil-900">{t.soilInputTitle}</h2>
                <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-soil-300 bg-soil-50 hover:bg-soil-100 text-xs font-semibold text-soil-800 cursor-pointer">
                  <Upload className="w-4 h-4" />
                  {t.uploadCsv}
                  <input type="file" accept=".csv,.xlsx,.xls" onChange={handleCsvUpload} className="hidden" />
                </label>
              </div>

              {/* Mode toggle */}
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => setInputMode("full")}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${
                    inputMode === "full"
                      ? "bg-soil-600 text-white border-soil-600"
                      : "bg-white text-slate-700 border-slate-300"
                  }`}
                >
                  {t.inputModeFull}
                </button>
                <button
                  type="button"
                  onClick={() => setInputMode("minimal")}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold border ${
                    inputMode === "minimal"
                      ? "bg-soil-600 text-white border-soil-600"
                      : "bg-white text-slate-700 border-slate-300"
                  }`}
                >
                  {t.inputModeMinimal}
                </button>
              </div>

              {/* Location & Crop */}
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.district}</label>
                  <select
                    value={district}
                    onChange={(e) => setDistrict(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    {(districts.length > 0 ? districts : [{ name: "Chitradurga", kn: "ಚಿತ್ರದುರ್ಗ", zone: "Central Dry Zone" }]).map((d) => (
                      <option key={d.name} value={d.name}>
                        {lang === "kn" ? d.kn : d.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.taluk}</label>
                  <input value={taluk} onChange={(e) => setTaluk(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.village}</label>
                  <input value={village} onChange={(e) => setVillage(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.crop}</label>
                  <select
                    value={cropCode}
                    onChange={(e) => setCropCode(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  >
                    {crops.map((c) => (
                      <option key={c.crop_code} value={c.crop_code}>
                        {lang === "kn" ? c.crop_name_kn : c.crop_name_en}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.farmSize}</label>
                  <input
                    type="number"
                    step="0.1"
                    min="0.1"
                    required
                    value={farmSize}
                    onChange={(e) => setFarmSize(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              {/* Core Minimal Parameters */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Organic Carbon (OC %)</label>
                  <input type="number" step="0.01" min="0.01" max="10" required value={oc} onChange={(e) => setOc(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">pH (3.0 – 11.0)</label>
                  <input type="number" step="0.01" min="3" max="11" required value={ph} onChange={(e) => setPh(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">EC (dS/m)</label>
                  <input type="number" step="0.01" min="0" max="20" required value={ec} onChange={(e) => setEc(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
              </div>

              {/* Full Lab Parameters */}
              {inputMode === "full" && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 border-t border-slate-100">
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">P (kg/ha)</label>
                    <input type="number" step="0.1" min="0" value={pVal} onChange={(e) => setPVal(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">K (kg/ha)</label>
                    <input type="number" step="0.1" min="0" value={kVal} onChange={(e) => setKVal(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">S (ppm)</label>
                    <input type="number" step="0.1" min="0" value={sVal} onChange={(e) => setSVal(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">Zn (ppm)</label>
                    <input type="number" step="0.01" min="0" value={znVal} onChange={(e) => setZnVal(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">Fe (ppm)</label>
                    <input type="number" step="0.01" min="0" value={feVal} onChange={(e) => setFeVal(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">B (ppm)</label>
                    <input type="number" step="0.01" min="0" value={bVal} onChange={(e) => setBVal(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">Cu (ppm)</label>
                    <input type="number" step="0.01" min="0" value={cuVal} onChange={(e) => setCuVal(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">Mn (ppm)</label>
                    <input type="number" step="0.01" min="0" value={mnVal} onChange={(e) => setMnVal(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm" />
                  </div>
                </div>
              )}

              {formError && <p className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg p-2.5">{formError}</p>}
              {formNotice && <p className="text-sm text-soil-800 bg-soil-50 border border-soil-200 rounded-lg p-2.5">{formNotice}</p>}

              <button
                type="submit"
                disabled={submitting}
                className="w-full sm:w-auto px-5 py-2.5 rounded-lg bg-soil-600 hover:bg-soil-700 text-white font-semibold text-sm disabled:opacity-60"
              >
                {submitting ? t.predicting : t.predictBtn}
              </button>
            </form>

            {activeResult && <PredictionResultView bundle={activeResult} lang={lang} />}
          </div>
        )}

        {tab === "reports" && (
          <div className="space-y-4">
            <h2 className="text-lg font-bold text-soil-900">{t.recentPredictions}</h2>
            {reports.length === 0 ? (
              <div className="bg-white rounded-xl border border-soil-200 p-6 text-sm text-slate-600">{t.noReportsYet}</div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {reports.map((b, idx) => (
                  <div
                    key={b.soil_report_id || b.local_id || idx}
                    onClick={() => {
                      setActiveResult(b);
                      setTab("dashboard");
                    }}
                    className="bg-white rounded-xl border border-soil-200 p-4 shadow-sm hover:border-soil-500 cursor-pointer transition"
                  >
                    <div className="flex justify-between items-start">
                      <div>
                        <p className="font-bold text-soil-900">
                          {b.input?.district || "Karnataka"} — {lang === "kn" ? b.advisory.crop_name_kn || b.advisory.crop_code : b.advisory.crop_name_en || b.advisory.crop_code}
                        </p>
                        <p className="text-xs text-slate-500">
                          OC: {b.input?.OC}% | pH: {b.input?.pH} | EC: {b.input?.EC} dS/m
                        </p>
                      </div>
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-soil-100 text-soil-800">
                        {b.prediction.predicted_status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-700 mt-2">
                      DAP: {b.advisory.fertilizer_kg_acre.DAP} kg/ac | Urea: {b.advisory.fertilizer_kg_acre.Urea} kg/ac | MOP: {b.advisory.fertilizer_kg_acre.MOP} kg/ac
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {tab === "models" && <ModelsEvaluationView lang={lang} />}

        {tab === "profile" && (
          <div className="space-y-5">
            <form onSubmit={handleSaveFarmer} className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm space-y-4">
              <h2 className="text-lg font-bold text-soil-900">{t.farmerProfileTitle}</h2>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.farmerName}</label>
                  <input required value={farmerName} onChange={(e) => setFarmerName(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.phone}</label>
                  <input value={farmerPhone} onChange={(e) => setFarmerPhone(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.village}</label>
                  <input value={farmerVillage} onChange={(e) => setFarmerVillage(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.district}</label>
                  <input value={farmerDistrict} onChange={(e) => setFarmerDistrict(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.farmSize}</label>
                  <input type="number" step="0.1" min="0.1" value={farmerAcres} onChange={(e) => setFarmerAcres(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.crop}</label>
                  <select value={farmerCrop} onChange={(e) => setFarmerCrop(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                    {crops.map((c) => (
                      <option key={c.crop_code} value={c.crop_code}>{lang === "kn" ? c.crop_name_kn : c.crop_name_en}</option>
                    ))}
                  </select>
                </div>
              </div>
              <button type="submit" className="px-4 py-2 rounded-lg bg-soil-600 hover:bg-soil-700 text-white text-sm font-semibold">
                {t.saveProfile}
              </button>
            </form>

            <div className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm">
              <h3 className="text-base font-bold text-soil-900 mb-3">{t.savedFarmers}</h3>
              <div className="space-y-2 text-sm">
                {farmers.map((f) => (
                  <div key={f.id} className="p-3 rounded-lg bg-soil-50 border border-soil-100 flex justify-between">
                    <div>
                      <p className="font-semibold text-soil-900">{f.name}</p>
                      <p className="text-xs text-slate-600">{f.village || "-"}, {f.district}</p>
                    </div>
                    <span className="text-xs text-soil-700 font-medium">{f.farms?.[0]?.size_acres ?? 1} ac</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {tab === "feedback" && (
          <div className="space-y-5">
            <form onSubmit={handleFeedbackSubmit} className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm space-y-4">
              <h2 className="text-lg font-bold text-soil-900">{t.feedbackTitle}</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.rating}</label>
                  <select value={fbRating} onChange={(e) => setFbRating(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                    {[5, 4, 3, 2, 1].map((n) => <option key={n} value={n}>{n} / 5</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">{t.helpfulQ}</label>
                  <select value={fbHelpful ? "yes" : "no"} onChange={(e) => setFbHelpful(e.target.value === "yes")} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                    <option value="yes">{t.yes}</option>
                    <option value="no">{t.no}</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">{t.comments}</label>
                <textarea rows={3} value={fbComments} onChange={(e) => setFbComments(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
              </div>
              <button type="submit" className="px-4 py-2 rounded-lg bg-soil-600 hover:bg-soil-700 text-white text-sm font-semibold">
                {t.submitFeedback}
              </button>
            </form>

            <div className="bg-white rounded-xl border border-soil-200 p-5 shadow-sm">
              <h3 className="text-base font-bold text-soil-900 mb-3">{t.recentFeedback}</h3>
              <div className="space-y-2 text-sm">
                {feedbackList.map((fb) => (
                  <div key={fb.id} className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex justify-between items-start">
                    <div>
                      <p className="font-semibold text-slate-800 flex items-center gap-1.5">
                        <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                        Rating: {fb.rating}/5 ({fb.language.toUpperCase()})
                      </p>
                      {fb.comments && <p className="text-slate-600 mt-1">{fb.comments}</p>}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

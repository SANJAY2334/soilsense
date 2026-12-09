import { useState } from "react";
import { ArrowLeft, Languages, LogIn, Sprout, UserPlus } from "lucide-react";
import type { Lang } from "../locales/translations";
import type { CropRDF, DistrictInfo, FarmerRecord } from "../types";
import { loginFarmer, registerFarmer } from "../services/api";

interface Props {
  lang: Lang;
  initialMode: "login" | "register";
  districts: DistrictInfo[];
  crops: CropRDF[];
  onToggleLang: () => void;
  onBackHome: () => void;
  onSuccess: (farmer: FarmerRecord, token: string) => void;
}

export function AuthPage({
  lang,
  initialMode,
  districts,
  crops,
  onToggleLang,
  onBackHome,
  onSuccess,
}: Props) {
  const isKn = lang === "kn";
  const [mode, setMode] = useState<"login" | "register">(initialMode);

  // Login fields
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");

  // Register fields
  const [name, setName] = useState("");
  const [district, setDistrict] = useState("Chitradurga");
  const [taluk, setTaluk] = useState("Hosadurga");
  const [village, setVillage] = useState("");
  const [farmSize, setFarmSize] = useState("2.0");
  const [primaryCrop, setPrimaryCrop] = useState("ragi");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === "login") {
        const res = await loginFarmer({ phone, password });
        onSuccess(res.farmer, res.access_token);
      } else {
        const res = await registerFarmer({
          name,
          phone,
          password,
          district,
          taluk: taluk || undefined,
          village: village || undefined,
          preferred_language: lang,
          farm_size_acres: parseFloat(farmSize) || 1.0,
          primary_crop_code: primaryCrop,
        });
        onSuccess(res.farmer, res.access_token);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-soil-50">
      <header className="bg-soil-700 text-white shadow-sm">
        <div className="max-w-4xl mx-auto px-4 py-3 flex items-center justify-between">
          <button
            type="button"
            onClick={onBackHome}
            className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-medium text-soil-100 hover:text-white"
          >
            <ArrowLeft className="w-4 h-4" />
            {isKn ? "ಮುಖಪುಟಕ್ಕೆ ಹಿಂತಿರುಗಿ" : "Back to Home"}
          </button>

          <div className="flex items-center gap-2">
            <Sprout className="w-5 h-5 text-soil-200" />
            <span className="font-bold text-sm sm:text-base">SoilSense</span>
          </div>

          <button
            type="button"
            onClick={onToggleLang}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-soil-800 hover:bg-soil-900 text-xs font-semibold border border-soil-500"
          >
            <Languages className="w-3.5 h-3.5" />
            {isKn ? "English" : "ಕನ್ನಡ"}
          </button>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center p-4">
        <div className="w-full max-w-md bg-white rounded-2xl border border-soil-200 shadow-sm p-6 space-y-5">
          {/* Mode Tabs */}
          <div className="grid grid-cols-2 gap-2 p-1 bg-soil-50 rounded-xl border border-soil-200">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError(null);
              }}
              className={`py-2 rounded-lg text-sm font-semibold inline-flex items-center justify-center gap-1.5 transition ${
                mode === "login" ? "bg-soil-600 text-white shadow-sm" : "text-slate-700 hover:bg-white"
              }`}
            >
              <LogIn className="w-4 h-4" />
              {isKn ? "ಸೈನ್ ಇನ್" : "Sign In"}
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError(null);
              }}
              className={`py-2 rounded-lg text-sm font-semibold inline-flex items-center justify-center gap-1.5 transition ${
                mode === "register" ? "bg-soil-600 text-white shadow-sm" : "text-slate-700 hover:bg-white"
              }`}
            >
              <UserPlus className="w-4 h-4" />
              {isKn ? "ನೋಂದಣಿ (Register)" : "Register"}
            </button>
          </div>

          <div>
            <h2 className="text-xl font-bold text-soil-900">
              {mode === "login"
                ? isKn
                  ? "ರೈತ ಖಾತೆಗೆ ಲಾಗಿನ್ ಆಗಿ"
                  : "Sign In to Your Farmer Account"
                : isKn
                ? "ಹೊಸ ರೈತ ಖಾತೆ ರಚಿಸಿ"
                : "Create a New Farmer Account"}
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              {mode === "login"
                ? isKn
                  ? "ನಿಮ್ಮ ದೂರವಾಣಿ ಸಂಖ್ಯೆ ಮತ್ತು ಪಾಸ್‌ವರ್ಡ್ ನಮೂದಿಸಿ."
                  : "Enter your registered phone number and password/PIN."
                : isKn
                ? "ನಿಮ್ಮ ಜಮೀನಿನ ವಿವರಗಳನ್ನು ಒಮ್ಮೆ ಉಳಿಸಿ, ವೇಗವಾಗಿ ಸಲಹೆ ಪಡೆಯಿರಿ."
                : "Save your farm location and crop once for faster soil advisories."}
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-3.5">
            {mode === "register" && (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {isKn ? "ರೈತರ ಹೆಸರು" : "Farmer Full Name"}
                </label>
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder={isKn ? "ಉದಾ: ರಮೇಶ್ ಗೌಡ" : "e.g., Ramesh Gowda"}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {isKn ? "ದೂರವಾಣಿ ಸಂಖ್ಯೆ" : "Phone Number"}
              </label>
              <input
                required
                minLength={6}
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="9876543210"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {isKn ? "ಪಾಸ್‌ವರ್ಡ್ / ಪಿನ್ (ಕನಿಷ್ಠ 4 ಅಕ್ಷರ)" : "Password / PIN (min 4 chars)"}
              </label>
              <input
                required
                type="password"
                minLength={4}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            {mode === "register" && (
              <>
                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {isKn ? "ಜಿಲ್ಲೆ" : "District"}
                    </label>
                    <select
                      value={district}
                      onChange={(e) => setDistrict(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                    >
                      {(districts.length > 0
                        ? districts
                        : [{ name: "Chitradurga", kn: "ಚಿತ್ರದುರ್ಗ", zone: "Central Dry Zone" }]
                      ).map((d) => (
                        <option key={d.name} value={d.name}>
                          {isKn ? d.kn : d.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {isKn ? "ತಾಲೂಕು" : "Taluk"}
                    </label>
                    <input
                      value={taluk}
                      onChange={(e) => setTaluk(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-2.5">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {isKn ? "ಗ್ರಾಮ" : "Village"}
                    </label>
                    <input
                      value={village}
                      onChange={(e) => setVillage(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {isKn ? "ಎಕರೆ" : "Acres"}
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      min="0.1"
                      required
                      value={farmSize}
                      onChange={(e) => setFarmSize(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      {isKn ? "ಮುಖ್ಯ ಬೆಳೆ" : "Crop"}
                    </label>
                    <select
                      value={primaryCrop}
                      onChange={(e) => setPrimaryCrop(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-2 py-2 text-sm"
                    >
                      {(crops.length > 0
                        ? crops
                        : [{ crop_code: "ragi", crop_name_en: "Ragi", crop_name_kn: "ರಾಗಿ" } as CropRDF]
                      ).map((c) => (
                        <option key={c.crop_code} value={c.crop_code}>
                          {isKn ? c.crop_name_kn : c.crop_name_en}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </>
            )}

            {error && (
              <p className="text-xs sm:text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg p-2.5">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-xl bg-soil-600 hover:bg-soil-700 text-white font-semibold text-sm disabled:opacity-60"
            >
              {loading
                ? isKn
                  ? "ದಯವಿಟ್ಟು ಕಾಯಿರಿ..."
                  : "Please wait..."
                : mode === "login"
                ? isKn
                  ? "ಸೈನ್ ಇನ್ ಆಗಿ"
                  : "Sign In"
                : isKn
                ? "ಖಾತೆ ರಚಿಸಿ ಮತ್ತು ಮುಂದುವರಿಯಿರಿ"
                : "Create Account & Continue"}
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}

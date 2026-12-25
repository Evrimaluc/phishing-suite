import { useEffect, useState, useCallback } from "react";
import Header from "./components/Header.jsx";
import ResultSection from "./components/ResultSection.jsx";
import HistorySection from "./components/HistorySection.jsx";
import EducationalSection from "./components/EducationalSection.jsx";
import {
  APP_LINKS,
  fetchHealth,
  fetchModelInfo,
  fetchHistory,
  predictUrl,
} from "./services/api.js";

const PRESETS = [
  {
    label: "paypal-secure-login.verify...",
    url: "http://paypal-secure-login.verify-account-update.com/webscr?cmd=login",
    variant: "risk",
  },
  {
    label: "192.168.1.45/update.exe",
    url: "http://192.168.1.45/wp-content/admin/update.exe",
    variant: "risk",
  },
  {
    label: "turkiye.gov.tr",
    url: "https://www.turkiye.gov.tr",
    variant: "safe",
  },
];

export default function App() {
  const [urlInput, setUrlInput] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [health, setHealth] = useState(null);
  const [modelInfo, setModelInfo] = useState(null);
  const [history, setHistory] = useState([]);

  const loadHistory = useCallback(async () => {
    try {
      const data = await fetchHistory(6);
      setHistory(data.items || []);
    } catch {
      // Geçmiş yüklenemezse ana taramayı engelleme
    }
  }, []);

  const runAnalysis = useCallback(
    async (targetUrl) => {
      const cleaned = (targetUrl || "").trim();
      if (cleaned.length < 3) {
        setError("Lütfen geçerli bir bağlantı (en az 3 karakter) girin.");
        return;
      }

      setLoading(true);
      setError("");
      try {
        const data = await predictUrl(cleaned);
        setResult(data);
        loadHistory();
      } catch (err) {
        setError(err.message || "Analiz sırasında beklenmeyen bir hata oluştu.");
      } finally {
        setLoading(false);
      }
    },
    [loadHistory]
  );

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth({ status: "offline", model_loaded: false, db_connected: false }));

    fetchModelInfo()
      .then(setModelInfo)
      .catch(() => {});

    loadHistory();

    // Portaldan (Proje 3) ?url=... veya ?input=... ile gelindiyse otomatik analiz et
    const params = new URLSearchParams(window.location.search);
    const incoming = params.get("url") || params.get("input");
    if (incoming) {
      setUrlInput(incoming);
      runAnalysis(incoming);
    }
  }, [loadHistory, runAnalysis]);

  const handleSubmit = (e) => {
    e.preventDefault();
    runAnalysis(urlInput);
  };

  const handlePreset = (presetUrl) => {
    setUrlInput(presetUrl);
    runAnalysis(presetUrl);
  };

  const isOnline = health?.status === "ok" && health?.model_loaded;

  return (
    <div
      id="top"
      className="relative min-h-screen flex flex-col justify-between bg-gradient-to-b from-ice-blue via-light-surface to-gold-mist overflow-hidden"
    >
      {/* Subtle Gold Dust Sprinkle & Sparkles at Bottom */}
      <svg
        className="pointer-events-none absolute inset-x-0 bottom-0 w-full h-72 text-gold-accent opacity-55 z-0"
        viewBox="0 0 1280 256"
        fill="none"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <circle cx="84" cy="210" r="2.5" fill="currentColor" opacity="0.65" />
        <circle cx="142" cy="182" r="1.8" fill="currentColor" opacity="0.5" />
        <circle cx="215" cy="232" r="3.2" fill="currentColor" opacity="0.75" />
        <circle cx="298" cy="196" r="2" fill="currentColor" opacity="0.55" />
        <circle cx="376" cy="224" r="2.5" fill="currentColor" opacity="0.6" />
        <circle cx="445" cy="168" r="1.8" fill="currentColor" opacity="0.45" />
        <circle cx="518" cy="238" r="3" fill="currentColor" opacity="0.7" />
        <circle cx="610" cy="204" r="2" fill="currentColor" opacity="0.5" />
        <circle cx="695" cy="228" r="2.6" fill="currentColor" opacity="0.65" />
        <circle cx="772" cy="176" r="1.8" fill="currentColor" opacity="0.45" />
        <circle cx="848" cy="218" r="3.2" fill="currentColor" opacity="0.75" />
        <circle cx="924" cy="192" r="2" fill="currentColor" opacity="0.55" />
        <circle cx="1012" cy="234" r="2.8" fill="currentColor" opacity="0.7" />
        <circle cx="1096" cy="186" r="1.8" fill="currentColor" opacity="0.5" />
        <circle cx="1174" cy="216" r="3" fill="currentColor" opacity="0.7" />
        <circle cx="1236" cy="198" r="2" fill="currentColor" opacity="0.55" />
        <path
          d="M180 198L182 204L188 206L182 208L180 214L178 208L172 206L178 204Z"
          fill="currentColor"
          opacity="0.65"
        />
        <path
          d="M560 184L562 190L568 192L562 194L560 200L558 194L552 192L558 190Z"
          fill="currentColor"
          opacity="0.55"
        />
        <path
          d="M968 206L970 212L976 214L970 216L968 222L966 216L960 214L966 212Z"
          fill="currentColor"
          opacity="0.65"
        />
        <path
          d="M1140 174L1142 180L1148 182L1142 184L1140 190L1138 184L1132 182L1138 180Z"
          fill="currentColor"
          opacity="0.5"
        />
      </svg>

      <Header health={health} />

      <main className="relative z-10 flex-1 w-full max-w-5xl mx-auto px-gutter-lg md:px-page-margin py-gutter-xl flex flex-col gap-gutter-xl">
        {/* Contextual Breadcrumb & Endpoint Bar */}
        <div className="flex flex-wrap items-center justify-between gap-gutter-md">
          <div className="flex items-center gap-gutter-md">
            {APP_LINKS.portalUrl && (
              <a
                href={APP_LINKS.portalUrl}
                className="inline-flex items-center justify-center gap-gutter-xs px-gutter-md py-gutter-sm rounded-md bg-light-surface-container-lowest/95 text-light-on-surface border border-light-outline-variant shadow-sm font-label text-label-lg transition-colors duration-state-change ease-state-change hover:bg-light-surface-container-low"
              >
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  arrow_back
                </span>
                <span>Portala Dön</span>
              </a>
            )}
            <div>
              <h1 className="font-headline text-headline-lg text-light-on-surface">
                URL Analiz Et
              </h1>
              <p className="font-body text-body-md text-light-on-surface-variant">
                Proje A • 525 Öznitelikli Makine Öğrenmesi URL Tehdit Taraması
                {modelInfo?.metrics?.f1_macro
                  ? ` (F1: ${(modelInfo.metrics.f1_macro * 100).toFixed(2)}%)`
                  : ""}
              </p>
            </div>
          </div>

          <span className="shrink-0 inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-full bg-pine-tint text-light-primary border border-light-outline-variant font-mono text-mono-sm">
            <span
              className={`inline-block w-2 h-2 rounded-full ${
                isOnline ? "bg-success" : "bg-light-secondary"
              }`}
              aria-hidden="true"
            />
            <span>{APP_LINKS.apiHostLabel}</span>
          </span>
        </div>

        {/* URL Input Card */}
        <section className="bg-light-surface-container-lowest/95 backdrop-blur-sm border border-light-outline-variant border-t-2 border-t-gold-accent/70 rounded-xl p-gutter-xl shadow-md flex flex-col gap-gutter-lg">
          <div className="flex flex-wrap items-center justify-between gap-gutter-sm border-b border-light-outline-variant pb-gutter-md">
            <div className="flex items-center gap-gutter-sm">
              <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-pine-tint text-light-primary">
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  travel_explore
                </span>
              </span>
              <span className="font-title text-title-md text-light-on-surface">
                Bağlantı Tarama Motoru
              </span>
            </div>
            <span className="font-mono text-mono-sm text-light-on-surface-variant">
              25 Lexical • 500 TF-IDF • {modelInfo?.model_name || "XGBoost"}
            </span>
          </div>

          <form
            onSubmit={handleSubmit}
            className="flex flex-col md:flex-row items-stretch md:items-end gap-gutter-md"
          >
            <label className="flex-1 flex flex-col gap-gutter-xs">
              <span className="font-label text-label-lg text-light-on-surface">
                İncelenecek Bağlantı (URL)
              </span>
              <div className="relative flex items-center">
                <span
                  className="absolute left-gutter-md text-light-on-surface-variant pointer-events-none"
                  aria-hidden="true"
                >
                  <span className="material-symbols-outlined text-title-lg">link</span>
                </span>
                <input
                  type="text"
                  value={urlInput}
                  onChange={(e) => setUrlInput(e.target.value)}
                  placeholder="https://ornek-baglanti.com/giris"
                  className="w-full pl-11 pr-gutter-md py-gutter-sm rounded-md bg-light-surface-container-low border border-light-outline-variant font-mono text-mono-md text-light-on-surface placeholder:text-light-on-surface-variant focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none"
                />
              </div>
            </label>

            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-gutter-md rounded-md bg-light-primary text-light-on-primary font-label text-label-lg transition-colors duration-state-change ease-state-change hover:bg-light-primary-container disabled:opacity-60 disabled:cursor-wait focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary focus-visible:ring-offset-2 shrink-0"
            >
              <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                {loading ? "progress_activity" : "search_check"}
              </span>
              <span>{loading ? "Analiz Ediliyor..." : "URL Analiz Et"}</span>
            </button>
          </form>

          {error && (
            <div
              role="alert"
              className="p-gutter-md rounded-md bg-light-error-container text-light-on-error-container border border-light-secondary/30 font-body text-body-md flex items-center gap-gutter-sm"
            >
              <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                error
              </span>
              <span>{error}</span>
            </div>
          )}

          {/* Sample Presets */}
          <div className="flex flex-wrap items-center gap-gutter-sm pt-gutter-xs">
            <span className="font-label text-label-sm text-light-on-surface-variant">
              Örnek test bağlantıları:
            </span>
            {PRESETS.map((p) => (
              <button
                key={p.url}
                type="button"
                disabled={loading}
                onClick={() => handlePreset(p.url)}
                className={`px-gutter-md py-gutter-xs rounded-full font-mono text-mono-sm hover:opacity-90 transition-opacity duration-state-change ${
                  p.variant === "safe"
                    ? "bg-success-container text-on-success-container"
                    : "bg-light-secondary-container text-light-on-secondary-container"
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
        </section>

        {/* Live ML Analysis Result */}
        <ResultSection result={result} />

        {/* Live MongoDB Recent Scans */}
        <HistorySection history={history} onSelectUrl={handlePreset} />

        {/* Educational Guide */}
        <EducationalSection />
      </main>

      {/* Shared App Shell Footer */}
      <footer className="relative z-10 w-full border-t border-light-outline-variant bg-light-surface-container-lowest/90">
        <div className="max-w-5xl mx-auto px-gutter-lg md:px-page-margin py-gutter-lg flex flex-wrap items-center justify-between gap-gutter-md">
          <p className="font-body text-body-md text-light-on-surface-variant">
            is it phishing • URL Tehdit Analizi (Proje A)
          </p>
          <div className="flex items-center gap-gutter-sm">
            <span
              className={`inline-block w-2 h-2 rounded-full ${
                isOnline ? "bg-success" : "bg-light-secondary"
              }`}
              aria-hidden="true"
            />
            <span className="font-mono text-mono-sm text-light-on-surface-variant">
              {isOnline
                ? `${health.node} • ${health.db_connected ? "MongoDB Aktif" : "DB Pasif"}`
                : "API Bağlantısı Kontrol Ediliyor..."}
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}
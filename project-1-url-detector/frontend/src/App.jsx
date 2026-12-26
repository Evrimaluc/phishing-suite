import { useEffect, useState, useCallback } from "react";
import Header from "./components/Header.jsx";
import ResultSection from "./components/ResultSection.jsx";
import HistorySection from "./components/HistorySection.jsx";
import EducationalSection from "./components/EducationalSection.jsx";
import {
  APP_LINKS,
  fetchHealth,
  fetchHistory,
  predictUrl,
} from "./services/api.js";

const PRESETS = [
  {
    url: "https://www.google.com",
    description: "Güvenli (Benign) — Doğrulanmış standart web adresi",
  },
  {
    url: "https://support.apple.com.account-unlock-id.net/verify",
    description: "Oltalama (Phishing) — Alt alan adı üzerinden marka taklidi",
  },
  {
    url: "http://192.168.1.45/wp-content/admin/update.exe",
    description: "Zararlı Yazılım (Malware) — Doğrudan IP ve çalıştırılabilir dosya",
  },
  {
    url: "http://www.local-sports-club.org/index.php?option=com_users&view=profile&id=12",
    description: "Site Tahribatı (Defacement) — Eski CMS sorgu örüntüsü",
  },
];

export default function App() {
  const [urlInput, setUrlInput] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [health, setHealth] = useState(null);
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
        setError("Lütfen en az 3 karakterden oluşan geçerli bir URL girin.");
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

    loadHistory();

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

      <main className="relative z-10 flex-1 w-full max-w-5xl mx-auto px-gutter-lg md:px-page-margin py-8 sm:py-12 flex flex-col gap-gutter-xl">
        {/* Hero Heading */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-start gap-4">
            {APP_LINKS.portalUrl && (
              <a
                href={APP_LINKS.portalUrl}
                className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-lg bg-light-surface-container-lowest/95 text-light-on-surface border border-light-outline-variant border-t-2 border-t-gold-accent/70 shadow-sm font-label text-base font-medium transition-colors duration-state-change ease-state-change hover:bg-light-surface-container-low"
              >
                <span className="material-symbols-outlined text-xl" aria-hidden="true">
                  arrow_back
                </span>
                <span>Portala Dön</span>
              </a>
            )}
            <div className="flex flex-col gap-2">
              <h1 className="font-headline text-3xl sm:text-4xl font-bold text-light-on-surface tracking-tight">
                URL Tehdit Analizi
              </h1>
              <p className="font-body text-base sm:text-lg text-light-on-surface-variant max-w-2xl leading-relaxed">
                Şüpheli bağlantıları ziyaret etmeden önce oltalama, zararlı yazılım ve site tahribatı risklerine karşı gerçek zamanlı olarak inceleyin.
              </p>
            </div>
          </div>
        </div>

        {/* URL Input Card */}
        <section className="bg-light-surface-container-lowest/95 backdrop-blur-sm border border-light-outline-variant border-t-2 border-t-gold-accent/75 rounded-xl p-6 sm:p-8 shadow-md flex flex-col gap-6">
          <div className="flex items-center gap-3 border-b border-gold-accent/35 pb-4">
            <span className="inline-flex items-center justify-center w-10 h-10 rounded-lg bg-pine-tint text-light-primary border border-gold-accent/30">
              <span className="material-symbols-outlined text-2xl" aria-hidden="true">
                travel_explore
              </span>
            </span>
            <div>
              <h2 className="font-headline text-xl sm:text-2xl font-bold text-light-on-surface">
                Bağlantı Tarama Motoru
              </h2>
            </div>
          </div>

          <form
            onSubmit={handleSubmit}
            className="flex flex-col md:flex-row items-stretch md:items-end gap-4"
          >
            <label className="flex-1 flex flex-col gap-2">
              <span className="font-label text-base font-semibold text-light-on-surface">
                İncelenecek Bağlantı (URL)
              </span>
              <div className="relative flex items-center">
                <span
                  className="absolute left-3.5 text-light-on-surface-variant pointer-events-none"
                  aria-hidden="true"
                >
                  <span className="material-symbols-outlined text-xl">link</span>
                </span>
                <input
                  type="text"
                  value={urlInput}
                  onChange={(e) => setUrlInput(e.target.value)}
                  placeholder="https://ornek-alan-adi.com/giris"
                  className="w-full pl-11 pr-4 py-3.5 rounded-lg bg-light-surface-container-low border border-light-outline-variant font-mono text-base text-light-on-surface placeholder:text-light-on-surface-variant focus:border-gold-accent focus:ring-2 focus:ring-gold-accent/25 focus:outline-none"
                />
              </div>
            </label>

            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-lg bg-light-primary text-light-on-primary font-label text-base sm:text-lg font-semibold transition-colors duration-state-change ease-state-change hover:bg-light-primary-container disabled:opacity-60 disabled:cursor-wait focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary focus-visible:ring-offset-2 shrink-0"
            >
              <span className="material-symbols-outlined text-xl" aria-hidden="true">
                {loading ? "progress_activity" : "search_check"}
              </span>
              <span>{loading ? "Analiz Ediliyor..." : "Bağlantıyı Analiz Et"}</span>
            </button>
          </form>

          {error && (
            <div
              role="alert"
              className="p-4 rounded-lg bg-light-error-container text-light-on-error-container border border-light-secondary/30 border-t-2 border-t-gold-accent/70 font-body text-base flex items-center gap-2.5"
            >
              <span className="material-symbols-outlined text-xl" aria-hidden="true">
                error
              </span>
              <span>{error}</span>
            </div>
          )}

          {/* Neutral Stacked Sample Presets */}
          <div className="flex flex-col gap-2.5 pt-4 border-t border-gold-accent/35">
            <span className="font-label text-sm font-semibold text-light-on-surface-variant">
              Örnek Test Bağlantıları
            </span>
            <div className="flex flex-col divide-y divide-gold-accent/25 rounded-lg border border-gold-accent/35 bg-light-surface-container-low/50 overflow-hidden">
              {PRESETS.map((p) => (
                <button
                  key={p.url}
                  type="button"
                  disabled={loading}
                  onClick={() => handlePreset(p.url)}
                  className="w-full text-left px-4 py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1.5 sm:gap-4 transition-colors duration-state-change hover:bg-light-surface-container-lowest disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-light-primary"
                >
                  <span className="font-mono text-xs sm:text-sm text-light-on-surface truncate">
                    {p.url}
                  </span>
                  <span className="font-body text-xs sm:text-sm text-light-on-surface-variant shrink-0">
                    {p.description}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </section>

        {/* Live ML Analysis Result */}
        <ResultSection result={result} />

        {/* Live Recent Scans */}
        <HistorySection history={history} onSelectUrl={handlePreset} />

        {/* Educational Guide */}
        <EducationalSection />
      </main>

      {/* Clean Footer */}
      <footer className="relative z-10 w-full border-t-2 border-t-gold-accent/60 bg-light-surface-container-lowest/90">
        <div className="max-w-5xl mx-auto px-gutter-lg md:px-page-margin py-5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <img
              src="/fish-logo.png"
              alt=""
              aria-hidden="true"
              className="w-7 h-7 object-contain mix-blend-multiply"
            />
            <p className="font-body text-base font-medium text-light-on-surface-variant">
              Is It Phishing? • URL Tehdit Analizi
            </p>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={`inline-block w-2.5 h-2.5 rounded-full ${
                isOnline ? "bg-success" : "bg-light-secondary"
              }`}
              aria-hidden="true"
            />
            <span className="font-label text-sm font-medium text-light-on-surface-variant">
              {isOnline ? "Sistem Çevrimiçi" : "Bağlantı Kontrol Ediliyor..."}
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}
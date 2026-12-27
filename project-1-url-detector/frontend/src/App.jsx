import { useEffect, useState, useCallback, useRef } from "react";
import Header from "./components/Header.jsx";
import ResultSection from "./components/ResultSection.jsx";
import HistorySection from "./components/HistorySection.jsx";
import EducationalSection from "./components/EducationalSection.jsx";
import {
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
  const resultRef = useRef(null);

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

  useEffect(() => {
    if (!result || !resultRef.current) return;
    const timer = setTimeout(() => {
      resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 60);
    return () => clearTimeout(timer);
  }, [result]);
  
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
      className="relative min-h-screen flex flex-col justify-between overflow-x-hidden"
    >
      {/* Fixed Viewport Gold Gradient & Sparkles (Matches Homepage Vibrancy) */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 z-0 bg-gradient-to-b from-ice-blue via-light-surface via-50% to-gold-mist overflow-hidden"
      >
        <svg
          className="absolute inset-x-0 bottom-0 w-full h-[78vh] min-h-[480px] text-gold-accent opacity-85"
          viewBox="0 0 1280 560"
          fill="none"
          preserveAspectRatio="xMidYMax slice"
        >
          <circle cx="52" cy="88" r="2.2" fill="currentColor" opacity="0.45" />
          <circle cx="118" cy="148" r="2.8" fill="currentColor" opacity="0.55" />
          <circle cx="195" cy="96" r="1.8" fill="currentColor" opacity="0.4" />
          <circle cx="1085" cy="108" r="2" fill="currentColor" opacity="0.45" />
          <circle cx="1164" cy="156" r="2.8" fill="currentColor" opacity="0.6" />
          <circle cx="1232" cy="82" r="2.2" fill="currentColor" opacity="0.45" />

          <circle cx="78" cy="242" r="3" fill="currentColor" opacity="0.65" />
          <circle cx="158" cy="296" r="2.2" fill="currentColor" opacity="0.55" />
          <circle cx="242" cy="230" r="2.5" fill="currentColor" opacity="0.5" />
          <circle cx="388" cy="284" r="2" fill="currentColor" opacity="0.45" />
          <circle cx="892" cy="272" r="2.2" fill="currentColor" opacity="0.45" />
          <circle cx="1032" cy="236" r="2.6" fill="currentColor" opacity="0.55" />
          <circle cx="1126" cy="294" r="3.2" fill="currentColor" opacity="0.7" />
          <circle cx="1214" cy="248" r="2.4" fill="currentColor" opacity="0.6" />

          <circle cx="44" cy="396" r="2.8" fill="currentColor" opacity="0.7" />
          <circle cx="126" cy="462" r="3.4" fill="currentColor" opacity="0.8" />
          <circle cx="218" cy="512" r="2.4" fill="currentColor" opacity="0.65" />
          <circle cx="286" cy="404" r="2.2" fill="currentColor" opacity="0.6" />
          <circle cx="372" cy="498" r="3.2" fill="currentColor" opacity="0.75" />
          <circle cx="458" cy="436" r="2" fill="currentColor" opacity="0.55" />
          <circle cx="546" cy="518" r="2.8" fill="currentColor" opacity="0.75" />
          <circle cx="628" cy="468" r="2.4" fill="currentColor" opacity="0.65" />
          <circle cx="724" cy="514" r="3.4" fill="currentColor" opacity="0.8" />
          <circle cx="816" cy="428" r="2.2" fill="currentColor" opacity="0.6" />
          <circle cx="904" cy="506" r="2.8" fill="currentColor" opacity="0.75" />
          <circle cx="996" cy="414" r="2.4" fill="currentColor" opacity="0.65" />
          <circle cx="1078" cy="484" r="3.4" fill="currentColor" opacity="0.85" />
          <circle cx="1162" cy="432" r="2.4" fill="currentColor" opacity="0.7" />
          <circle cx="1238" cy="508" r="3" fill="currentColor" opacity="0.8" />

          <path d="M68 122 Q68 132 78 132 Q68 132 68 142 Q68 132 58 132 Q68 132 68 122 Z" fill="currentColor" opacity="0.65" />
          <path d="M1208 106 Q1208 117 1219 117 Q1208 117 1208 128 Q1208 117 1197 117 Q1208 117 1208 106 Z" fill="currentColor" opacity="0.7" />
          <path d="M138 238 Q138 252 152 252 Q138 252 138 266 Q138 252 124 252 Q138 252 138 238 Z" fill="currentColor" opacity="0.75" />
          <path d="M1146 210 Q1146 226 1162 226 Q1146 226 1146 242 Q1146 226 1130 226 Q1146 226 1146 210 Z" fill="currentColor" opacity="0.8" />
          <path d="M212 346 Q212 356 222 356 Q212 356 212 366 Q212 356 202 356 Q212 356 212 346 Z" fill="currentColor" opacity="0.7" />
          <path d="M1058 332 Q1058 343 1069 343 Q1058 343 1058 354 Q1058 343 1047 343 Q1058 343 1058 332 Z" fill="currentColor" opacity="0.75" />
          <path d="M84 432 Q84 446 98 446 Q84 446 84 460 Q84 446 70 446 Q84 446 84 432 Z" fill="currentColor" opacity="0.85" />
          <path d="M312 456 Q312 472 328 472 Q312 472 312 488 Q312 472 296 472 Q312 472 312 456 Z" fill="currentColor" opacity="0.85" />
          <path d="M492 474 Q492 485 503 485 Q492 485 492 496 Q492 485 481 485 Q492 485 492 474 Z" fill="currentColor" opacity="0.75" />
          <path d="M652 438 Q652 452 666 452 Q652 452 652 466 Q652 452 638 452 Q652 452 652 438 Z" fill="currentColor" opacity="0.8" />
          <path d="M824 468 Q824 480 836 480 Q824 480 824 492 Q824 480 812 480 Q824 480 824 468 Z" fill="currentColor" opacity="0.8" />
          <path d="M972 452 Q972 468 988 468 Q972 468 972 484 Q972 468 956 468 Q972 468 972 452 Z" fill="currentColor" opacity="0.9" />
          <path d="M1196 444 Q1196 460 1212 460 Q1196 460 1196 476 Q1196 460 1180 460 Q1196 460 1196 444 Z" fill="currentColor" opacity="0.85" />
        </svg>
      </div>

      <Header health={health} />

      <main className="relative z-10 flex-1 w-full max-w-5xl mx-auto px-gutter-lg md:px-page-margin py-8 sm:py-12 flex flex-col gap-gutter-xl">
        {/* Hero Heading */}
        <section
          aria-label="URL Tehdit Analizi"
          className="relative overflow-hidden rounded-2xl bg-light-primary text-light-on-primary border border-gold-accent/45 border-t-2 border-t-gold-accent/85 p-6 sm:p-8 shadow-lg"
        >
          <svg
            className="pointer-events-none absolute -right-4 -bottom-10 w-44 h-44 text-gold-accent opacity-20"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="0.9"
            aria-hidden="true"
          >
            <path d="M12 2L4 5.5V11.5C4 16.8 7.4 21.6 12 23C16.6 21.6 20 16.8 20 11.5V5.5L12 2Z" />
          </svg>

          <div className="relative z-10 flex flex-col gap-2 max-w-2xl">
            <h1 className="font-headline text-3xl sm:text-4xl font-bold text-white tracking-tight">
              URL Tehdit Analizi
            </h1>
            <p className="font-body text-sm sm:text-base text-white/80 leading-relaxed">
              Şüpheli bağlantıları ziyaret etmeden önce oltalama, zararlı yazılım ve site tahribatı
              risklerine karşı gerçek zamanlı olarak inceleyin.
            </p>
          </div>
        </section>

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
        {result && (
          <div ref={resultRef} className="scroll-mt-2">
            <ResultSection result={result} />
          </div>
        )}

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
import { APP_LINKS } from "../services/api";

export default function Header({ health }) {
  const isOnline = health?.status === "ok" && health?.model_loaded;

  return (
    <header className="w-full border-t-2 border-t-gold-accent border-b border-b-gold-accent/35 bg-light-surface-container-lowest/95 backdrop-blur-md sticky top-0 z-20">
      <div className="max-w-5xl mx-auto px-gutter-lg md:px-page-margin py-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <a
            href={APP_LINKS.portalUrl || "#top"}
            className="flex items-center gap-3 text-light-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary rounded-md"
          >
            <span className="inline-flex items-center justify-center w-11 h-11 rounded-lg bg-light-primary text-gold-mist border border-gold-accent/50 shadow-sm">
              <span
                className="material-symbols-outlined text-2xl"
                style={{ fontVariationSettings: "'FILL' 1" }}
                aria-hidden="true"
              >
                shield_lock
              </span>
            </span>
            <span className="font-headline text-2xl sm:text-3xl font-bold text-light-on-surface tracking-tight leading-none">
              SafeToClick
            </span>
          </a>

          <span
            role="status"
            className="shrink-0 inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-gold-tint text-light-on-tertiary-container border border-gold-accent/40 font-label text-sm font-medium"
          >
            <span
              className={`inline-block w-2 h-2 rounded-full ${
                isOnline ? "bg-success" : "bg-light-tertiary"
              }`}
              aria-hidden="true"
            />
            <span>{isOnline ? "Aktif" : "Bağlanıyor"}</span>
          </span>
        </div>

        <nav aria-label="Ana menü" className="flex items-center gap-1.5 sm:gap-2">
          {APP_LINKS.portalUrl ? (
            <a
              href={APP_LINKS.portalUrl}
              className="px-4 py-2.5 rounded-lg text-light-on-surface-variant hover:text-light-on-surface hover:bg-light-surface-container-low font-label text-base sm:text-lg font-semibold transition-colors duration-state-change ease-state-change"
            >
              Portal
            </a>
          ) : (
            <span
              title="Yakında"
              className="px-4 py-2.5 rounded-lg text-light-outline font-label text-base sm:text-lg font-semibold cursor-not-allowed opacity-55"
            >
              Portal
            </span>
          )}

          <a
            href="#top"
            aria-current="page"
            className="px-4 py-2.5 rounded-lg bg-pine-tint text-light-primary font-label text-base sm:text-lg font-semibold transition-colors duration-state-change ease-state-change"
          >
            URL Analiz Et
          </a>

          {APP_LINKS.emailAppUrl ? (
            <a
              href={APP_LINKS.emailAppUrl}
              className="px-4 py-2.5 rounded-lg text-light-on-surface-variant hover:text-light-on-surface hover:bg-light-surface-container-low font-label text-base sm:text-lg font-semibold transition-colors duration-state-change ease-state-change"
            >
              E-posta Analiz Et
            </a>
          ) : (
            <span
              title="Yakında"
              className="px-4 py-2.5 rounded-lg text-light-outline font-label text-base sm:text-lg font-semibold cursor-not-allowed opacity-55"
            >
              E-posta Analiz Et
            </span>
          )}
        </nav>
      </div>
    </header>
  );
}
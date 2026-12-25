import { APP_LINKS } from "../services/api";

export default function Header({ health }) {
  const isOnline = health?.status === "ok" && health?.model_loaded;

  return (
    <header className="w-full border-t-2 border-t-gold-accent border-b border-b-gold-accent/35 bg-light-surface-container-lowest/90 backdrop-blur-md sticky top-0 z-20">
      <div className="max-w-5xl mx-auto px-gutter-lg md:px-page-margin py-gutter-md flex flex-wrap items-center justify-between gap-gutter-md">
        <div className="flex items-center gap-gutter-md">
          <a
            href={APP_LINKS.portalUrl || "#top"}
            className="flex items-center gap-gutter-sm text-light-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary rounded-md"
          >
            <span className="inline-flex items-center justify-center w-9 h-9 rounded-md bg-light-primary text-gold-mist border border-gold-accent/50 shadow-sm">
              <span
                className="material-symbols-outlined text-title-lg"
                style={{ fontVariationSettings: "'FILL' 1" }}
                aria-hidden="true"
              >
                shield_lock
              </span>
            </span>
            <span className="font-headline text-title-lg text-light-on-surface tracking-tight">
              is it phishing
            </span>
          </a>

          <span
            role="status"
            className="shrink-0 inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-full bg-gold-tint text-light-on-tertiary-container border border-gold-accent/40 font-label text-label-sm"
          >
            <span
              className="material-symbols-outlined text-body-md text-light-tertiary"
              aria-hidden="true"
            >
              verified_user
            </span>
            <span>{isOnline ? `${health.model_name} • Canlı` : "7/24 Koruma"}</span>
          </span>
        </div>

        <nav aria-label="Ana menü" className="flex items-center gap-gutter-xs sm:gap-gutter-sm">
          {APP_LINKS.portalUrl ? (
            <a
              href={APP_LINKS.portalUrl}
              className="px-gutter-md py-gutter-sm rounded-md text-light-on-surface-variant hover:text-light-on-surface hover:bg-light-surface-container-low font-label text-label-lg transition-colors duration-state-change ease-state-change"
            >
              Portal
            </a>
          ) : (
            <span
              title="Birleştirici portal (Proje 3) yayına alındığında aktif olacak"
              className="px-gutter-md py-gutter-sm rounded-md text-light-outline font-label text-label-lg cursor-not-allowed opacity-60"
            >
              Portal
            </span>
          )}

          <a
            href="#top"
            aria-current="page"
            className="px-gutter-md py-gutter-sm rounded-md bg-pine-tint text-light-primary font-label text-label-lg transition-colors duration-state-change ease-state-change"
          >
            URL Analiz Et
          </a>

          {APP_LINKS.emailAppUrl ? (
            <a
              href={APP_LINKS.emailAppUrl}
              className="px-gutter-md py-gutter-sm rounded-md text-light-on-surface-variant hover:text-light-on-surface hover:bg-light-surface-container-low font-label text-label-lg transition-colors duration-state-change ease-state-change"
            >
              E-posta Analiz Et
            </a>
          ) : (
            <span
              title="E-posta modülü (Proje 2) yayına alındığında aktif olacak"
              className="px-gutter-md py-gutter-sm rounded-md text-light-outline font-label text-label-lg cursor-not-allowed opacity-60"
            >
              E-posta Analiz Et
            </span>
          )}
        </nav>
      </div>
    </header>
  );
}
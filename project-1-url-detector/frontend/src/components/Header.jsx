import { APP_LINKS } from "../services/api";

export default function Header({ health }) {
  const isOnline = health?.status === "ok" && health?.model_loaded;

  return (
    <header className="w-full border-t-2 border-t-gold-accent border-b border-b-gold-accent/45 bg-light-surface-container-lowest/95 backdrop-blur-md sticky top-0 z-20">
      <div className="max-w-5xl mx-auto px-gutter-lg md:px-page-margin py-3.5 flex flex-wrap items-center justify-between gap-3 sm:gap-4">
        <div className="flex items-center gap-2.5 sm:gap-4 min-w-0">
          <a
            href={APP_LINKS.portalUrl || "#top"}
            className="flex items-center gap-2.5 sm:gap-3.5 text-light-on-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary rounded-lg shrink-0"
          >
            <span className="shrink-0 aspect-square inline-flex items-center justify-center w-14 h-14 sm:w-16 sm:h-16 rounded-[14px] bg-white border border-gold-accent/60 overflow-hidden p-0">
              <img
                src="/fish-logo.png"
                alt="Is It Phishing? logosu"
                className="block w-full h-full object-cover scale-[1.14] brightness-[1.06] contrast-[1.18]"
              />
            </span>
            <span className="font-headline text-xl sm:text-3xl font-bold text-light-on-surface tracking-tight leading-none whitespace-nowrap">
              Is It Phishing?
            </span>
          </a>

          <span
            role="status"
            className="shrink-0 inline-flex items-center gap-1.5 px-2.5 sm:px-3 py-1 rounded-full bg-light-surface-container-low text-light-on-surface-variant border border-gold-accent/35 font-label text-xs sm:text-sm font-medium whitespace-nowrap"
          >
            <span
              className={`inline-block w-2 h-2 rounded-full ${
                isOnline ? "bg-success" : "bg-light-tertiary"
              }`}
              aria-hidden="true"
            />
            <span>{isOnline ? "Sistem Çevrimiçi" : "Bağlanıyor"}</span>
          </span>
        </div>

        <nav aria-label="Ana menü" className="flex items-center gap-1.5 sm:gap-2">
          {APP_LINKS.portalUrl ? (
            <a
              href={APP_LINKS.portalUrl}
              className="px-3.5 sm:px-4 py-2 sm:py-2.5 rounded-lg text-light-on-surface-variant hover:text-light-on-surface hover:bg-light-surface-container-low font-label text-base sm:text-lg font-semibold transition-colors duration-state-change ease-state-change"
            >
              Portal
            </a>
          ) : (
            <span
              title="Yakında"
              className="px-3.5 sm:px-4 py-2 sm:py-2.5 rounded-lg text-light-outline font-label text-base sm:text-lg font-semibold cursor-not-allowed opacity-55"
            >
              Portal
            </span>
          )}

          <a
            href="#top"
            aria-current="page"
            className="px-3.5 sm:px-4 py-2 sm:py-2.5 rounded-lg bg-pine-tint text-light-primary border border-gold-accent/30 font-label text-base sm:text-lg font-semibold transition-colors duration-state-change ease-state-change"
          >
            URL Analizi
          </a>

          {APP_LINKS.emailAppUrl ? (
            <a
              href={APP_LINKS.emailAppUrl}
              className="px-3.5 sm:px-4 py-2 sm:py-2.5 rounded-lg text-light-on-surface-variant hover:text-light-on-surface hover:bg-light-surface-container-low font-label text-base sm:text-lg font-semibold transition-colors duration-state-change ease-state-change"
            >
              E-posta Analizi
            </a>
          ) : (
            <span
              title="Yakında"
              className="px-3.5 sm:px-4 py-2 sm:py-2.5 rounded-lg text-light-outline font-label text-base sm:text-lg font-semibold cursor-not-allowed opacity-55"
            >
              E-posta Analizi
            </span>
          )}
        </nav>
      </div>
    </header>
  );
}
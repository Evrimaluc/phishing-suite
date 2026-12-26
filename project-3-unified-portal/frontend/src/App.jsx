import { useEffect, useState } from "react";
import Header from "./components/Header.jsx";
import {
    APP_LINKS,
    buildEmailRedirect,
    buildUrlRedirect,
    fetchAllServicesHealth,
    getDisplayHost,
} from "./services/api.js";

export default function App() {
    const [urlInput, setUrlInput] = useState("");
    const [emailInput, setEmailInput] = useState("");
    const [status, setStatus] = useState({
        url: { online: false, data: null },
        email: { online: false, data: null },
        checked: false,
    });

    useEffect(() => {
        fetchAllServicesHealth().then((res) => {
            setStatus({ ...res, checked: true });
        });
    }, []);

    const handleUrlSubmit = (e) => {
        e.preventDefault();
        window.location.href = buildUrlRedirect(urlInput);
    };

    const handleEmailSubmit = (e) => {
        e.preventDefault();
        window.location.href = buildEmailRedirect(emailInput);
    };

    const allOnline = status.url.online && status.email.online;
    const someOnline = status.url.online || status.email.online;
    const urlHost = getDisplayHost(APP_LINKS.urlAppUrl);
    const emailHost = getDisplayHost(APP_LINKS.emailAppUrl);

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

            <Header />

            <main className="relative z-10 flex-1 w-full max-w-5xl mx-auto px-gutter-lg md:px-page-margin py-8 sm:py-10 flex flex-col gap-gutter-xl">
                {/* Hero Banner Card */}
                <section
                    aria-label="Anasayfa"
                    className="relative overflow-hidden rounded-2xl bg-light-primary text-light-on-primary border border-gold-accent/45 border-t-2 border-t-gold-accent/85 p-6 sm:p-9 shadow-lg"
                >
                    {/* Decorative Shield Watermark */}
                    <svg
                        className="pointer-events-none absolute -right-4 -bottom-10 w-48 h-48 text-gold-accent opacity-20"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="0.9"
                        aria-hidden="true"
                    >
                        <path d="M12 2L4 5.5V11.5C4 16.8 7.4 21.6 12 23C16.6 21.6 20 16.8 20 11.5V5.5L12 2Z" />
                    </svg>

                    <div className="relative z-10 flex flex-col gap-3 max-w-2xl">
                        <h1 className="font-headline text-3xl sm:text-5xl font-bold tracking-tight leading-[1.1] text-white">
                            Bağlantılarınızı ve e-postalarınızı anında doğrulayın
                        </h1>

                        <p className="font-body text-sm sm:text-base text-white/80 leading-relaxed">
                            Şüpheli bir bağlantıyı veya gelen e-postayı aşağıdan girin; veriniz doğrudan ilgili
                            analiz motoruna aktarılsın.
                        </p>
                    </div>
                </section>

                {/* Two Side-by-Side Action Cards */}
                <section
                    aria-label="Tehdit Analiz Modülleri"
                    className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg items-stretch"
                >
                    {/* Left Card: URL Analiz Et */}
                    <article className="h-full bg-light-surface-container-lowest border border-light-outline-variant border-t-2 border-t-gold-accent/75 rounded-2xl p-6 sm:p-7 shadow-md flex flex-col justify-between gap-6">
                        <div className="flex flex-col gap-4">
                            {/* Top Icon + Live Domain Pill */}
                            <div className="flex items-center justify-between gap-3">
                                <span className="inline-flex items-center justify-center w-11 h-11 rounded-xl bg-pine-tint text-light-primary border border-gold-accent/30">
                                    <span className="material-symbols-outlined text-2xl" aria-hidden="true">
                                        link
                                    </span>
                                </span>

                                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-light-surface-container-low border border-light-outline-variant font-mono text-xs text-light-on-surface-variant max-w-[215px] truncate">
                                    <span
                                        className={`w-2 h-2 rounded-full shrink-0 ${status.url.online ? "bg-success" : "bg-light-outline"
                                            }`}
                                    />
                                    <span className="truncate">{urlHost}</span>
                                </span>
                            </div>

                            {/* Title & Description */}
                            <div className="flex flex-col gap-1.5">
                                <h2 className="font-headline text-2xl sm:text-3xl font-bold text-light-on-surface tracking-tight">
                                    URL Analiz Et
                                </h2>
                                <p className="font-body text-sm sm:text-base text-light-on-surface-variant leading-relaxed">
                                    Şüpheli web adreslerini oltalama, zararlı yazılım ve site tahribatı risklerine
                                    karşı inceleyin.
                                </p>
                            </div>
                        </div>

                        {/* Quick URL Transfer Form */}
                        <form onSubmit={handleUrlSubmit} className="flex flex-col gap-3">
                            <label className="flex flex-col gap-1.5">
                                <span className="font-label text-xs sm:text-sm font-semibold text-light-on-surface-variant">
                                    Hızlı URL Aktarımı
                                </span>
                                <div className="relative flex items-center">
                                    <span
                                        className="absolute left-3.5 text-light-on-surface-variant pointer-events-none"
                                        aria-hidden="true"
                                    >
                                        <span className="material-symbols-outlined text-lg">language</span>
                                    </span>
                                    <input
                                        type="text"
                                        value={urlInput}
                                        onChange={(e) => setUrlInput(e.target.value)}
                                        placeholder="https://guvenlik-onay-merkezi.com/giris"
                                        className="w-full pl-10 pr-3.5 py-2.5 rounded-lg bg-light-surface-container-low border border-light-outline-variant font-mono text-xs sm:text-sm text-light-on-surface placeholder:text-light-on-surface-variant/80 focus:border-gold-accent focus:ring-2 focus:ring-gold-accent/25 focus:outline-none"
                                    />
                                </div>
                            </label>

                            <button
                                type="submit"
                                className="w-full inline-flex items-center justify-center gap-2 px-5 py-3 rounded-lg bg-light-primary text-light-on-primary font-label text-sm sm:text-base font-semibold transition-colors duration-state-change ease-state-change hover:bg-light-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary focus-visible:ring-offset-2"
                            >
                                <span>URL Analizine Git</span>
                                <span className="material-symbols-outlined text-lg" aria-hidden="true">
                                    arrow_forward
                                </span>
                            </button>
                        </form>
                    </article>

                    {/* Right Card: E-posta Analiz Et */}
                    <article className="h-full bg-light-surface-container-lowest border border-light-outline-variant border-t-2 border-t-gold-accent/75 rounded-2xl p-6 sm:p-7 shadow-md flex flex-col justify-between gap-6">
                        <div className="flex flex-col gap-4">
                            {/* Top Icon + Live Domain Pill */}
                            <div className="flex items-center justify-between gap-3">
                                <span className="inline-flex items-center justify-center w-11 h-11 rounded-xl bg-pine-tint text-light-primary border border-gold-accent/30">
                                    <span className="material-symbols-outlined text-2xl" aria-hidden="true">
                                        mail
                                    </span>
                                </span>

                                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-light-surface-container-low border border-light-outline-variant font-mono text-xs text-light-on-surface-variant max-w-[215px] truncate">
                                    <span
                                        className={`w-2 h-2 rounded-full shrink-0 ${status.email.online ? "bg-success" : "bg-light-outline"
                                            }`}
                                    />
                                    <span className="truncate">{emailHost}</span>
                                </span>
                            </div>

                            {/* Title & Description */}
                            <div className="flex flex-col gap-1.5">
                                <h2 className="font-headline text-2xl sm:text-3xl font-bold text-light-on-surface tracking-tight">
                                    E-posta Analiz Et
                                </h2>
                                <p className="font-body text-sm sm:text-base text-light-on-surface-variant leading-relaxed">
                                    Gelen e-postaları oltalama, sosyal mühendislik ve kimlik avı risklerine karşı
                                    inceleyin.
                                </p>
                            </div>
                        </div>

                        {/* Quick Email Transfer Form */}
                        <form onSubmit={handleEmailSubmit} className="flex flex-col gap-3">
                            <label className="flex flex-col gap-1.5">
                                <span className="font-label text-xs sm:text-sm font-semibold text-light-on-surface-variant">
                                    Hızlı E-posta Aktarımı
                                </span>
                                <div className="relative flex items-center">
                                    <span
                                        className="absolute left-3.5 text-light-on-surface-variant pointer-events-none"
                                        aria-hidden="true"
                                    >
                                        <span className="material-symbols-outlined text-lg">alternate_email</span>
                                    </span>
                                    <input
                                        type="text"
                                        value={emailInput}
                                        onChange={(e) => setEmailInput(e.target.value)}
                                        placeholder="ACİL: Banka hesabınız askıya alındı! Hemen doğrulayın..."
                                        className="w-full pl-10 pr-3.5 py-2.5 rounded-lg bg-light-surface-container-low border border-light-outline-variant font-mono text-xs sm:text-sm text-light-on-surface placeholder:text-light-on-surface-variant/80 focus:border-gold-accent focus:ring-2 focus:ring-gold-accent/25 focus:outline-none"
                                    />
                                </div>
                            </label>

                            <button
                                type="submit"
                                className="w-full inline-flex items-center justify-center gap-2 px-5 py-3 rounded-lg bg-light-primary text-light-on-primary font-label text-sm sm:text-base font-semibold transition-colors duration-state-change ease-state-change hover:bg-light-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary focus-visible:ring-offset-2"
                            >
                                <span>E-posta Analizine Git</span>
                                <span className="material-symbols-outlined text-lg" aria-hidden="true">
                                    arrow_forward
                                </span>
                            </button>
                        </form>
                    </article>
                </section>
            </main>

            {/* Shared Footer */}
            <footer className="relative z-10 w-full border-t-2 border-t-gold-accent/60 bg-light-surface-container-lowest">
                <div className="max-w-5xl mx-auto px-gutter-lg md:px-page-margin py-5 flex flex-wrap items-center justify-between gap-4">
                    <div className="flex items-center gap-2.5">
                        <img
                            src="/fish-logo.png"
                            alt=""
                            aria-hidden="true"
                            className="w-7 h-7 object-contain mix-blend-multiply"
                        />
                        <p className="font-body text-base font-medium text-light-on-surface-variant">
                            Is It Phishing?
                        </p>
                    </div>
                    <div className="flex items-center gap-2">
                        <span
                            className={`inline-block w-2.5 h-2.5 rounded-full ${allOnline ? "bg-success" : someOnline ? "bg-warning" : "bg-light-secondary"
                                }`}
                            aria-hidden="true"
                        />
                        <span className="font-label text-sm font-medium text-light-on-surface-variant">
                            {allOnline
                                ? "Tüm Servisler Çevrimiçi"
                                : someOnline
                                    ? "Kısmi Servis Erişimi"
                                    : "Bağlantı Kontrol Ediliyor..."}
                        </span>
                    </div>
                </div>
            </footer>
        </div>
    );
}
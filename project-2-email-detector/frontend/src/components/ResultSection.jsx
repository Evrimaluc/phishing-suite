const RISK_META = {
    low: {
      badgeText: "Güvenli",
      title: "E-posta Güvenli Görünüyor",
      desc: "Yapılan incelemede bu e-postanın oltalama, aciliyet baskısı veya kimlik avı örüntüsü taşımadığı belirlendi.",
      decisionName: "Güvenli",
      banner: "bg-success-container text-on-success-container border-success/30",
      iconWrap: "bg-success text-on-success",
      badge: "bg-success text-on-success",
      icon: "verified_user",
    },
    medium: {
      badgeText: "Şüpheli",
      title: "Şüpheli E-posta — Dikkatli İnceleyin",
      desc: "E-posta metni kesin oltalama eşiğinin altında kalsa da şüpheli ifade veya bağlantı kalıpları içeriyor. Göndereni doğrulamadan işlem yapmayın.",
      decisionName: "Şüpheli",
      banner: "bg-warning-container text-on-warning-container border-warning/30",
      iconWrap: "bg-warning text-on-warning",
      badge: "bg-warning text-on-warning",
      icon: "warning",
    },
    high: {
      badgeText: "Yüksek Risk",
      title: "Oltalama E-postası Tespit Edildi",
      desc: "İçerik, dil örüntüsü ve yapısal sinyaller kimlik avı saldırı kalıplarıyla yüksek benzerlik gösteriyor. Bağlantılara tıklamayın ve bilgi paylaşmayın.",
      decisionName: "Oltalama",
      banner: "bg-light-error-container text-light-on-error-container border-light-secondary/30",
      iconWrap: "bg-light-secondary text-light-on-secondary",
      badge: "bg-light-secondary text-light-on-secondary",
      icon: "gpp_bad",
    },
  };
  
  const PROB_LABELS = {
    safe: { name: "Güvenli", barColor: "bg-success" },
    phishing: { name: "Oltalama", barColor: "bg-light-secondary" },
  };
  
  export default function ResultSection({ result }) {
    if (!result) return null;
  
    const meta = RISK_META[result.risk_level] || RISK_META.low;
    const summary = result.summary || {};
    const probs = result.probabilities || { safe: 0, phishing: 0 };
    const sortedProbs = Object.entries(probs).sort((a, b) => b[1] - a[1]);
    const hasRealFindings =
      result.risk_level !== "low" &&
      Array.isArray(result.risk_factors) &&
      result.risk_factors.length > 0;
  
    return (
      <section aria-label="Analiz Sonucu" className="flex flex-col gap-gutter-lg">
        {/* Verdict Banner */}
        <div
          className={`rounded-xl border border-t-2 border-t-gold-accent/75 p-gutter-xl shadow-sm flex flex-wrap items-center justify-between gap-gutter-lg ${meta.banner}`}
        >
          <div className="flex items-start gap-gutter-md flex-1 min-w-[260px]">
            <span
              className={`inline-flex items-center justify-center w-12 h-12 rounded-lg shrink-0 ${meta.iconWrap}`}
            >
              <span className="material-symbols-outlined text-headline-md" aria-hidden="true">
                {meta.icon}
              </span>
            </span>
            <div className="flex flex-col gap-gutter-xs">
              <div className="flex flex-wrap items-center gap-gutter-sm">
                <h2 className="font-headline text-headline-md">{meta.title}</h2>
                <span
                  role="status"
                  className={`shrink-0 inline-flex items-center px-gutter-md py-gutter-xs rounded-full font-label text-label-sm ${meta.badge}`}
                >
                  {meta.badgeText}
                </span>
                <span className="font-mono text-mono-sm opacity-80">
                  Karar Eşiği: %{result.decision_threshold_pct ?? 65}
                </span>
              </div>
              <p className="font-body text-body-md text-pretty">{meta.desc}</p>
            </div>
          </div>
  
          <div className="flex flex-col items-end shrink-0">
            <span className="font-label text-label-sm opacity-80">Risk Skoru</span>
            <span className="font-headline text-headline-lg tabular-nums">
              {Math.round(result.risk_score ?? 0)} / 100
            </span>
            <span className="font-mono text-mono-sm opacity-75">
              Analiz süresi: {result.latency_ms} ms
            </span>
          </div>
        </div>
  
        {/* Technical Breakdown Grid (3 Cards) */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-lg items-stretch">
          <article className="h-full bg-light-surface-container-lowest border border-light-outline-variant border-t-2 border-t-gold-accent/75 rounded-lg p-gutter-lg shadow-sm flex flex-col gap-gutter-sm">
            <header className="flex items-center justify-between gap-gutter-sm border-b border-gold-accent/30 pb-gutter-xs">
              <h3 className="font-title text-title-md text-light-on-surface">
                İçerik &amp; Bağlantılar
              </h3>
              <span
                className={`inline-flex items-center justify-center w-8 h-8 rounded-md ${
                  (summary.url_count ?? 0) === 0
                    ? "bg-pine-tint text-light-primary"
                    : "bg-light-secondary-container/60 text-light-secondary"
                }`}
              >
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  {(summary.url_count ?? 0) === 0 ? "mark_email_read" : "link"}
                </span>
              </span>
            </header>
            <p className="font-headline text-headline-md text-light-on-surface tabular-nums">
              {summary.url_count ?? 0} Harici Bağlantı
            </p>
            <p className="font-body text-body-md text-light-on-surface-variant">
              Kelime: <span className="font-mono text-mono-sm">{summary.word_count ?? 0}</span>
              {" • "}Karakter:{" "}
              <span className="font-mono text-mono-sm">{summary.char_count ?? 0}</span>
            </p>
          </article>
  
          <article className="h-full bg-light-surface-container-lowest border border-light-outline-variant border-t-2 border-t-gold-accent/75 rounded-lg p-gutter-lg shadow-sm flex flex-col gap-gutter-sm">
            <header className="flex items-center justify-between gap-gutter-sm border-b border-gold-accent/30 pb-gutter-xs">
              <h3 className="font-title text-title-md text-light-on-surface">
                Entropi &amp; Sinyaller
              </h3>
              <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-gold-tint text-light-tertiary">
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  analytics
                </span>
              </span>
            </header>
            <p className="font-headline text-headline-md text-light-on-surface tabular-nums">
              {summary.shannon_entropy !== undefined
                ? Number(summary.shannon_entropy).toFixed(2)
                : "—"}{" "}
              bit
            </p>
            <p className="font-body text-body-md text-light-on-surface-variant">
              Şüpheli ifade:{" "}
              <span className="font-mono text-mono-sm">
                {summary.suspicious_keyword_count ?? 0}
              </span>{" "}
              tespit
            </p>
          </article>
  
          <article className="h-full bg-light-surface-container-lowest border border-light-outline-variant border-t-2 border-t-gold-accent/75 rounded-lg p-gutter-lg shadow-sm flex flex-col gap-gutter-sm">
            <header className="flex items-center justify-between gap-gutter-sm border-b border-gold-accent/30 pb-gutter-xs">
              <h3 className="font-title text-title-md text-light-on-surface">Model Kararı</h3>
              <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-pine-tint text-light-primary">
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  neurology
                </span>
              </span>
            </header>
            <p className="font-headline text-headline-md text-light-on-surface">
              {meta.decisionName}
            </p>
            <p className="font-body text-body-md text-light-on-surface-variant break-words">
              Motor: <span className="font-mono text-mono-sm">{result.model}</span>
            </p>
          </article>
        </div>
  
        {/* Detailed 2-Column Row */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
          <article className="lg:col-span-6 bg-light-surface-container-lowest border border-light-outline-variant border-t-2 border-t-gold-accent/75 rounded-lg p-gutter-lg shadow-sm flex flex-col gap-gutter-md">
            <header className="flex items-center justify-between gap-gutter-sm border-b border-gold-accent/35 pb-gutter-sm">
              <h3 className="font-title text-title-md text-light-on-surface">
                Sınıf Olasılık Dağılımı
              </h3>
              <span className="font-mono text-mono-sm text-light-on-surface-variant">
                Kalibre Olasılık
              </span>
            </header>
  
            <div className="flex flex-col gap-gutter-sm">
              {sortedProbs.map(([cls, pct]) => {
                const pMeta = PROB_LABELS[cls] || { name: cls, barColor: "bg-light-primary" };
                return (
                  <div key={cls} className="flex flex-col gap-gutter-xs">
                    <div className="flex items-center justify-between text-body-md">
                      <span className="font-label text-label-lg text-light-on-surface">
                        {pMeta.name}
                      </span>
                      <span className="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">
                        %{Number(pct).toFixed(2)}
                      </span>
                    </div>
                    <div className="w-full h-2.5 rounded-full bg-light-surface-container overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all duration-surface-enter ${pMeta.barColor}`}
                        style={{ width: `${Math.max(2, Math.min(100, Number(pct)))}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
  
            {summary.urls_preview && summary.urls_preview.length > 0 && (
              <div className="flex flex-col gap-gutter-xs pt-gutter-sm border-t border-gold-accent/35">
                <span className="font-label text-label-sm text-light-on-surface-variant">
                  Metin içinde tespit edilen bağlantılar:
                </span>
                <ul className="flex flex-col gap-gutter-xs">
                  {summary.urls_preview.map((u, idx) => (
                    <li
                      key={idx}
                      className="font-mono text-mono-sm text-light-secondary bg-light-surface-container-low border border-gold-accent/25 rounded-md px-gutter-sm py-gutter-xs break-all"
                    >
                      {u}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </article>
  
          <article className="lg:col-span-6 bg-light-surface-container-lowest border border-light-outline-variant border-t-2 border-t-gold-accent/75 rounded-lg p-gutter-lg shadow-sm flex flex-col gap-gutter-md">
            <header className="flex items-center justify-between gap-gutter-sm border-b border-gold-accent/35 pb-gutter-sm">
              <h3 className="font-title text-title-md text-light-on-surface">
                Tespit Edilen Risk Faktörleri
              </h3>
              <span className="font-mono text-mono-sm text-light-on-surface-variant">
                {hasRealFindings ? `${result.risk_factors.length} Bulgu` : "Temiz"}
              </span>
            </header>
  
            {hasRealFindings ? (
              <ul className="flex flex-col gap-gutter-sm">
                {result.risk_factors.map((factor, idx) => (
                  <li
                    key={idx}
                    className="flex items-start gap-gutter-sm p-gutter-sm rounded-md bg-light-surface-container-low border border-gold-accent/30"
                  >
                    <span
                      className="material-symbols-outlined text-title-md text-light-secondary shrink-0 mt-0.5"
                      aria-hidden="true"
                    >
                      report
                    </span>
                    <span className="font-body text-body-md text-light-on-surface">{factor}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="flex items-center gap-gutter-sm p-gutter-md rounded-md bg-pine-tint/70 border border-gold-accent/35 text-light-primary">
                <span className="material-symbols-outlined text-title-lg" aria-hidden="true">
                  check_circle
                </span>
                <span className="font-body text-body-md">
                  {result.risk_factors?.[0] ||
                    "Belirgin oltalama kalıbı, baskı dili veya şüpheli bağlantı tespit edilmedi."}
                </span>
              </div>
            )}
  
            {result.suspicious_keywords && result.suspicious_keywords.length > 0 && (
              <div className="flex flex-wrap items-center gap-gutter-xs pt-gutter-sm border-t border-gold-accent/35">
                <span className="font-label text-label-sm text-light-on-surface-variant mr-gutter-xs">
                  Anahtar kelimeler:
                </span>
                {result.suspicious_keywords.map((kw) => (
                  <span
                    key={kw}
                    className="px-gutter-sm py-gutter-xs rounded-full bg-light-secondary-container text-light-on-secondary-container font-mono text-mono-sm"
                  >
                    {kw}
                  </span>
                ))}
              </div>
            )}
          </article>
        </div>
      </section>
    );
  }
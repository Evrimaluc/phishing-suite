const CLASS_LABELS = {
    benign: {
      name: "Güvenli (Benign)",
      title: "Bağlantı Güvenli Görünüyor",
      desc: "Model 525 öznitelik üzerinde yaptığı incelemede bu bağlantının güvenli (benign) sınıfa ait olduğunu belirledi.",
      barColor: "bg-success",
    },
    phishing: {
      name: "Oltalama (Phishing)",
      title: "Oltalama (Phishing) Riski Tespit Edildi",
      desc: "URL yapısı ve karakter örüntüleri kimlik avı (phishing) saldırı kalıplarıyla yüksek benzerlik gösteriyor.",
      barColor: "bg-light-secondary",
    },
    malware: {
      name: "Zararlı Yazılım (Malware)",
      title: "Zararlı Yazılım (Malware) Bağlantısı",
      desc: "Bu adresin zararlı dosya dağıtımı veya tehlikeli komut yapısı taşıma olasılığı yüksek görünüyor.",
      barColor: "bg-light-error",
    },
    defacement: {
      name: "Site Tahrifatı (Defacement)",
      title: "Tahrifat / Ele Geçirilmiş Sayfa Şüphesi",
      desc: "Bağlantı yapısı yetkisiz müdahale görmüş veya tahrif edilmiş (defacement) web sayfalarıyla örtüşüyor.",
      barColor: "bg-warning",
    },
  };
  
  function getBannerStyle(result) {
    if (result.is_safe && result.risk_score < 35) {
      return {
        banner: "bg-success-container text-on-success-container border-success/30",
        iconWrap: "bg-success text-on-success",
        badge: "bg-success text-on-success",
        icon: "verified_user",
      };
    }
    if (result.risk_score < 65) {
      return {
        banner: "bg-warning-container text-on-warning-container border-warning/30",
        iconWrap: "bg-warning text-on-warning",
        badge: "bg-warning text-on-warning",
        icon: "warning",
      };
    }
    return {
      banner: "bg-light-error-container text-light-on-error-container border-light-secondary/30",
      iconWrap: "bg-light-secondary text-light-on-secondary",
      badge: "bg-light-secondary text-light-on-secondary",
      icon: "gpp_bad",
    };
  }
  
  export default function ResultSection({ result }) {
    if (!result) return null;
  
    const classMeta = CLASS_LABELS[result.predicted_class] || {
      name: result.predicted_class,
      title: `Tespit Edilen Sınıf: ${result.predicted_class}`,
      desc: "Makine öğrenmesi modeli bağlantı için sınıflandırma tahminini tamamladı.",
      barColor: "bg-light-primary",
    };
  
    const style = getBannerStyle(result);
    const summary = result.url_summary || {};
    const sortedProbs = Object.entries(result.class_probabilities || {}).sort((a, b) => b[1] - a[1]);
  
    return (
      <section aria-label="Analiz Sonucu" className="flex flex-col gap-gutter-lg">
        {/* Verdict Banner */}
        <div
          className={`rounded-xl border p-gutter-xl shadow-sm flex flex-wrap items-center justify-between gap-gutter-lg transition-all duration-surface-enter ${style.banner}`}
        >
          <div className="flex items-start gap-gutter-md flex-1 min-w-[260px]">
            <span
              className={`inline-flex items-center justify-center w-12 h-12 rounded-lg shrink-0 ${style.iconWrap}`}
            >
              <span className="material-symbols-outlined text-headline-md" aria-hidden="true">
                {style.icon}
              </span>
            </span>
            <div className="flex flex-col gap-gutter-xs">
              <div className="flex flex-wrap items-center gap-gutter-sm">
                <h2 className="font-headline text-headline-md">{classMeta.title}</h2>
                <span
                  role="status"
                  className={`shrink-0 inline-flex items-center px-gutter-md py-gutter-xs rounded-full font-label text-label-sm ${style.badge}`}
                >
                  {result.risk_level}
                </span>
                <span className="font-mono text-mono-sm opacity-80">
                  Güven: %{result.confidence.toFixed(1)}
                </span>
              </div>
              <p className="font-body text-body-md text-pretty">{classMeta.desc}</p>
              <p className="font-mono text-mono-sm opacity-80 break-all">{result.url}</p>
            </div>
          </div>
  
          <div className="flex flex-col items-end shrink-0">
            <span className="font-label text-label-sm opacity-80">Risk Skoru</span>
            <span className="font-headline text-headline-lg tabular-nums">
              {Math.round(result.risk_score)} / 100
            </span>
            <span className="font-mono text-mono-sm opacity-75">
              {result.latency_ms} ms • {result.saved_to_db ? "MongoDB Kayıtlı" : "Canlı Tahmin"}
            </span>
          </div>
        </div>
  
        {/* Technical Breakdown Grid (3 Cards — Real ML & Lexical Metrics) */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-lg items-stretch">
          {/* Card 1: Protocol & URL Structure */}
          <article className="h-full bg-light-surface-container-lowest/95 backdrop-blur-sm border border-light-outline-variant rounded-lg p-gutter-lg shadow-sm flex flex-col gap-gutter-sm">
            <header className="flex items-center justify-between gap-gutter-sm">
              <h3 className="font-title text-title-md text-light-on-surface">Protokol &amp; Yapı</h3>
              <span
                className={`inline-flex items-center justify-center w-8 h-8 rounded-md ${
                  summary.has_https
                    ? "bg-pine-tint text-light-primary"
                    : "bg-light-secondary-container/60 text-light-secondary"
                }`}
              >
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  {summary.has_https ? "lock" : "lock_open"}
                </span>
              </span>
            </header>
            <p className="font-headline text-headline-md text-light-on-surface tabular-nums">
              {summary.has_https ? "HTTPS Aktif" : "HTTP (Şifresiz)"}
            </p>
            <p className="font-body text-body-md text-light-on-surface-variant">
              Uzunluk: <span className="font-mono text-mono-sm">{summary.url_length ?? 0}</span> karakter
              {" • "}Alt alan adı:{" "}
              <span className="font-mono text-mono-sm">{summary.subdomain_count ?? 0}</span>
            </p>
          </article>
  
          {/* Card 2: Shannon Entropy & Hostname */}
          <article className="h-full bg-light-surface-container-lowest/95 backdrop-blur-sm border border-light-outline-variant rounded-lg p-gutter-lg shadow-sm flex flex-col gap-gutter-sm">
            <header className="flex items-center justify-between gap-gutter-sm">
              <h3 className="font-title text-title-md text-light-on-surface">
                Entropi &amp; Alan Adı
              </h3>
              <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-gold-tint text-light-tertiary">
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  analytics
                </span>
              </span>
            </header>
            <p className="font-headline text-headline-md text-light-on-surface tabular-nums">
              {summary.shannon_entropy !== undefined ? summary.shannon_entropy.toFixed(2) : "—"} bit
            </p>
            <p className="font-body text-body-md text-light-on-surface-variant break-all">
              Host: <span className="font-mono text-mono-sm">{summary.hostname || "Belirlenemedi"}</span>
            </p>
          </article>
  
          {/* Card 3: ML Model & Classification */}
          <article className="h-full bg-light-surface-container-lowest/95 backdrop-blur-sm border border-light-outline-variant rounded-lg p-gutter-lg shadow-sm flex flex-col gap-gutter-sm">
            <header className="flex items-center justify-between gap-gutter-sm">
              <h3 className="font-title text-title-md text-light-on-surface">Model Kararı</h3>
              <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-pine-tint text-light-primary">
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  neurology
                </span>
              </span>
            </header>
            <p className="font-headline text-headline-md text-light-on-surface">
              {classMeta.name}
            </p>
            <p className="font-body text-body-md text-light-on-surface-variant">
              Motor:{" "}
              <span className="font-mono text-mono-sm">
                {result.model_name} ({result.reduction_method})
              </span>
            </p>
          </article>
        </div>
  
        {/* Detailed 2-Column Row: Class Probabilities + Risk Factors */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
          {/* Left: 4-Class Probability Distribution */}
          <article className="lg:col-span-6 bg-light-surface-container-lowest/95 backdrop-blur-sm border border-light-outline-variant rounded-lg p-gutter-lg shadow-sm flex flex-col gap-gutter-md">
            <header className="flex items-center justify-between gap-gutter-sm border-b border-light-outline-variant pb-gutter-sm">
              <h3 className="font-title text-title-md text-light-on-surface">
                Sınıf Olasılık Dağılımı
              </h3>
              <span className="font-mono text-mono-sm text-light-on-surface-variant">
                4 Sınıf • Softmax
              </span>
            </header>
  
            <div className="flex flex-col gap-gutter-sm">
              {sortedProbs.map(([cls, pct]) => {
                const meta = CLASS_LABELS[cls] || { name: cls, barColor: "bg-light-primary" };
                return (
                  <div key={cls} className="flex flex-col gap-gutter-xs">
                    <div className="flex items-center justify-between text-body-md">
                      <span className="font-label text-label-lg text-light-on-surface">
                        {meta.name}
                      </span>
                      <span className="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">
                        %{Number(pct).toFixed(2)}
                      </span>
                    </div>
                    <div className="w-full h-2.5 rounded-full bg-light-surface-container overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all duration-surface-enter ${meta.barColor}`}
                        style={{ width: `${Math.max(2, Math.min(100, Number(pct)))}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </article>
  
          {/* Right: Risk Factors & Suspicious Keywords */}
          <article className="lg:col-span-6 bg-light-surface-container-lowest/95 backdrop-blur-sm border border-light-outline-variant rounded-lg p-gutter-lg shadow-sm flex flex-col gap-gutter-md">
            <header className="flex items-center justify-between gap-gutter-sm border-b border-light-outline-variant pb-gutter-sm">
              <h3 className="font-title text-title-md text-light-on-surface">
                Tespit Edilen Risk Faktörleri
              </h3>
              <span className="font-mono text-mono-sm text-light-on-surface-variant">
                {result.risk_factors?.length || 0} Bulgu
              </span>
            </header>
  
            {result.risk_factors && result.risk_factors.length > 0 ? (
              <ul className="flex flex-col gap-gutter-sm">
                {result.risk_factors.map((factor, idx) => (
                  <li
                    key={idx}
                    className="flex items-start gap-gutter-sm p-gutter-sm rounded-md bg-light-surface-container-low border border-light-outline-variant"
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
              <div className="flex items-center gap-gutter-sm p-gutter-md rounded-md bg-pine-tint/70 border border-light-primary/20 text-light-primary">
                <span className="material-symbols-outlined text-title-lg" aria-hidden="true">
                  check_circle
                </span>
                <span className="font-body text-body-md">
                  Yapısal risk kuralı tetiklenmedi. Bağlantı temiz bir sözlüksel örüntüye sahip.
                </span>
              </div>
            )}
  
            {summary.suspicious_keywords && summary.suspicious_keywords.length > 0 && (
              <div className="flex flex-wrap items-center gap-gutter-xs pt-gutter-xs border-t border-light-outline-variant">
                <span className="font-label text-label-sm text-light-on-surface-variant mr-gutter-xs">
                  Anahtar kelimeler:
                </span>
                {summary.suspicious_keywords.map((kw) => (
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
const LEVEL_LABELS = {
    low: "Güvenli",
    medium: "Şüpheli",
    high: "Oltalama",
  };
  
  export default function HistorySection({ history, onSelectEmail }) {
    if (!history || history.length === 0) return null;
  
    return (
      <section
        aria-label="Son E-posta Taramaları"
        className="bg-light-surface-container-lowest border border-light-outline-variant border-t-2 border-t-gold-accent/75 rounded-xl p-gutter-xl shadow-sm flex flex-col gap-gutter-md"
      >
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm border-b border-gold-accent/35 pb-gutter-sm">
          <div className="flex items-center gap-gutter-sm">
            <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-gold-tint text-light-tertiary border border-gold-accent/35">
              <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                history
              </span>
            </span>
            <h2 className="font-title text-title-lg text-light-on-surface">
              Son E-posta Taramaları
            </h2>
          </div>
          <span className="font-mono text-mono-sm text-light-on-surface-variant">
            Son {history.length} kayıt
          </span>
        </div>
  
        <div className="flex flex-col divide-y divide-gold-accent/25">
          {history.map((item, idx) => {
            const level = item.risk_level || (item.label === "Safe" ? "low" : "high");
            const dotColor =
              level === "low"
                ? "bg-success"
                : level === "medium"
                  ? "bg-warning"
                  : "bg-light-secondary";
            const badgeStyle =
              level === "low"
                ? "bg-success-container text-on-success-container"
                : level === "medium"
                  ? "bg-warning-container text-on-warning-container"
                  : "bg-light-error-container text-light-on-error-container";
  
            const previewTitle =
              item.subject_preview || item.body_preview || "(İçerik önizlemesi yok)";
  
            return (
              <button
                key={`${item.timestamp || "row"}-${idx}`}
                type="button"
                onClick={() =>
                  onSelectEmail({
                    subject: item.subject_preview || "",
                    body: item.body_preview || "",
                  })
                }
                className="w-full text-left py-gutter-sm px-gutter-sm rounded-md hover:bg-light-surface-container-low transition-colors duration-state-change flex flex-wrap items-center justify-between gap-gutter-sm"
              >
                <div className="flex items-center gap-gutter-sm min-w-0 flex-1">
                  <span className={`inline-block w-2.5 h-2.5 rounded-full shrink-0 ${dotColor}`} />
                  <div className="min-w-0 flex-1">
                    <p className="font-label text-body-md text-light-on-surface truncate">
                      {previewTitle}
                    </p>
                    {item.subject_preview && item.body_preview && (
                      <p className="font-body text-label-sm text-light-on-surface-variant truncate">
                        {item.body_preview}
                      </p>
                    )}
                  </div>
                </div>
  
                <div className="flex items-center gap-gutter-sm shrink-0">
                  <span
                    className={`px-gutter-sm py-gutter-xs rounded-full font-label text-label-sm ${badgeStyle}`}
                  >
                    {LEVEL_LABELS[level] || item.label}
                  </span>
                  <span className="font-mono text-mono-sm text-light-on-surface-variant tabular-nums">
                    {Math.round(item.risk_score ?? 0)}/100
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </section>
    );
  }
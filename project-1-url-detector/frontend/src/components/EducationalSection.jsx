export default function EducationalSection() {
  return (
    <section
      aria-label="URL Oltalama Saldırıları Tanımı"
      className="mt-gutter-md rounded-xl bg-light-surface-container-lowest/95 backdrop-blur-sm border border-light-outline-variant border-t-2 border-t-gold-accent/75 p-gutter-xl shadow-md flex flex-col gap-gutter-xl"
    >
      <div className="flex flex-col gap-gutter-sm border-b border-gold-accent/35 pb-gutter-lg">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <span className="shrink-0 inline-flex items-center gap-gutter-xs px-gutter-md py-gutter-xs rounded-full bg-pine-tint text-light-primary border border-gold-accent/30 font-label text-label-sm">
            <span className="material-symbols-outlined text-body-md" aria-hidden="true">
              menu_book
            </span>
            <span>Bilgi Merkezi</span>
          </span>
          <span className="font-mono text-mono-sm text-light-on-surface-variant">
            URL Güvenlik Rehberi
          </span>
        </div>
        <h2 className="font-headline text-headline-lg text-light-on-surface">
          URL Oltalama (Phishing) Saldırıları Nelerdir?
        </h2>
        <p className="font-body text-body-lg text-light-on-surface-variant text-pretty">
          URL oltalama saldırıları, saldırganların güvenilir kurumların, bankaların veya resmi
          portalların web adreslerini taklit eden sahte bağlantılar oluşturarak kullanıcıların
          parola, kart bilgisi veya oturum verilerini ele geçirmeyi amaçladığı siber saldırı
          yöntemidir.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg">
        <article className="p-gutter-lg rounded-lg bg-light-surface-container-low border border-light-outline-variant border-t-2 border-t-gold-accent/65 flex flex-col gap-gutter-xs">
          <div className="flex items-center gap-gutter-sm pb-gutter-xs border-b border-gold-accent/25">
            <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-pine-tint text-light-primary">
              <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                spellcheck
              </span>
            </span>
            <h3 className="font-title text-title-md text-light-on-surface">
              1. Alan Adı Taklidi (Typosquatting)
            </h3>
          </div>
          <p className="font-body text-body-md text-light-on-surface-variant pt-1">
            Bilinen marka adlarında tek harf değişikliği veya görsel olarak benzer karakterler (
            <span className="font-mono text-mono-sm">rn</span> yerine{" "}
            <span className="font-mono text-mono-sm">m</span> gibi) kullanılarak kullanıcı
            dikkatsizliğinden faydalanılır.
          </p>
        </article>

        <article className="p-gutter-lg rounded-lg bg-light-surface-container-low border border-light-outline-variant border-t-2 border-t-gold-accent/65 flex flex-col gap-gutter-xs">
          <div className="flex items-center gap-gutter-sm pb-gutter-xs border-b border-gold-accent/25">
            <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-pine-tint text-light-primary">
              <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                account_tree
              </span>
            </span>
            <h3 className="font-title text-title-md text-light-on-surface">
              2. Alt Alan Adı (Subdomain) Gizleme
            </h3>
          </div>
          <p className="font-body text-body-md text-light-on-surface-variant pt-1">
            Resmi kurum adı adresin başına alt alan adı olarak eklenir; gerçek alan adı ise en sona
            (<span className="font-mono text-mono-sm">resmi.giris.sahte-alan.info</span>) gizlenir.
          </p>
        </article>

        <article className="p-gutter-lg rounded-lg bg-light-surface-container-low border border-light-outline-variant border-t-2 border-t-gold-accent/65 flex flex-col gap-gutter-xs">
          <div className="flex items-center gap-gutter-sm pb-gutter-xs border-b border-gold-accent/25">
            <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-gold-tint text-light-tertiary">
              <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                shortcut
              </span>
            </span>
            <h3 className="font-title text-title-md text-light-on-surface">
              3. Kısaltılmış URL ve Yönlendirme Zinciri
            </h3>
          </div>
          <p className="font-body text-body-md text-light-on-surface-variant pt-1">
            Bağlantı kısaltma servisleri veya açık yönlendirme noktaları kullanılarak hedef adresin
            gerçek kimliği son ana kadar maskelenir.
          </p>
        </article>

        <article className="p-gutter-lg rounded-lg bg-light-surface-container-low border border-light-outline-variant border-t-2 border-t-gold-accent/65 flex flex-col gap-gutter-xs">
          <div className="flex items-center gap-gutter-sm pb-gutter-xs border-b border-gold-accent/25">
            <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-light-secondary-container text-light-secondary">
              <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                https
              </span>
            </span>
            <h3 className="font-title text-title-md text-light-on-surface">
              4. Sahte SSL ve Klonlanmış Giriş Sayfaları
            </h3>
          </div>
          <p className="font-body text-body-md text-light-on-surface-variant pt-1">
            Ücretsiz DV SSL sertifikası alınarak tarayıcıda kilit simgesi oluşturulur ve orijinal
            sitenin birebir kopyası üzerinden kimlik bilgileri toplanır.
          </p>
        </article>
      </div>
    </section>
  );
}
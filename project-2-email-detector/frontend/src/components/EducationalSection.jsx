export default function EducationalSection() {
    return (
      <section
        aria-label="E-posta Oltalama Saldırıları Tanımı"
        className="mt-gutter-md rounded-xl bg-light-surface-container-lowest border border-light-outline-variant border-t-2 border-t-gold-accent/75 p-gutter-xl shadow-md flex flex-col gap-gutter-xl"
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
              E-posta Güvenlik Rehberi
            </span>
          </div>
          <h2 className="font-headline text-headline-lg text-light-on-surface">
            E-posta Oltalama (Phishing) Saldırıları Nelerdir?
          </h2>
          <p className="font-body text-body-lg text-light-on-surface-variant text-pretty">
            E-posta oltalama saldırıları, saldırganların banka, kargo şirketi, kurumsal BT birimi veya
            resmi kurum kimliğine bürünerek kullanıcıları sahte bağlantılara tıklamaya, parola ya da
            kart bilgilerini paylaşmaya ve acil ödeme yapmaya yönlendirdiği sosyal mühendislik
            saldırılarıdır.
          </p>
        </div>
  
        <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg">
          <article className="p-gutter-lg rounded-lg bg-light-surface-container-low border border-light-outline-variant border-t-2 border-t-gold-accent/65 flex flex-col gap-gutter-xs">
            <div className="flex items-center gap-gutter-sm pb-gutter-xs border-b border-gold-accent/25">
              <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-pine-tint text-light-primary">
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  schedule
                </span>
              </span>
              <h3 className="font-title text-title-md text-light-on-surface">
                1. Aciliyet ve Korku Baskısı
              </h3>
            </div>
            <p className="font-body text-body-md text-light-on-surface-variant pt-1">
              <span className="font-mono text-mono-sm">24 saat içinde kapatılacak</span>,{" "}
              <span className="font-mono text-mono-sm">son uyarı</span> veya icra/hesap askıya alma
              tehditleriyle kullanıcının düşünmeden ve doğrulama yapmadan hareket etmesi hedeflenir.
            </p>
          </article>
  
          <article className="p-gutter-lg rounded-lg bg-light-surface-container-low border border-light-outline-variant border-t-2 border-t-gold-accent/65 flex flex-col gap-gutter-xs">
            <div className="flex items-center gap-gutter-sm pb-gutter-xs border-b border-gold-accent/25">
              <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-pine-tint text-light-primary">
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  passkey
                </span>
              </span>
              <h3 className="font-title text-title-md text-light-on-surface">
                2. Kimlik ve Finansal Bilgi Talebi
              </h3>
            </div>
            <p className="font-body text-body-md text-light-on-surface-variant pt-1">
              Gerçek kurumlar e-posta yoluyla parola, tek kullanımlık doğrulama kodu (OTP), kart PIN
              bilgisi veya acil havale/fatura ödemesi talep etmez; bu istekler güçlü oltalama
              göstergesidir.
            </p>
          </article>
  
          <article className="p-gutter-lg rounded-lg bg-light-surface-container-low border border-light-outline-variant border-t-2 border-t-gold-accent/65 flex flex-col gap-gutter-xs">
            <div className="flex items-center gap-gutter-sm pb-gutter-xs border-b border-gold-accent/25">
              <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-gold-tint text-light-tertiary">
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  link_off
                </span>
              </span>
              <h3 className="font-title text-title-md text-light-on-surface">
                3. Gizlenmiş Bağlantılar ve IP Adresleri
              </h3>
            </div>
            <p className="font-body text-body-md text-light-on-surface-variant pt-1">
              Metin içine yerleştirilen kısaltılmış adresler (
              <span className="font-mono text-mono-sm">bit.ly</span>,{" "}
              <span className="font-mono text-mono-sm">tinyurl</span>) veya doğrudan sayısal IP
              bağlantıları kullanıcıyı klonlanmış sahte giriş sayfalarına yönlendirir.
            </p>
          </article>
  
          <article className="p-gutter-lg rounded-lg bg-light-surface-container-low border border-light-outline-variant border-t-2 border-t-gold-accent/65 flex flex-col gap-gutter-xs">
            <div className="flex items-center gap-gutter-sm pb-gutter-xs border-b border-gold-accent/25">
              <span className="inline-flex items-center justify-center w-8 h-8 rounded-md bg-light-secondary-container text-light-secondary">
                <span className="material-symbols-outlined text-title-md" aria-hidden="true">
                  code
                </span>
              </span>
              <h3 className="font-title text-title-md text-light-on-surface">
                4. Sahte Fatura, Kargo ve Gömülü Formlar
              </h3>
            </div>
            <p className="font-body text-body-md text-light-on-surface-variant pt-1">
              Ödenmemiş gümrük/fatura bildirimleri veya e-posta içine gömülü HTML form ve dosya
              ekleri kullanılarak doğrudan kimlik bilgileri toplanır ya da zararlı yazılım indirilir.
            </p>
          </article>
        </div>
      </section>
    );
  }
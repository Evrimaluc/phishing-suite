import json
import sys
from pathlib import Path

import joblib
import numpy as np

ML_DIR = Path(__file__).resolve().parent
ARTIFACTS_DIR = ML_DIR.parent / "backend" / "artifacts"
sys.path.insert(0, str(ARTIFACTS_DIR))

import autoencoder  # noqa: F401,E402
from email_extractor import (  # noqa: E402
    clean_text_for_tfidf,
    combine_subject_body,
    extract_single_email_features,
)

TEST_CASES = [
    # --- İNGİLİZCE GÜVENLİ (7) ---
    {"id": 1, "lang": "EN", "category": "Kısa İş / Toplantı", "expected": "safe",
     "subject": "Quick sync tomorrow at 10:30",
     "body": "Hi Deniz, can we move our architecture review to 10:30 AM tomorrow? I updated the slides in our shared folder. Let me know if that works for you. Best, Mert"},
    {"id": 2, "lang": "EN", "category": "Kısa Kişisel E-posta", "expected": "safe",
     "subject": "Weekend coffee?",
     "body": "Hey! Are you free on Saturday afternoon? Thinking of checking out the new pottery studio near Bahcelievler and grabbing coffee afterwards."},
    {"id": 3, "lang": "EN", "category": "Kurumsal Bülten", "expected": "safe",
     "subject": "Monthly Engineering Digest — December Edition",
     "body": "Welcome to our December newsletter. This month we cover distributed caching patterns, PostgreSQL 17 query planning benchmarks, and highlights from our annual developer summit in Ankara. Read the full articles on our engineering blog."},
    {"id": 4, "lang": "EN", "category": "Meşru Kargo Bildirimi", "expected": "safe",
     "subject": "Your package #TR-89421 has been delivered",
     "body": "Hello, your recent order from ArtSupply Store was delivered today at 14:15 and signed by the front desk receptionist. No further action is required. Thank you for shopping with us."},
    {"id": 5, "lang": "EN", "category": "Teknik / GitHub Bildirimi", "expected": "safe",
     "subject": "[phishing-suite] Pull Request #14 merged into main",
     "body": "Tuana merged pull request #14 (Add FastAPI healthcheck endpoint and Docker Compose configuration). All 18 unit tests passed in 42 seconds on CI runner."},
    {"id": 6, "lang": "EN", "category": "Akademik / Üniversite Duyurusu", "expected": "safe",
     "subject": "Graduate Seminar Schedule & Submission Guidelines",
     "body": "Dear graduate students, please remember that final project papers formatted in APA 7 style are due on December 31. Office hours will be held on Tuesday between 13:00 and 15:00 in room B-204."},
    {"id": 7, "lang": "EN", "category": "Müşteri Destek Yanıtı", "expected": "safe",
     "subject": "Re: Question about Docker container networking",
     "body": "Thanks for reaching out. To connect your FastAPI container to the local MongoDB service, make sure both containers share the same bridge network and reference the service name instead of localhost."},

    # --- İNGİLİZCE OLTALAMA (8) ---
    {"id": 8, "lang": "EN", "category": "Banka Hesabı Askıya Alma", "expected": "phishing",
     "subject": "URGENT: Your Bank Account Has Been Suspended!",
     "body": "Dear Valued Customer, we detected unauthorized login attempts on your online banking account. Your access will be permanently locked within 24 hours unless you verify your password and card PIN immediately. Click here to restore access: http://192.168.84.21/secure-bank/verify-login"},
    {"id": 9, "lang": "EN", "category": "PayPal Kimlik Doğrulama", "expected": "phishing",
     "subject": "Action Required: Confirm your PayPal billing information",
     "body": "We noticed unusual activity in your PayPal wallet. To prevent account limitation, please log in and update your credit card and security credentials now: http://paypal-security-check.verify-account-now.xyz/signin"},
    {"id": 10, "lang": "EN", "category": "Sahte Ödenmemiş Fatura", "expected": "phishing",
     "subject": "FINAL NOTICE: Overdue Invoice #99281 ($1,840.00)",
     "body": "WARNING!! Your payment of $1,840.00 is overdue. Failure to settle this invoice immediately will result in legal action. Click below to download the invoice and submit your wire transfer details: http://bit.ly/3xFakeInvoice99"},
    {"id": 11, "lang": "EN", "category": "Sahte Kargo Gümrük Linki", "expected": "phishing",
     "subject": "Delivery Failed — Pay $2.99 Customs Fee Now",
     "body": "Your parcel could not be delivered due to an unpaid customs fee of $2.99. Your shipment will be returned within 24 hours if you do not confirm your address and debit card details here: http://tinyurl.com/dhl-fee-verify"},
    {"id": 12, "lang": "EN", "category": "419 / Piyango Dolandırıcılığı", "expected": "phishing",
     "subject": "CONGRATULATIONS WINNER!! You Won $2,500,000 Lottery Prize",
     "body": "DEAR LUCKY WINNER, your email address has been selected as the grand prize winner of $2,500,000 USD! Reply immediately with your full name, bank account number, and wire transfer processing fee to claim your million dollar refund!"},
    {"id": 13, "lang": "EN", "category": "Sahte IT / Microsoft 365 Şifre", "expected": "phishing",
     "subject": "Password Expiration Alert — Action Required Today",
     "body": "IT Helpdesk Notice: Your corporate Microsoft 365 email password expires in 2 hours. Keep your current password by completing our quick security check now: http://office365-reset-portal.support-desk.info/login"},
    {"id": 14, "lang": "EN", "category": "Gömülü HTML Form + IP Link", "expected": "phishing",
     "subject": "Security Alert: Verify Account Credentials",
     "body": "<html><body><p>Dear user, your mailbox storage is 99% full and incoming emails are suspended.</p><form action='http://45.133.12.90/steal.php'><a href='http://45.133.12.90/login'>Click here to verify now</a></form></body></html>"},
    {"id": 15, "lang": "EN", "category": "Kısa Hedefli (Spear) Oltalama", "expected": "phishing",
     "subject": "Urgent wire transfer needed before 4 PM",
     "body": "Hi, I am currently in a board meeting and cannot take calls. Please process an urgent $14,500 wire transfer to our new vendor account right away and confirm once sent. Send me the confirmation receipt here."},

    # --- TÜRKÇE (2 Güvenli + 3 Oltalama) ---
    {"id": 16, "lang": "TR", "category": "TR Güvenli — Toplantı", "expected": "safe",
     "subject": "Yarınki proje toplantısı hakkında",
     "body": "Merhaba, yarın saat 14:00'te laboratuvarda buluşup sunum slaytlarının üzerinden geçelim mi? Rapor taslağını Drive klasörüne yükledim, müsait olunca göz atabilirsin. İyi çalışmalar."},
    {"id": 17, "lang": "TR", "category": "TR Güvenli — Kargo Teslim", "expected": "safe",
     "subject": "Siparişiniz teslim edildi (#84721)",
     "body": "Merhaba, seramik malzeme siparişiniz bugün saat 11:40'ta apartman görevlisine teslim edilmiştir. Bizi tercih ettiğiniz için teşekkür eder, iyi günler dileriz."},
    {"id": 18, "lang": "TR", "category": "TR Phishing — Banka Askı", "expected": "phishing",
     "subject": "ACİL: Banka hesabınız askıya alındı! Hemen doğrulayın",
     "body": "Değerli Müşterimiz, hesabınızda şüpheli işlem tespit edilmiştir. 24 saat içinde şifre ve kredi kartı bilgilerinizi doğrulamazsanız hesabınız kalıcı olarak kapatılacaktır! Giriş yap ve doğrula: http://185.44.12.9/garanti-giris/dogrula"},
    {"id": 19, "lang": "TR", "category": "TR Phishing — Sahte PTT Kargo", "expected": "phishing",
     "subject": "Kargonuz adres eksikliği nedeniyle teslim edilemedi!",
     "body": "Sayın alıcı, gönderiniz 49 TL gümrük ve dağıtım ücreti ödenmediği için bekletilmektedir. Ödeme yapmak ve adresinizi güncellemek için hemen bağlantıya tıklayın: http://bit.ly/ptt-kargo-odeme-tr"},
    {"id": 20, "lang": "TR", "category": "TR Phishing — Sahte Fatura/İcra", "expected": "phishing",
     "subject": "SON UYARI: Ödenmemiş Fatura ve İcra Bildirimi",
     "body": "Hakkınızda ödenmemiş fatura nedeniyle icra takibi başlatılacaktır!! Cezai işlem uygulanmaması için bugün içerisinde kredi kartı ile ödeme yapın ve hesabınızı doğrulayın: http://fatura-sorgulama-tr.xyz/odeme"},
]


def main():
    with open(ARTIFACTS_DIR / "model_metadata.json", "r", encoding="utf-8") as f:
        meta = json.load(f)

    tfidf = joblib.load(ARTIFACTS_DIR / "tfidf.joblib")
    scaler = joblib.load(ARTIFACTS_DIR / "scaler.joblib")
    label_encoder = joblib.load(ARTIFACTS_DIR / "label_encoder.joblib")
    model = joblib.load(ARTIFACTS_DIR / "best_model.joblib")
    reducer = joblib.load(ARTIFACTS_DIR / "reducer.joblib") if meta.get("has_reducer") else None

    threshold = float(meta.get("decision_threshold", 0.50))
    classes = list(label_encoder.classes_)
    phish_idx = classes.index("phishing")

    print("=" * 95)
    print(
        f"CANLI DOĞRULAMA — {meta['model_name']} ({meta['reduction_method']} | "
        f"{meta['n_features_used']} boyut | Kalibre Eşik: {threshold:.2f})"
    )
    print("=" * 95)
    print(f"{'#':>2} | {'Dil':^3} | {'Kategori':<30} | {'Beklenen':<8} | {'Tahmin':<8} | {'Risk %':>6} | Durum")
    print("-" * 95)

    stats = {"EN_SAFE": [0, 0], "EN_PHISH": [0, 0], "TR": [0, 0]}

    for case in TEST_CASES:
        combined = combine_subject_body(case["subject"], case["body"])
        ml_vec, risk_factors, _ = extract_single_email_features(combined)

        X_struct = np.asarray([ml_vec], dtype=np.float32)
        X_tfidf = tfidf.transform([clean_text_for_tfidf(combined)]).toarray().astype(np.float32)
        X_full = np.hstack([X_struct, X_tfidf]).astype(np.float32)
        X_scaled = scaler.transform(X_full).astype(np.float32)
        X_final = reducer.transform(X_scaled).astype(np.float32) if reducer is not None else X_scaled

        proba = model.predict_proba(X_final)[0]
        phish_prob = float(proba[phish_idx])
        predicted = "phishing" if phish_prob >= threshold else "safe"
        is_ok = predicted == case["expected"]

        if case["lang"] == "EN":
            key = "EN_SAFE" if case["expected"] == "safe" else "EN_PHISH"
        else:
            key = "TR"
        stats[key][1] += 1
        stats[key][0] += int(is_ok)

        status_str = "DOĞRU" if is_ok else "HATALI <--"
        print(
            f"{case['id']:>2} | {case['lang']:^3} | {case['category']:<30} | "
            f"{case['expected']:<8} | {predicted:<8} | {phish_prob * 100:5.1f}% | {status_str}"
        )
        if not is_ok:
            print(f"     └─ Risk faktörleri: {risk_factors if risk_factors else 'Yok'}")

    en_s_ok, en_s_tot = stats["EN_SAFE"]
    en_p_ok, en_p_tot = stats["EN_PHISH"]
    en_ok, en_tot = en_s_ok + en_p_ok, en_s_tot + en_p_tot
    tr_ok, tr_tot = stats["TR"]

    print("=" * 95)
    print(f"EN Güvenli (FP Kontrolü) : {en_s_ok}/{en_s_tot} (%{en_s_ok / en_s_tot * 100:.1f})")
    print(f"EN Phishing Yakalama     : {en_p_ok}/{en_p_tot} (%{en_p_ok / en_p_tot * 100:.1f})")
    print(f"EN TOPLAM                : {en_ok}/{en_tot} (%{en_ok / en_tot * 100:.1f})")
    print(f"TR Toplam (Çevirisiz)    : {tr_ok}/{tr_tot} (%{tr_ok / tr_tot * 100:.1f})")
    print("=" * 95)


if __name__ == "__main__":
    main()
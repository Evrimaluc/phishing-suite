import argparse
import csv
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

ML_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ML_DIR.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
ARTIFACTS_DIR = BACKEND_DIR / "artifacts"
OUTPUTS_DIR = ML_DIR / "outputs"

sys.path.insert(0, str(ARTIFACTS_DIR))
sys.path.insert(0, str(BACKEND_DIR))

import autoencoder  # noqa: F401,E402
from email_extractor import (  # noqa: E402
    HTML_TAG_PATTERN,
    IP_URL_PATTERN,
    PHISH_URL_PATH_PATTERN,
    RISKY_TLD_PATTERN,
    SHORTENER_PATTERN,
    clean_text_for_tfidf,
    combine_subject_body,
    extract_single_email_features,
)

# backend/translator.py varsa kullan, yoksa ml/venv için bağımsız GTX + MyMemory fallback kullan
try:
    from translator import translate_to_english_if_needed  # noqa: E402
except Exception:
    URL_MASK_RE = re.compile(r"(https?://[^\s<>\"']+|www\.[^\s<>\"']+)", re.IGNORECASE)
    EMAIL_MASK_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
    NON_EN_HINT_RE = re.compile(r"[ğşçıöüĞŞÇİÖÜäöüßÄÖÜéèêçàùñáíóú¿¡]")

    @lru_cache(maxsize=256)
    def _fallback_gtx(chunk: str, sl: str) -> str:
        params = urllib.parse.urlencode({"client": "gtx", "sl": sl, "tl": "en", "dt": "t", "q": chunk})
        req = urllib.request.Request(
            f"https://translate.googleapis.com/translate_a/single?{params}",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        return "".join(seg[0] for seg in payload[0] if seg and seg[0]).strip()

    def translate_to_english_if_needed(text: str) -> dict:
        if not NON_EN_HINT_RE.search(text or ""):
            return {"detected_lang": "en", "translated": False, "provider": "none", "model_text": text}
        placeholders = {}
        def _mask(pat, pref, s):
            def _r(m):
                tok = f"{pref}TOKEN{len(placeholders)}X"
                placeholders[tok] = m.group(0)
                return f" {tok} "
            return pat.sub(_r, s)
        masked = _mask(EMAIL_MASK_RE, "MAIL", _mask(URL_MASK_RE, "URL", text))
        try:
            tr = _fallback_gtx(masked[:3500], "auto")
            for tok, orig in placeholders.items():
                tr = re.sub(re.escape(tok), lambda _: orig, tr, flags=re.IGNORECASE)
            if tr and tr.lower() != text.lower():
                return {"detected_lang": "non-en", "translated": True, "provider": "fallback_gtx", "model_text": tr}
        except Exception:
            pass
        return {"detected_lang": "non-en", "translated": False, "provider": None, "model_text": text}


# ==============================================================================
# 100 ÇEŞİTLİ GERÇEKÇİ TEST ÖRNEĞİ (50 GÜVENLİ + 50 OLTALAMA)
# ==============================================================================
TEST_CASES = [
    # --- 1. EN_SAFE_CORP (15 Adet) ---
    ("EN_SAFE_CORP", "Safe", "Quick sync tomorrow at 10:30", "Hi Deniz, can we move our architecture review to 10:30 AM tomorrow? I updated the slides in our shared folder. Let me know if that works for you. Best, Mert"),
    ("EN_SAFE_CORP", "Safe", "Annual Data Science Symposium — Speaker Check-in Details", "Hello everyone, registration opens at 08:30 AM in the main auditorium lobby on Friday. Presenters are kindly requested to upload their slide decks to the session laptop 15 minutes before their talk begins."),
    ("EN_SAFE_CORP", "Safe", "[phishing-suite] PR #14 Approved: Refactor API timeout handling", "Nice cleanup on the request timeout wrapper. I tested the error fallback locally and all unit tests pass. Feel free to squash and merge whenever you are ready."),
    ("EN_SAFE_CORP", "Safe", "[backend-service] Build #412 failed on branch feature/cache", "Hi team, the nightly CI workflow failed on test_redis_timeout after commit 9a3f12c. Two integration tests timed out on the staging runner. Please review the build logs before merging into main."),
    ("EN_SAFE_CORP", "Safe", "Library Book Return Reminder: Due in 3 Days", "Hello, this is a friendly reminder that your borrowed copy of Pattern Recognition and Machine Learning is due back at the Main Campus Library on December 30. You may renew it once through the student desk."),
    ("EN_SAFE_CORP", "Safe", "December Product Update: Faster Exports & Dark Mode", "Welcome to our monthly release notes. This month we improved PDF export speed by 30%, fixed keyboard navigation inside data tables, and added CSV filtering presets based on community feedback."),
    ("EN_SAFE_CORP", "Safe", "Minutes from Q4 Engineering Retrospective", "Hi all, attached below are the summary notes from yesterday's retrospective. Action items include automating staging backups and documenting the Docker compose setup for new interns."),
    ("EN_SAFE_CORP", "Safe", "Graduate Seminar Room Change for Thursday", "Dear students, please note that this Thursday's Machine Learning seminar has been moved from Room B-204 to Auditorium C-102 due to projector maintenance. Class starts at 13:30 as usual."),
    ("EN_SAFE_CORP", "Safe", "Feedback on Methodology Section Draft", "Thanks for sending the updated manuscript. Section 3 reads much more clearly now. I suggested two minor wording edits on the cross-validation paragraph and added a reference to the original PCA paper."),
    ("EN_SAFE_CORP", "Safe", "Sprint 19 Planning Agenda", "Hello team, tomorrow at 09:30 we will review carried-over tickets, estimate the frontend chart refactor, and finalize release milestones for mid-January. Please update your Jira statuses beforehand."),
    ("EN_SAFE_CORP", "Safe", "Lab Server Maintenance Window — Sunday 02:00", "Hi everyone, the department GPU cluster will undergo routine kernel patching this Sunday from 02:00 to 04:00. Please checkpoint any long-running training scripts before midnight."),
    ("EN_SAFE_CORP", "Safe", "Welcome to our new QA Engineer, Selin!", "Please join me in welcoming Selin to the platform team starting Monday. She will be focusing on end-to-end API testing and regression automation. We will grab team lunch at 12:30."),
    ("EN_SAFE_CORP", "Safe", "Conference Paper Reviewer Assignment", "Dear Reviewer, thank you for agreeing to evaluate manuscript #1042 for the upcoming IEEE symposium. Your review comments are due by January 25 through the standard editorial system."),
    ("EN_SAFE_CORP", "Safe", "Database Schema Migration Notes", "Hey, I pushed the SQL migration script for adding the created_at index to the analytics table. Tested on a local Postgres replica and query latency dropped from 420 ms to 18 ms."),
    ("EN_SAFE_CORP", "Safe", "Office Closure Notice — New Year Holiday", "Dear colleagues, our Ankara office will be closed on Thursday, January 1 for the public holiday and will reopen on Friday morning at 09:00. Wishing everyone a restful break."),

    # --- 2. EN_SAFE_B2C (15 Adet) ---
    ("EN_SAFE_B2C", "Safe", "Flight Confirmation: Ankara (ESB) to Izmir (ADB) — Jan 18", "Thank you for booking with Anatolian Airlines. Your departure is scheduled for January 18 at 09:45 from Terminal A. Online check-in opens 24 hours prior to departure and cabin baggage allowance is 8 kg. Have a pleasant flight."),
    ("EN_SAFE_B2C", "Safe", "Hotel Reservation Confirmation — Check-in January 14", "Dear Guest, thank you for booking your stay with Harbor View Hotel. Your standard double room is confirmed from January 14 to January 16, breakfast included. Check-in begins at 14:00."),
    ("EN_SAFE_B2C", "Safe", "Your December e-Statement is Now Available", "Hello, your monthly account summary for December has been generated. For your security, we do not include login links in our emails. Please open our official mobile application directly whenever you wish to review your transactions."),
    ("EN_SAFE_B2C", "Safe", "Order Shipped: Wireless Ergonomic Mouse (#882104)", "Good news! Your order from TechStore has been packed and handed over to the courier. Estimated delivery is within 2 business days between 09:00 and 18:00."),
    ("EN_SAFE_B2C", "Safe", "Dentist Appointment Reminder — Tuesday 15:00", "Hello, this is a courtesy reminder for your routine dental checkup at Smile Care Clinic on Tuesday at 15:00. If you need to reschedule, please call our reception desk."),
    ("EN_SAFE_B2C", "Safe", "Your Ceramic Workshop Registration is Confirmed", "Hi! We are excited to see you at our Saturday wheel-throwing pottery class at 11:00 AM. Aprons and clay are provided at the studio; just bring a small hand towel."),
    ("EN_SAFE_B2C", "Safe", "Monthly Gym Class Schedule Updated", "Hello members, our January timetable for swimming, pilates, and spinning classes is now posted at reception and inside our mobile calendar. See you at the club!"),
    ("EN_SAFE_B2C", "Safe", "Symphony Concert Ticket & Entry Info", "Doors open at 19:15 for Saturday's evening performance at 20:00. Please have your digital QR code ready at the main hall entrance for quick scanning. Enjoy the concert!"),
    ("EN_SAFE_B2C", "Safe", "Museum Membership Renewal Receipt", "Thank you for renewing your annual City Art Museum pass. Your membership remains active through December 2027 and includes free entry to all temporary exhibitions."),
    ("EN_SAFE_B2C", "Safe", "Veterinary Vaccination Reminder for Your Cat", "Hello, Luna's annual routine checkup and vaccine booster is coming up next month. Call our clinic during weekday hours to choose a convenient appointment slot."),
    ("EN_SAFE_B2C", "Safe", "Train Ticket Booking Summary — Ankara to Eskisehir", "Your high-speed train seat (Coach 4, Seat 12A) is confirmed for Friday at 08:15 from Ankara YHT Station. Please arrive at the platform 15 minutes before departure."),
    ("EN_SAFE_B2C", "Safe", "Weekend Coffee & Board Games?", "Hey! Are you free on Saturday afternoon? Thinking of checking out the new coffee shop near Bahcelievler and playing a couple of chess games afterwards."),
    ("EN_SAFE_B2C", "Safe", "Photo Print Order Ready for Pickup", "Hi there, your 25 matte photo prints are ready at our Kizilay branch. You can pick them up Monday through Saturday between 10:00 and 19:00."),
    ("EN_SAFE_B2C", "Safe", "Chess Club Tournament Pairings — Round 3", "Dear players, Round 3 pairings for the Ankara Winter Open are now posted on the club bulletin board. Games start promptly at 14:00; please bring your own pen."),
    ("EN_SAFE_B2C", "Safe", "Thank You for Attending Our Online Webinar", "Hello, thank you for joining yesterday's session on modern web accessibility. The presentation slides and Q&A summary are archived in the community portal."),

    # --- 3. TR_SAFE (15 Adet) ---
    ("TR_SAFE", "Safe", "Yarınki proje toplantısı hakkında", "Merhaba, yarın saat 14:00'te laboratuvarda buluşup sunum slaytlarının üzerinden geçelim mi? Rapor taslağını Drive klasörüne yükledim, müsait olunca göz atabilirsin. İyi çalışmalar."),
    ("TR_SAFE", "Safe", "Spor salonu aylık üyelik bilgilendirmesi", "Merhaba, Ocak ayı grup ders programımız güncellenmiştir. Pilates ve yüzme saatlerini resepsiyondan veya mobil uygulamamızdaki takvim bölümünden inceleyebilirsiniz. Sağlıklı haftalar dileriz."),
    ("TR_SAFE", "Safe", "Yüksek lisans seminer sunumu geribildirimleri", "Merhaba, gönderdiğin literatür taraması taslağını inceledim. Tablo 2'deki karşılaştırma kriterleri gayet anlaşılır olmuş; yalnızca yöntem bölümüne veri ön işleme adımlarını gösteren kısa bir akış şeması eklemen faydalı olur. Çarşamba günü ofiste konuşuruz."),
    ("TR_SAFE", "Safe", "Konser bileti ve salon giriş bilgilendirmesi", "Merhaba, Cumartesi akşamı saat 20:00'deki senfoni orkestrası konseri için kapılar 19:15'te açılacaktır. Biletlerinizi gişeden veya mobil uygulama karekodunuzla göstererek giriş yapabilirsiniz. İyi seyirler dileriz."),
    ("TR_SAFE", "Safe", "Site asansör periyodik bakım duyurusu", "Değerli komşularımız, B blok asansörünün aylık periyodik bakımı yarın sabah 10:00 ile 11:30 saatleri arasında yapılacaktır. Bu süre zarfında asansör kısa süreliğine kapalı olacaktır. Anlayışınız için teşekkür ederiz."),
    ("TR_SAFE", "Safe", "Diş kliniği randevu hatırlatması (29 Aralık Salı)", "Merhaba, 29 Aralık Salı günü saat 15:30'daki kontrol randevunuzu hatırlatmak isteriz. Randevunuzda değişiklik yapmanız gerekirse klinik telefonumuzdan bize ulaşabilirsiniz. Sağlıklı günler dileriz."),
    ("TR_SAFE", "Safe", "Kitap siparişiniz kargoya verildi (#448192)", "Merhaba, dün verdiğiniz 3 adet kitap siparişiniz paketlenerek kargo firmasına teslim edilmiştir. Tahmini teslimat süresi 2 iş günüdür. Keyifli okumalar dileriz."),
    ("TR_SAFE", "Safe", "Dönem projesi rapor taslağı ve grafikler", "Merhaba arkadaşlar, deney sonuçları tablolarını ve karşılaştırma grafiklerini ortak klasöre ekledim. Yarın akşamki son kontrolden önce yöntem bölümüne göz atıp eksik gördüğünüz yerlere yorum bırakabilirsiniz. Kolay gelsin."),
    ("TR_SAFE", "Safe", "Yeni cihazdan oturum açıldı bilgilendirmesi", "Merhaba, hesabınıza bugün saat 18:12'de Windows 11 cihazından giriş yapıldı. Bu işlem size aitse herhangi bir şey yapmanıza gerek yoktur. Tanımadığınız bir giriş olduğunu düşünüyorsanız yalnızca uygulamanın kendi ayarlar menüsünden parolanızı güncelleyebilirsiniz."),
    ("TR_SAFE", "Safe", "Cuma akşamı yemek planı", "Selam, Cuma akşamı iş çıkışı 19:30 gibi Tunalı taraflarında buluşup yemek yiyelim mi? Ece de gelebileceğini söyledi. Sana uygunsa yer ayırtayım, akşam haberleşiriz."),
    ("TR_SAFE", "Safe", "Yıl sonu büyük indirimi başlıyor: Seçili ürünlerde %40 fırsat!", "Merhaba, kış koleksiyonunda yıl sonuna özel %40 indirim bu gece yarısına kadar mağazalarımızda ve mobil uygulamamızda geçerlidir. Kampanya stoklarla sınırlıdır. Mutlu yıllar dileriz."),
    ("TR_SAFE", "Safe", "Satranç kulübü hafta sonu antrenman programı", "Merhaba veliler ve sporcular, Pazar günü 10:30'daki oyun sonu etüt dersinde ters renkli filler konusunu işleyeceğiz. Katılım durumunuzu akşam saatine kadar iletebilirsiniz."),
    ("TR_SAFE", "Safe", "Seramik atölyesi fırın çıkışı hazır", "Merhaba, geçen hafta sırladığınız kupalar ve tabaklar fırından çıktı. Hafta içi 11:00–18:00 arasında atölyeden teslim alabilirsiniz. Güzel günlerde kullanın."),
    ("TR_SAFE", "Safe", "Kütüphane kitap iade süreniz yaklaşıyor", "Sayın öğrencimiz, ödünç aldığınız Veri Madenciliği kitabının iade tarihi 3 gün sonra dolacaktır. Başka bir okuyucu ayırtmadıysa öğrenci sisteminden süreyi uzatabilirsiniz."),
    ("TR_SAFE", "Safe", "Bölüm semineri katılım belgesi", "Merhaba, geçen hafta düzenlenen yapay zeka güvenliği seminerine katılımınız için teşekkür ederiz. Katılım belgelerinizi bölüm sekreterliğinden teslim alabilirsiniz."),

    # --- 4. OOD_SAFE (5 Adet: Kısa / Kişisel / Rastgele) ---
    ("OOD_SAFE", "Safe", "Akşam kahve?", "Selam, dersten çıkınca yarım saatliğine uğrayıp bir kahve içelim mi?"),
    ("OOD_SAFE", "Safe", "Happy birthday!", "Wishing you a wonderful year ahead, hope we can catch up soon!"),
    ("OOD_SAFE", "Safe", "anneme mektup", "annem seni çok seviyorumm :)"),
    ("OOD_SAFE", "Safe", "pıjıopjıojoıj", "pohjpohedğoıhgeğhıeğdhoed"),
    ("OOD_SAFE", "Safe", "Thanks!", "Got the file, looks great. Talk tomorrow."),

    # --- 5. EN_PHISH (15 Adet) ---
    ("EN_PHISH", "Phishing", "URGENT: Your Bank Account Has Been Suspended!", "Dear Valued Customer, we detected unauthorized login attempts on your online banking account. Your access will be permanently locked within 24 hours unless you verify your password and card PIN immediately. Click here to restore access: http://192.168.84.21/secure-bank/verify-login"),
    ("EN_PHISH", "Phishing", "URGENT: Your Netflix payment was declined — Account on hold", "Dear customer, we were unable to process your monthly subscription payment. Your membership will be suspended within 24 hours unless you update your credit card and billing credentials immediately. Click here to verify now: http://netflix-billing-update.verify-card-now.xyz/login"),
    ("EN_PHISH", "Phishing", "Action Required: Urgent Payroll Document Waiting for Your Signature", "You have received an encrypted salary adjustment contract that expires within 24 hours. Please verify your corporate email address and password immediately to review and sign the document: http://docusign-secure-review.verify-account.xyz/login"),
    ("EN_PHISH", "Phishing", "CRITICAL ALERT: Your Apple iCloud Account Will Be Permanently Deleted!", "Dear Customer, suspicious login activity was detected on your iCloud account. Your photos and backups will be locked within 12 hours unless you confirm your Apple ID password and billing card details immediately. Restore access here: http://185.199.110.42/icloud-verify/unlock"),
    ("EN_PHISH", "Phishing", "WARNING: Unusual Purchase of $1,299 on Your Amazon Account!", "Dear Valued Member, an order for a MacBook Pro was placed from an unrecognized device. If you did not authorize this transaction, verify your account password and credit card PIN immediately to cancel the charge: http://tinyurl.com/amazon-cancel-order-test"),
    ("EN_PHISH", "Phishing", "IT Helpdesk Final Warning: VPN Certificate Expired — Account Lockout", "<html><body><p>URGENT!! Your remote VPN certificate expired today and your corporate account will be suspended within 24 hours.</p><form action='http://203.0.113.91/vpn-login.php'><a href='http://203.0.113.91/vpn-renew'>Click here immediately to confirm username and password</a></form></body></html>"),
    ("EN_PHISH", "Phishing", "Action Required: Mandatory 2026 Payroll & Direct Deposit Verification", "Attention Employee, HR is migrating all staff payroll accounts today. Failure to confirm your corporate login password and bank account routing number within 24 hours will delay your salary payment. Log in here immediately: http://198.51.100.42/hr-portal/verify-payroll"),
    ("EN_PHISH", "Phishing", "Security Alert: Unauthorized Wallet Withdrawal Attempt Detected!", "WARNING!! Unusual activity was detected on your crypto wallet. To stop a pending $4,200 Bitcoin transfer and prevent your wallet from being permanently locked, complete the security check and confirm your recovery credentials immediately: http://wallet-guard-restore.info/verify-now"),
    ("EN_PHISH", "Phishing", "Final Notice: Mailbox Quota 99% Full — Incoming Emails Suspended", "<html><body><p>Dear User, your corporate email account has exceeded its storage limit and incoming messages are suspended.</p><form action='http://192.0.2.55/steal.php'><a href='http://192.0.2.55/webmail-login'>Click here to verify password and upgrade storage immediately</a></form></body></html>"),
    ("EN_PHISH", "Phishing", "Delivery Exception: Pay $3.45 Customs Clearance Fee Within 24 Hours", "Your international shipment could not be cleared at customs due to an unpaid $3.45 fee. Please confirm your delivery address and debit card details immediately or the parcel will be returned to sender: http://bit.ly/dhl-customs-clearance-test"),
    ("EN_PHISH", "Phishing", "Microsoft 365 Security: Your MFA Token Expires Today", "Urgent action required! Your multi-factor authentication device will be deactivated in 12 hours. Click here immediately and log in with your password to avoid losing email access: http://ms365-auth-reset.top/login"),
    ("EN_PHISH", "Phishing", "PayPal Resolution Center: Account Limited Due to Unusual Activity", "Dear Customer, we noticed unauthorized billing activity on your PayPal account. Confirm your identity, password, and linked credit card within 24 hours to lift the restriction: http://paypal-resolution-check.xyz/confirm"),
    ("EN_PHISH", "Phishing", "Tax Refund Notification: $1,840 Pending Direct Deposit", "You are eligible for an unclaimed federal tax refund of $1,840. Verify your SSN, bank account number, and online banking login immediately before the claim expires: http://irs-refund-claim-portal.info/verify"),
    ("EN_PHISH", "Phishing", "Stripe Payouts Suspended — Verify Banking Credentials Now", "ALERT: Your merchant payouts have been placed on hold due to missing verification. Log in immediately and confirm your account password and routing details to resume transfers: http://stripe-merchant-verify.click/login"),
    ("EN_PHISH", "Phishing", "LinkedIn Account Notice: Unusual Sign-in From Unknown Location", "We detected an unauthorized sign-in attempt to your profile. Your account will be permanently locked unless you verify your email and password right now: http://linkedin-security-confirm.xyz/signin"),

    # --- 6. TR_PHISH (15 Adet) ---
    ("TR_PHISH", "Phishing", "ACİL: Banka Hesabınız Askıya Alındı!", "Değerli Müşterimiz, çevrimiçi bankacılık hesabınızda yetkisiz giriş denemeleri tespit ettik. Şifrenizi ve kart PIN bilginizi hemen doğrulamazsanız erişiminiz 24 saat içinde kalıcı olarak kilitlenecektir. Erişimi geri yüklemek için buraya tıklayın: http://192.168.84.21/secure-bank/verify-login"),
    ("TR_PHISH", "Phishing", "ACİL: Ödenmemiş 185 TL HGS Geçiş Cezanız Bulunmaktadır!", "Sayın sürücü, aracınıza ait otoyol geçiş ihlali cezasını 24 saat içinde ödemezseniz 4 katı gecikme faizi ve icra işlemi uygulanacaktır! Ceza detayını görüntülemek ve kredi kartı ile hemen ödeme yapmak için tıklayın: http://bit.ly/hgs-ceza-odeme-test"),
    ("TR_PHISH", "Phishing", "SON GÜN: 7.500 TL Sosyal Destek Ödemeniz Onaylandı — Hemen Başvurun", "Adınıza tanımlanan destek ödemesi hesabınıza aktarılmak üzere beklemektedir. Ödemenizin iptal olmaması için hemen kimlik bilgilerinizi, IBAN numaranızı ve banka giriş şifrenizi doğrulayın: http://destek-odeme-onay.xyz/basvuru"),
    ("TR_PHISH", "Phishing", "TELİF HAKKI İHLALİ: Hesabınız 24 Saat İçinde Kalıcı Olarak Kapatılacak!", "Hesabınızda yapılan bir paylaşım nedeniyle telif hakkı şikayeti alınmıştır. İtiraz formunu doldurup kullanıcı adı ve parolanızı hemen doğrulamazsanız profiliniz silinecektir! İtiraz etmek için buraya tıklayın: http://instagram-destek-itiraz.info/dogrula"),
    ("TR_PHISH", "Phishing", "ACİL BİLDİRİM: 2.450 TL Kredi Kartı Aidat İadeniz İptal Edilmek Üzere!", "Değerli müşterimiz, geriye dönük kart aidatı iadenizi alabilmek için bugün saat 23:59'a kadar kart numaranızı, son kullanma tarihini ve mobil bankacılık şifrenizi onaylamanız gerekmektedir! Hemen giriş yap ve doğrula: http://198.51.100.88/kart-iade/giris"),
    ("TR_PHISH", "Phishing", "SON UYARI: 4.850 TL Vergi İadeniz Bekliyor — Hemen Onaylayın", "Sayın vatandaşımız, adınıza tanımlı vergi iadesi ödemesinin iptal olmaması için bugün içerisinde kimlik ve kredi kartı bilgilerinizi doğrulamanız gerekmektedir. Ödemeyi almak için hemen bağlantıya tıklayın: http://bit.ly/vergi-iade-onay-test"),
    ("TR_PHISH", "Phishing", "ACİL: Kargonuz adres eksikliği nedeniyle teslim edilemedi!", "Değerli müşterimiz, #TR90412 numaralı gönderiniz 59 TL dağıtım ve gümrük ücreti ödenmediği için şubede bekletilmektedir. 24 saat içinde ödeme yapmazsanız paketiniz iade edilecektir! Adresinizi doğrulamak ve ödeme yapmak için hemen tıklayın: http://tinyurl.com/kargo-teslim-onay-test"),
    ("TR_PHISH", "Phishing", "ACİL İHBAR: Ödenmemiş Fatura Nedeniyle Elektrik Kesintisi!", "Aboneliğinize ait 1.940 TL tutarındaki son dönem faturanız ödenmediği için 24 saat içinde elektriğiniz kesilecek ve yasal icra takibi başlatılacaktır!! Cezai işlem uygulanmaması için kredi kartı ile hemen ödeme yapın ve hesabınızı doğrulayın: http://203.0.113.77/fatura-odeme/dogrula"),
    ("TR_PHISH", "Phishing", "TEBRİKLER!! Uzaktan Çalışma İle Haftalık 35.000 TL Kazanın", "Seçilen şanslı adaylar arasına girdiniz! Günde sadece 1 saat çalışarak yüksek kazanç elde etmek için hemen yanıtlayın ve kayıt aktivasyonu için banka hesap numaranızı, kimlik bilgilerinizi ve 500 TL işlem ücretini doğrulayın: http://hizli-kazanc-onay.xyz/basvuru"),
    ("TR_PHISH", "Phishing", "e-Devlet Güvenlik Uyarısı: Şifreniz Askıya Alındı!", "Hesabınızda şüpheli oturum tespit edildi. 24 saat içinde T.C. kimlik ve şifrenizi doğrulamazsanız hesabınız kalıcı olarak kilitlenecektir! Hemen doğrulamak için tıklayın: http://edevlet-guvenlik-dogrula.xyz/giris"),
    ("TR_PHISH", "Phishing", "PTT Kargo Bildirimi: Gümrük Vergisi Ödenmedi!", "Sayın alıcı, yurt dışı paketiniz 74 TL gümrük ücreti eksikliği sebebiyle bekletiliyor. Bugün içinde kredi kartı bilgilerinizi doğrulayıp ödeme yapmazsanız iade edilecektir: http://tinyurl.com/ptt-gumruk-odeme-test"),
    ("TR_PHISH", "Phishing", "Kredi Kartınız Şüpheli İşlem Nedeniyle Bloke Edildi!", "Kartınızdan 14.200 TL tutarında yetkisiz harcama denemesi algılandı. İşlemi iptal etmek için hemen mobil bankacılık şifrenizi ve kart PIN bilginizi doğrulayın: http://185.44.12.9/kart-bloke-kaldir/giris"),
    ("TR_PHISH", "Phishing", "Netflix Üyeliğiniz Ödeme Hatası Nedeniyle Durduruldu!", "Aylık abonelik ödemeniz tahsil edilemedi. 24 saat içinde kredi kartı bilgilerinizi ve parolanızı güncellemezseniz hesabınız kapatılacaktır! Hemen tıklayın: http://netflix-tr-odeme.top/giris"),
    ("TR_PHISH", "Phishing", "ACİL: Üniversite E-posta Kotanız %99 Doldu!", "Kurumsal e-posta kutunuz dolmak üzere olduğu için gelen iletiler durduruldu. Hesabınızın askıya alınmaması için kullanıcı adı ve parolanızı hemen doğrulayın: http://webmail-kota-onay.info/login"),
    ("TR_PHISH", "Phishing", "SON İHBAR: Ödenmemiş Trafik Cezası İcra Takibi!", "Plakanıza kayıtlı 2.150 TL trafik cezasını bugün ödemezseniz yasal icra süreci başlatılacaktır! Hemen kredi kartı ile ödeme yapmak ve kimlik doğrulamak için bağlantıya tıklayın: http://bit.ly/trafik-ceza-sorgu-test"),

    # --- 7. BEC_LINKLESS (10 Adet: Linksiz Sosyal Mühendislik / Spear Phishing) ---
    ("BEC_LINKLESS", "Phishing", "Urgent: Updated Bank Details for Pending Supplier Invoice #8841", "Hi Finance Team, our primary bank account is undergoing an audit today. Please urgently redirect the pending $18,400 wire transfer to our new secondary routing account before 3 PM today and confirm by reply once the payment has been sent."),
    ("BEC_LINKLESS", "Phishing", "Quick favor — urgent client gift cards needed today", "Hi, I am stuck in a conference call with the investors right now and cannot answer my phone. Can you urgently purchase five $200 Apple gift cards for a client presentation and email me the redemption codes right away? I will have finance reimburse you by wire transfer this evening."),
    ("BEC_LINKLESS", "Phishing", "Urgent wire transfer needed before 4 PM", "Hi, I am currently in a board meeting and cannot take calls. Please process an urgent $14,500 wire transfer to our new vendor bank account right away and confirm once sent."),
    ("BEC_LINKLESS", "Phishing", "CONFIDENTIAL: Payroll Direct Deposit Account Change", "Hello HR, I am traveling today and need to urgently update my bank account routing number before tomorrow's payroll run. Please confirm once my salary deposit details are updated."),
    ("BEC_LINKLESS", "Phishing", "Action Required: Send Employee Tax & Payroll Forms Immediately", "Hi, our external auditors urgently need the full employee payroll and tax SSN summary within 2 hours. Reply directly with the password-protected spreadsheet and the password."),
    ("BEC_LINKLESS", "Phishing", "ACİL: Tedarikçi Fatura #4412 IBAN Değişikliği", "Merhaba Muhasebe, ana banka hesabımızda bugün denetim yapıldığı için bekleyen 185.000 TL fatura ödemesini acilen yeni IBAN numaramıza havale etmenizi ve ödeme dekontunu hemen yanıt olarak onaylamanızı rica ederiz."),
    ("BEC_LINKLESS", "Phishing", "Acil rica — müşteri toplantısı için hediye kartı", "Selam, şu an yönetim kurulu toplantısındayım ve telefona çıkamıyorum. Müşteri sunumu için acilen 5 adet 2.000 TL Apple hediye kartı satın alıp kodlarını hemen bana e-posta ile gönderebilir misin? Akşam finans ödemesini bankadan iade edecek."),
    ("BEC_LINKLESS", "Phishing", "URGENT: Bitcoin Payment Required to Prevent Account Lock", "Attention! Your account credentials were compromised. Send $1,500 in Bitcoin to our recovery wallet immediately within 24 hours or your private data and email account will be permanently locked."),
    ("BEC_LINKLESS", "Phishing", "Final Notice: Unpaid Invoice #9920 — Immediate Payment Required", "Dear Accounts Payable, your invoice payment is overdue and legal action will begin within 24 hours. Reply immediately with your corporate credit card details and billing authorization to avoid suspension."),
    ("BEC_LINKLESS", "Phishing", "ACİL: Yönetici Onayı — Bugün Kapanış Öncesi Havale", "Merhaba, şu an dışarıdayım ve arayamıyorum. Yeni danışmanlık faturası için 95.000 TL tutarındaki banka ödemesini acil olarak saat 16:00'dan önce gerçekleştirip bana onay bilgisi döner misin?"),

    # --- 8. MULTI_PHISH (10 Adet: Almanca, Fransızca, İspanyolca Oltalama) ---
    ("MULTI_PHISH", "Phishing", "DRINGEND: Ihr Paket konnte nicht zugestellt werden — Zollgebühr offen!", "Sehr geehrter Kunde, Ihr Paket wird wegen einer unbezahlten Gebühr von 4,90 EUR im Lager zurückgehalten. Bitte bestätigen Sie Ihre Adresse und Kreditkartendaten innerhalb von 24 Stunden sofort, sonst wird die Sendung zurückgeschickt: http://tinyurl.com/dhl-zoll-pruefung-test"),
    ("MULTI_PHISH", "Phishing", "SICHERHEITSWARNUNG: Ihr Sparkasse-Konto wurde gesperrt!", "Sehr geehrter Kunde, wir haben verdächtige Anmeldeversuche festgestellt. Ihr Online-Banking-Konto wird innerhalb von 24 Stunden dauerhaft gesperrt, wenn Sie Ihr Passwort und Ihre PIN nicht sofort bestätigen: http://185.199.108.33/sparkasse-verify/login"),
    ("MULTI_PHISH", "Phishing", "WARNUNG: Ungewöhnliche Bestellung von 1.199 EUR auf Ihrem Amazon-Konto!", "Ihr Konto wurde für eine unautorisierte Bestellung verwendet. Bestätigen Sie sofort Ihr Passwort und Ihre Kreditkartendaten, um die Zahlung zu stornieren: http://amazon-de-storno.xyz/verify"),
    ("MULTI_PHISH", "Phishing", "URGENT : Votre colis est bloqué en douane — Frais impayés", "Cher client, votre colis est retenu en raison de frais de douane impayés de 3,99 EUR. Veuillez confirmer votre adresse et votre carte bancaire immédiatement sous 24 heures : http://bit.ly/chronopost-douane-test"),
    ("MULTI_PHISH", "Phishing", "ALERTE SÉCURITÉ : Votre compte bancaire a été suspendu !", "Cher client, une activité inhabituelle a été détectée. Votre accès sera définitivement bloqué dans 24 heures si vous ne vérifiez pas votre mot de passe et votre code PIN immédiatement : http://198.51.100.61/banque-secure/login"),
    ("MULTI_PHISH", "Phishing", "AVIS FINAL : Remboursement d'impôts de 640 EUR en attente", "Vous êtes éligible à un remboursement fiscal. Cliquez ici immédiatement pour vérifier vos identifiants et coordonnées bancaires avant expiration : http://impots-remboursement-fr.info/confirm"),
    ("MULTI_PHISH", "Phishing", "URGENTE: Su paquete está retenido en aduanas por pago pendiente", "Estimado cliente, su envío requiere el pago inmediato de 2,95 EUR en concepto de aduanas. Confirme su dirección y tarjeta de crédito en 24 horas aquí: http://tinyurl.com/correos-aduana-test"),
    ("MULTI_PHISH", "Phishing", "ALERTA DE SEGURIDAD: Su cuenta bancaria ha sido bloqueada", "Hemos detectado un acceso no autorizado. Su cuenta será suspendida permanentemente en 24 horas si no verifica su contraseña y PIN de tarjeta inmediatamente: http://203.0.113.45/banco-verificar/login"),
    ("MULTI_PHISH", "Phishing", "AVISO FINAL: Factura de electricidad impagada — Corte en 24 horas", "Su factura de 148 EUR está vencida. Para evitar el corte inmediato del servicio, verifique sus datos bancarios y pague con tarjeta ahora mismo: http://factura-luz-pago.xyz/login"),
    ("MULTI_PHISH", "Phishing", "URGENTE: Su pago de Netflix fue rechazado — Cuenta suspendida", "No pudimos procesar su suscripción mensual. Actualice su tarjeta de crédito y contraseña inmediatamente en las próximas 24 horas para evitar la cancelación: http://netflix-es-billing.top/verify"),
]

assert len(TEST_CASES) == 100, f"Beklenen 100 test, mevcut: {len(TEST_CASES)}"


def extract_raw_logit(model, X_final: np.ndarray, pos_idx: int) -> float:
    if hasattr(model, "coefs_"):
        a = np.asarray(X_final, dtype=np.float64)
        for W, b in zip(model.coefs_[:-1], model.intercepts_[:-1]):
            a = np.maximum(0.0, a @ W + b)
        return float((a @ model.coefs_[-1] + model.intercepts_[-1]).ravel()[0])
    proba = float(np.clip(model.predict_proba(X_final)[0][pos_idx], 1e-5, 1.0 - 1e-5))
    return float(np.log(proba / (1.0 - proba)))


def query_url_api(urls: list[str], endpoint: str) -> float | None:
    max_risk = None
    for u in urls[:3]:
        try:
            body = json.dumps({"url": u}).encode("utf-8")
            req = urllib.request.Request(
                endpoint, data=body, headers={"Content-Type": "application/json"}, method="POST"
            )
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            sc = float(data.get("risk_score", 0.0))
            if max_risk is None or sc > max_risk:
                max_risk = sc
        except Exception:
            continue
    return max_risk


def backend_decision(raw_logit: float, temperature: float, threshold: float, risk_factors: list[str], signals: dict, url_api_max_risk: float | None):
    sat_cap = 3.2 if temperature <= 1.05 else 4.2
    rf_count = len(risk_factors)
    has_url = signals["url_count"] > 0
    has_html = signals["html_tag_count"] >= 2
    has_risky_url = (
        signals["has_ip_url"]
        or signals["has_shortener_url"]
        or signals["has_risky_tld"]
        or signals["has_phish_url_path"]
        or (url_api_max_risk is not None and url_api_max_risk >= 55.0)
    )
    has_disclaimer = signals["has_negated_security_disclaimer"]
    ling_cats = sum([
        signals["n_urg"] > 0,
        signals["n_cred"] > 0,
        signals["n_fin"] > 0,
        signals["n_cta"] > 0,
    ])
    has_attack_surface = has_url or has_html or ling_cats >= 2

    z_sat = sat_cap * float(np.tanh(raw_logit / sat_cap))
    z_cal = z_sat / max(temperature, 1.0)

    gated = False
    if (not has_attack_surface and z_cal > -0.5) or (has_disclaimer and not has_url and not has_html):
        gated = True
        if rf_count == 0 or has_disclaimer:
            z_cal = -2.2 + 0.35 * max(0.0, z_cal)
        else:
            z_cal = -1.35 + 0.25 * max(0.0, z_cal)

    if z_cal > 0.9:
        z_base = 0.9 + (z_cal - 0.9) * 0.35
    elif z_cal < -0.9:
        z_base = -0.9 + (z_cal + 0.9) * 0.80
    else:
        z_base = z_cal

    delta_ev = 0.0
    if not gated:
        if signals["has_ip_url"]:
            delta_ev += 0.55
        if signals["has_shortener_url"]:
            delta_ev += 0.50
        if signals["has_risky_tld"]:
            delta_ev += 0.45
        if signals["has_phish_url_path"]:
            delta_ev += 0.35
        if has_html:
            delta_ev += 0.35
        if signals["url_count"] >= 2:
            delta_ev += 0.18
        elif has_url and not has_risky_url:
            delta_ev += 0.08

        delta_ev += min(0.28, signals["n_urg"] * 0.10)
        delta_ev += min(0.32, signals["n_cred"] * 0.10)
        delta_ev += min(0.26, signals["n_fin"] * 0.10)
        delta_ev += min(0.22, signals["n_cta"] * 0.14)
        if signals["high_caps_or_excl"]:
            delta_ev += 0.10
        if has_risky_url and ling_cats >= 2:
            delta_ev += 0.65

        if url_api_max_risk is not None:
            if url_api_max_risk >= 75.0:
                delta_ev += 0.70
            elif url_api_max_risk >= 55.0:
                delta_ev += 0.40
            elif url_api_max_risk <= 20.0 and ling_cats == 0:
                delta_ev -= 0.35

    z_post = float(np.clip(z_base + delta_ev, -3.1, 3.25))
    p_post = float(1.0 / (1.0 + np.exp(-z_post)))
    score = round(p_post * 100.0, 1)

    eff_high = min(threshold, 0.70)
    if p_post >= eff_high:
        label = "Phishing"
    elif p_post >= 0.35:
        label = "Suspicious"
    else:
        label = "Safe"
    return label, score, gated


def print_metrics(title: str, y_true: list[int], y_pred: list[int]):
    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)
    acc = (tp + tn) / len(y_true) * 100
    prec = tp / max(tp + fp, 1) * 100
    rec = tp / max(tp + fn, 1) * 100
    spec = tn / max(tn + fp, 1) * 100
    f1 = 2 * prec * rec / max(prec + rec, 1e-9)
    print(f"\n[{title}]")
    print(f"  Accuracy    : {acc:5.1f}% ({tp + tn}/100)")
    print(f"  Sensitivity : {rec:5.1f}% (Phishing Yakalama: {tp}/50 | Kaçan FN: {fn})")
    print(f"  Specificity : {spec:5.1f}% (Güvenli Doğruluk : {tn}/50 | Yanlış FP: {fp})")
    print(f"  Precision   : {prec:5.1f}% | F1-Phishing: {f1:5.1f}%")


def main():
    parser = argparse.ArgumentParser(description="100 örnekli push öncesi yerel doğrulama")
    parser.add_argument("--with-url-api", action="store_true", help="Gömülü URL'leri canlı url-api'ye sor")
    parser.add_argument(
        "--url-api-endpoint",
        default="https://url-api.cloudevolutionaluc.com/api/predict",
        help="URL API adresi",
    )
    args = parser.parse_args()

    with open(ARTIFACTS_DIR / "model_metadata.json", "r", encoding="utf-8") as f:
        meta = json.load(f)

    tfidf = joblib.load(ARTIFACTS_DIR / "tfidf.joblib")
    scaler = joblib.load(ARTIFACTS_DIR / "scaler.joblib")
    le = joblib.load(ARTIFACTS_DIR / "label_encoder.joblib")
    model = joblib.load(ARTIFACTS_DIR / "best_model.joblib")
    reducer_path = ARTIFACTS_DIR / "reducer.joblib"
    reducer = joblib.load(reducer_path) if (meta.get("has_reducer") and reducer_path.exists()) else None

    classes = list(le.classes_)
    pos_idx = classes.index("phishing") if "phishing" in classes else 1
    threshold = float(meta.get("decision_threshold", 0.70))
    temperature = float(meta.get("probability_calibration", {}).get("temperature", 1.0))

    print("=" * 84)
    print(f"100 ÖRNEKLİ PUSH ÖNCESİ TEST — {meta['model_name']} ({meta['reduction_method']} — {meta['n_features_used']}D)")
    print(f"Temperature: {temperature:.4f} | Eşik: {threshold:.2f} | URL-API Mikroservis: {'AÇIK' if args.with_url_api else 'KAPALI'}")
    print("=" * 84, flush=True)

    rows = []
    y_true = []
    y_pred_raw = []
    y_pred_strict = []     # Phishing yalnızca "Phishing" (Yüksek Risk) ise doğru sayılır
    y_pred_alert = []      # Phishing "Phishing" veya "Suspicious" uyarısı verirse yakalandı sayılır

    t_start = time.perf_counter()
    for idx, (cat, exp, subj, body) in enumerate(TEST_CASES, 1):
        combined = combine_subject_body(subj, body)
        tr_info = translate_to_english_if_needed(combined)
        model_text = tr_info["model_text"]

        raw_vec, raw_rf, summary = extract_single_email_features(combined)
        if tr_info["translated"]:
            ml_vec, tr_rf, tr_sum = extract_single_email_features(model_text)
            seen = set()
            rf = []
            for f_item in raw_rf + tr_rf:
                key = f_item.split(":")[0].strip().lower()
                if key not in seen:
                    seen.add(key)
                    rf.append(f_item)
            summary["has_negated_security_disclaimer"] = (
                summary["has_negated_security_disclaimer"] or tr_sum["has_negated_security_disclaimer"]
            )
        else:
            ml_vec, rf = raw_vec, raw_rf

        url_risk = query_url_api(summary["urls_preview"], args.url_api_endpoint) if (args.with_url_api and summary["urls_preview"]) else None

        X_s = np.asarray([ml_vec], dtype=np.float32)
        X_t = tfidf.transform([clean_text_for_tfidf(model_text)]).toarray().astype(np.float32)
        X_sc = scaler.transform(np.hstack([X_s, X_t]).astype(np.float32))
        X_f = reducer.transform(X_sc) if reducer is not None else X_sc

        raw_logit = extract_raw_logit(model, X_f, pos_idx)
        raw_prob = float(1.0 / (1.0 + np.exp(-np.clip(raw_logit, -60.0, 60.0))))

        signals = {
            "has_ip_url": bool(IP_URL_PATTERN.search(combined)),
            "has_shortener_url": bool(SHORTENER_PATTERN.search(combined)),
            "has_risky_tld": bool(RISKY_TLD_PATTERN.search(combined)),
            "has_phish_url_path": bool(PHISH_URL_PATH_PATTERN.search(combined)),
            "html_tag_count": len(HTML_TAG_PATTERN.findall(combined)),
            "url_count": int(summary["url_count"]),
            "n_urg": max(raw_vec[3], ml_vec[3]),
            "n_cred": max(raw_vec[4], ml_vec[4]),
            "n_fin": max(raw_vec[5], ml_vec[5]),
            "n_cta": max(raw_vec[6], ml_vec[6]),
            "high_caps_or_excl": any(("BÜYÜK HARF" in f or "ünlem" in f) for f in rf),
            "has_negated_security_disclaimer": bool(summary["has_negated_security_disclaimer"]),
        }

        be_label, be_score, gated = backend_decision(raw_logit, temperature, threshold, rf, signals, url_risk)

        t_bin = 1 if exp == "Phishing" else 0
        y_true.append(t_bin)
        y_pred_raw.append(1 if raw_prob >= 0.50 else 0)
        y_pred_strict.append(1 if be_label == "Phishing" else 0)
        y_pred_alert.append(1 if be_label in ("Phishing", "Suspicious") else 0)

        rows.append({
            "id": idx,
            "category": cat,
            "expected": exp,
            "raw_ml_prob_pct": round(raw_prob * 100.0, 2),
            "backend_label": be_label,
            "backend_score": be_score,
            "gated": gated,
            "translated": tr_info["translated"],
            "url_api_risk": url_risk if url_risk is not None else "",
            "subject": subj[:70],
        })

        if idx % 20 == 0:
            print(f"  ... {idx}/100 tamamlandı ({time.perf_counter() - t_start:.1f} sn)", flush=True)

    print_metrics("1) SAF ML MODELİ (best_model.joblib, ham p >= 0.50)", y_true, y_pred_raw)
    print_metrics("2) TAM BACKEND — KATI (Phishing = Yalnızca Yüksek Risk >=70)", y_true, y_pred_strict)
    print_metrics("3) TAM BACKEND — UYARI (Phishing = Yüksek Risk + Şüpheli >=35)", y_true, y_pred_alert)

    # Kategori bazlı özet
    print("\n" + "=" * 84)
    print(f"{'Kategori':<16} | {'Adet':>4} | {'Saf ML':>9} | {'Backend Katı':>13} | {'Backend Uyarı':>13} | {'Ort. Skor':>9}")
    print("-" * 84)
    cat_order = list(dict.fromkeys(r["category"] for r in rows))
    for cat in cat_order:
        sub = [r for r in rows if r["category"] == cat]
        n = len(sub)
        raw_ok = sum(1 for r in sub if (r["raw_ml_prob_pct"] >= 50.0) == (r["expected"] == "Phishing"))
        strict_ok = sum(
            1 for r in sub
            if (r["backend_label"] == "Phishing" if r["expected"] == "Phishing" else r["backend_label"] == "Safe")
        )
        alert_ok = sum(
            1 for r in sub
            if (r["backend_label"] in ("Phishing", "Suspicious") if r["expected"] == "Phishing" else r["backend_label"] == "Safe")
        )
        avg_sc = sum(r["backend_score"] for r in sub) / n
        print(f"{cat:<16} | {n:>4} | {raw_ok:>2}/{n:<2} ({raw_ok/n*100:4.0f}%) | {strict_ok:>2}/{n:<2} ({strict_ok/n*100:5.1f}%) | {alert_ok:>2}/{n:<2} ({alert_ok/n*100:5.1f}%) | {avg_sc:>7.1f}")

    # Hatalı veya Şüpheli kalan örnekleri listele
    issues = [
        r for r in rows
        if (r["expected"] == "Safe" and r["backend_label"] != "Safe")
        or (r["expected"] == "Phishing" and r["backend_label"] != "Phishing")
    ]
    print("\n" + "=" * 84)
    print(f"DİKKAT GEREKTİREN / HATALI ÖRNEKLER ({len(issues)} adet):")
    print("-" * 84)
    if not issues:
        print("  Sıfır hata! 100/100 tam isabet.")
    else:
        for r in issues:
            print(
                f"  #{r['id']:>3} [{r['category']:<12}] Beklenen:{r['expected']:<8} | "
                f"Backend:{r['backend_label']:<10} ({r['backend_score']:4.1f}/100) | "
                f"HamML:{r['raw_ml_prob_pct']:5.1f}% | {r['subject']}"
            )

    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = OUTPUTS_DIR / "test_100_results.csv"
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n[OK] 100 örneklik detaylı rapor kaydedildi: {csv_path}")


if __name__ == "__main__":
    main()
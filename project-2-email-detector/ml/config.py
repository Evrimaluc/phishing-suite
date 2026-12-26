from pathlib import Path

# Temel Dizinler
ML_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ML_DIR.parent
DATA_PATH = ML_DIR / "phishing_email.csv"

OUTPUTS_DIR = ML_DIR / "outputs"
PREPROCESSED_DIR = OUTPUTS_DIR / "preprocessed"
EDA_PLOTS_DIR = OUTPUTS_DIR / "eda_and_reduction_plots"
MODELS_OUTPUT_DIR = OUTPUTS_DIR / "models"
COMPARISON_DIR = OUTPUTS_DIR / "comparison"
BEST_MODEL_DIR = OUTPUTS_DIR / "best_model"

# FastAPI backend'in doğrudan okuyacağı klasör
BACKEND_ARTIFACTS_DIR = PROJECT_ROOT / "backend" / "artifacts"

# Deney Hiperparametreleri (Strateji B — İyileştirilmiş)
RANDOM_STATE = 42
SAMPLES_PER_CLASS = 15000     # 15.000 safe + 15.000 phishing = 30.000 dengeli e-posta
TEST_SIZE = 0.20              # %80 Eğitim (24k) / %20 Test (6k)
TFIDF_MAX_FEATURES = 1200     # 1200 TF-IDF + 9 Uzunluktan Bağımsız Yapısal = 1209 boyut

# Boyut İndirgeme Ayarları
PCA_COMPONENTS = 64
ICA_COMPONENTS = 50
AUTOENCODER_LATENT_DIM = 64
MANIFOLD_VIZ_SAMPLES = 2000

# Karar Eşiği Kalibrasyonu (False Positive Kontrolü — F_beta)
CALIBRATION_BETA = 0.5               # Precision'a Recall'un 2 katı ağırlık verir
MIN_RECALL_FOR_CALIBRATION = 0.92    # Phishing yakalama oranı %92'nin altına düşmez

# Karşılaştırılacak Veri Temsilleri
REDUCTION_METHODS = ["Original", "PCA", "ICA", "LDA", "Autoencoder"]


def ensure_directories():
    for path in [
        OUTPUTS_DIR,
        PREPROCESSED_DIR,
        EDA_PLOTS_DIR,
        MODELS_OUTPUT_DIR,
        COMPARISON_DIR,
        BEST_MODEL_DIR,
        BACKEND_ARTIFACTS_DIR,
    ]:
        path.mkdir(parents=True, exist_ok=True)
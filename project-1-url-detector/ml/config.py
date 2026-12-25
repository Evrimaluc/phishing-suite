from pathlib import Path

# Temel Dizinler
ML_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ML_DIR.parent
DATA_PATH = ML_DIR / "malicious_phish.csv"

OUTPUTS_DIR = ML_DIR / "outputs"
OUTPUT_DIR = OUTPUTS_DIR  # prepare_dataset.py ile tam uyumluluk
PREPROCESSED_DIR = OUTPUTS_DIR / "preprocessed"
EDA_PLOTS_DIR = OUTPUTS_DIR / "eda_and_reduction_plots"
MODELS_OUTPUT_DIR = OUTPUTS_DIR / "models"
COMPARISON_DIR = OUTPUTS_DIR / "comparison"
BEST_MODEL_DIR = OUTPUTS_DIR / "best_model"

# Backend'in doğrudan kullanacağı artifacts klasörü
BACKEND_ARTIFACTS_DIR = PROJECT_ROOT / "backend" / "artifacts"

# Deney Hiperparametreleri
RANDOM_STATE = 42
SAMPLES_PER_CLASS = 10000     # 4 sınıf x 10.000 = 40.000 dengeli örnek (32.000 train / 8.000 test)
TEST_SIZE = 0.20              # %80 Eğitim / %20 Test
TFIDF_MAX_FEATURES = 500      # 500 TF-IDF + 30 Lexical = 530 boyut

# Boyut İndirgeme Bileşen Sayıları
PCA_COMPONENTS = 64
ICA_COMPONENTS = 50
AUTOENCODER_LATENT_DIM = 64
MANIFOLD_VIZ_SAMPLES = 2000   # t-SNE ve LLE 2B görselleştirme örnek sayısı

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
import time
from preprocessing import run_preprocessing
from models import (
    train_knn,
    train_naive_bayes,
    train_decision_tree,
    train_logistic_regression,
    train_ann,
    train_svm,
    train_random_forest,
    train_xgboost,
)
from comparison import run_comparison


def main():
    total_start = time.perf_counter()

    # 1. Ön işleme, 824 öznitelik çıkarımı ve boyut indirgeme (PCA, ICA, LDA, Autoencoder + t-SNE & LLE)
    run_preprocessing()

    # 2. 8 algoritmayı kendi ayrı modüllerinden çağırıp eğit (8 x 5 = 40 deney)
    all_results = []
    model_runners = [
        train_knn,
        train_naive_bayes,
        train_decision_tree,
        train_logistic_regression,
        train_ann,
        train_svm,
        train_random_forest,
        train_xgboost,
    ]

    for runner in model_runners:
        model_results = runner.run()
        all_results.extend(model_results)

    # 3. 40 deneyi kıyasla, makale tablo/grafiklerini üret ve en iyi modeli paketle
    run_comparison(all_results)

    total_min = (time.perf_counter() - total_start) / 60.0
    print("=" * 70, flush=True)
    print(f"PROJE 2 TÜM ML SÜRECİ TAMAMLANDI! Toplam süre: {total_min:.2f} dakika", flush=True)
    print("=" * 70, flush=True)


if __name__ == "__main__":
    main()
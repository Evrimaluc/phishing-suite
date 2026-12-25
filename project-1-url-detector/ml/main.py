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

    # 1. Ön işleme, özellik çıkarımı ve boyut indirgeme
    run_preprocessing()

    # 2. 8 algoritmayı kendi ayrı modüllerinden çağırıp eğit (8 × 5 = 40 deney)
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

    # 3. 40 deneyi kıyasla, grafikleri üret ve en iyi modeli deploy paketi olarak kaydet
    run_comparison(all_results)

    total_min = (time.perf_counter() - total_start) / 60.0
    print("=" * 70)
    print(f"TÜM ML SÜRECİ BAŞARIYLA TAMAMLANDI! Toplam süre: {total_min:.2f} dakika")
    print("=" * 70)


if __name__ == "__main__":
    main()
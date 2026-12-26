import sys
from pathlib import Path

ML_DIR = str(Path(__file__).resolve().parents[1])
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

from sklearn.neighbors import KNeighborsClassifier
from evaluation import train_and_evaluate_across_reductions


def run():
    return train_and_evaluate_across_reductions(
        model_slug="knn",
        model_display_name="K-Nearest Neighbour (KNN)",
        model_factory=lambda: KNeighborsClassifier(
            n_neighbors=7,
            weights="distance",
            n_jobs=-1,
        ),
    )


if __name__ == "__main__":
    run()
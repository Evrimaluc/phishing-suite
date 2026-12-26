import sys
from pathlib import Path

ML_DIR = str(Path(__file__).resolve().parents[1])
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

from sklearn.ensemble import RandomForestClassifier
import config
from evaluation import train_and_evaluate_across_reductions


def run():
    return train_and_evaluate_across_reductions(
        model_slug="random_forest",
        model_display_name="Random Forest",
        model_factory=lambda: RandomForestClassifier(
            n_estimators=200,
            max_depth=30,
            min_samples_leaf=2,
            n_jobs=-1,
            random_state=config.RANDOM_STATE,
        ),
    )


if __name__ == "__main__":
    run()
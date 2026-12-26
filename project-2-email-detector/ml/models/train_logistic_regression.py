import sys
from pathlib import Path

ML_DIR = str(Path(__file__).resolve().parents[1])
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

from sklearn.linear_model import LogisticRegression
import config
from evaluation import train_and_evaluate_across_reductions


def run():
    return train_and_evaluate_across_reductions(
        model_slug="logistic_regression",
        model_display_name="Logistic Regression",
        model_factory=lambda: LogisticRegression(
            max_iter=1000,
            random_state=config.RANDOM_STATE,
        ),
    )


if __name__ == "__main__":
    run()
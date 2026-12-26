import sys
from pathlib import Path

ML_DIR = str(Path(__file__).resolve().parents[1])
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

from sklearn.tree import DecisionTreeClassifier
import config
from evaluation import train_and_evaluate_across_reductions


def run():
    return train_and_evaluate_across_reductions(
        model_slug="decision_tree",
        model_display_name="Decision Tree",
        model_factory=lambda: DecisionTreeClassifier(
            max_depth=25,
            min_samples_split=5,
            random_state=config.RANDOM_STATE,
        ),
    )


if __name__ == "__main__":
    run()
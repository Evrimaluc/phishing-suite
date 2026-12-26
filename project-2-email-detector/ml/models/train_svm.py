import sys
from pathlib import Path

ML_DIR = str(Path(__file__).resolve().parents[1])
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV
import config
from evaluation import train_and_evaluate_across_reductions


def run():
    def build_svm():
        base_svc = LinearSVC(
            C=1.0,
            max_iter=3000,
            dual="auto",
            random_state=config.RANDOM_STATE,
        )
        return CalibratedClassifierCV(base_svc, cv=3, method="sigmoid")

    return train_and_evaluate_across_reductions(
        model_slug="svm",
        model_display_name="Support Vector Machine (SVM)",
        model_factory=build_svm,
    )


if __name__ == "__main__":
    run()
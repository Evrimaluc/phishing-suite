import sys
from pathlib import Path

ML_DIR = str(Path(__file__).resolve().parents[1])
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

from xgboost import XGBClassifier
import config
from evaluation import train_and_evaluate_across_reductions


def run():
    return train_and_evaluate_across_reductions(
        model_slug="xgboost",
        model_display_name="XGBoost",
        model_factory=lambda: XGBClassifier(
            n_estimators=300,
            max_depth=5,
            learning_rate=0.08,
            subsample=0.85,
            colsample_bytree=0.70,
            min_child_weight=3,
            reg_lambda=2.0,
            reg_alpha=0.5,
            eval_metric="logloss",
            n_jobs=-1,
            random_state=config.RANDOM_STATE,
        ),
    )


if __name__ == "__main__":
    run()
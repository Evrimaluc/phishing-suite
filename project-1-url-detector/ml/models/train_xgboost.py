from xgboost import XGBClassifier
import config
from evaluation import train_and_evaluate_across_reductions


def run():
    return train_and_evaluate_across_reductions(
        model_slug="xgboost",
        model_display_name="XGBoost",
        model_factory=lambda: XGBClassifier(
            n_estimators=200,
            max_depth=8,
            learning_rate=0.1,
            subsample=0.8,
            colsample_bytree=0.8,
            tree_method="hist",
            random_state=config.RANDOM_STATE,
            n_jobs=-1,
        ),
    )


if __name__ == "__main__":
    run()
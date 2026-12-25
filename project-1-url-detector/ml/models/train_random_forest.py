from sklearn.ensemble import RandomForestClassifier
import config
from evaluation import train_and_evaluate_across_reductions


def run():
    return train_and_evaluate_across_reductions(
        model_slug="random_forest",
        model_display_name="Random Forest",
        model_factory=lambda: RandomForestClassifier(
            n_estimators=200,
            max_depth=25,
            min_samples_split=5,
            max_features="sqrt",
            random_state=config.RANDOM_STATE,
            n_jobs=-1,
        ),
    )


if __name__ == "__main__":
    run()
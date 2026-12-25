from sklearn.linear_model import LogisticRegression
import config
from evaluation import train_and_evaluate_across_reductions


def run():
    return train_and_evaluate_across_reductions(
        model_slug="logistic_regression",
        model_display_name="Logistic Regression",
        model_factory=lambda: LogisticRegression(
            max_iter=1000,
            C=1.0,
            random_state=config.RANDOM_STATE,
        ),
    )


if __name__ == "__main__":
    run()
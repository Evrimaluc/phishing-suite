from sklearn.naive_bayes import GaussianNB
from evaluation import train_and_evaluate_across_reductions


def run():
    return train_and_evaluate_across_reductions(
        model_slug="naive_bayes",
        model_display_name="Gaussian Naive Bayes",
        model_factory=lambda: GaussianNB(),
    )


if __name__ == "__main__":
    run()
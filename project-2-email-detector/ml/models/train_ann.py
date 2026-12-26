import sys
from pathlib import Path

ML_DIR = str(Path(__file__).resolve().parents[1])
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

from sklearn.neural_network import MLPClassifier
import config
from evaluation import train_and_evaluate_across_reductions


def run():
    return train_and_evaluate_across_reductions(
        model_slug="ann",
        model_display_name="Artificial Neural Network (MLP)",
        model_factory=lambda: MLPClassifier(
            hidden_layer_sizes=(128, 64),
            activation="relu",
            solver="adam",
            alpha=0.15,
            batch_size=256,
            learning_rate_init=1e-3,
            max_iter=50,
            early_stopping=True,
            validation_fraction=0.1,
            n_iter_no_change=6,
            random_state=config.RANDOM_STATE,
        ),
    )


if __name__ == "__main__":
    run()
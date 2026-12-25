import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.neural_network import MLPRegressor


class BottleneckAutoencoder(BaseEstimator, TransformerMixin):
    """
    Simetrik darbogaz (Input -> hidden_dim -> latent_dim -> hidden_dim -> Input)
    Autoencoder. Egitim sonrasi sadece Encoder katmanlarini kullanarak
    latent_dim boyutlu temsili uretir.
    """

    def __init__(
        self,
        hidden_dim: int = 256,
        latent_dim: int = 64,
        max_iter: int = 35,
        batch_size: int = 256,
        random_state: int = 42,
    ):
        self.hidden_dim = hidden_dim
        self.latent_dim = latent_dim
        self.max_iter = max_iter
        self.batch_size = batch_size
        self.random_state = random_state

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=np.float32)
        self.model_ = MLPRegressor(
            hidden_layer_sizes=(self.hidden_dim, self.latent_dim, self.hidden_dim),
            activation="relu",
            solver="adam",
            alpha=1e-4,
            batch_size=self.batch_size,
            learning_rate_init=1e-3,
            max_iter=self.max_iter,
            early_stopping=True,
            n_iter_no_change=5,
            random_state=self.random_state,
            verbose=False,
        )
        self.model_.fit(X, X)
        self.loss_curve_ = list(self.model_.loss_curve_)
        return self

    def transform(self, X):
        X = np.asarray(X, dtype=np.float32)
        # Encoder Katman 1: Input -> hidden_dim (ReLU)
        h1 = np.maximum(0.0, X @ self.model_.coefs_[0] + self.model_.intercepts_[0])
        # Encoder Katman 2 (Bottleneck): hidden_dim -> latent_dim (ReLU)
        latent = np.maximum(0.0, h1 @ self.model_.coefs_[1] + self.model_.intercepts_[1])
        return latent.astype(np.float32)

    def reconstruction_mse(self, X) -> float:
        X = np.asarray(X, dtype=np.float32)
        reconstructed = self.model_.predict(X)
        return float(np.mean((X - reconstructed) ** 2))
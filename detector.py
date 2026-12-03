"""Fit and score Isolation Forest or Local Outlier Factor."""

import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def fit(features, method="isolation_forest"):
    if len(features) < 20:
        raise ValueError(
            "Provide at least 20 normal training observations"
        )

    if method == "isolation_forest":
        model = IsolationForest(
            random_state=42,
            n_estimators=100,
        )

    elif method == "lof":
        model = make_pipeline(
            StandardScaler(),
            LocalOutlierFactor(
                n_neighbors=min(20, len(features) - 1),
                novelty=True,
                n_jobs=1,
            ),
        )

    else:
        raise ValueError(f"Unknown detection method: {method}")

    return model.fit(features)


def score(model, features):
    values = -model.score_samples(features)
    return pd.Series(values, index=features.index)
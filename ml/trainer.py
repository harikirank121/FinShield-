"""Leakage-free Scikit-learn fraud model training, evaluation, and versioning."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import joblib
import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.features import FEATURE_COLUMNS, compute_batch_features_causal


def _build_classifier(algorithm: str, random_state: int = 42):
    algo = algorithm.lower()
    if algo == "logistic_regression":
        return LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            random_state=random_state,
        )
    if algo == "gradient_boosting":
        return GradientBoostingClassifier(
            n_estimators=120,
            learning_rate=0.08,
            max_depth=4,
            random_state=random_state,
        )
    return RandomForestClassifier(
        n_estimators=150,
        max_depth=10,
        min_samples_leaf=3,
        class_weight="balanced_subsample",
        random_state=random_state,
        n_jobs=-1,
    )


def train_fraud_model(
    df: pd.DataFrame,
    artifacts_dir: Path,
    algorithm: str = "random_forest",
    use_smote: bool = True,
    test_size: float = 0.25,
    version_tag: Optional[str] = None,
    random_state: int = 42,
) -> Dict[str, Any]:
    """
    Train a fraud detection classifier without data leakage:
    1. Sort chronologically and perform temporal holdout split BEFORE any scaling/resampling.
    2. Compute causal features (each row sees only past history).
    3. Apply imputer/scaler and optional SMOTE strictly on the training split.
    4. Evaluate on the untouched natural test distribution.
    """
    if "is_known_fraud" not in df.columns:
        raise ValueError("Training dataset must include 'is_known_fraud' labels.")

    labeled = df[df["is_known_fraud"].notna()].copy()
    if len(labeled) < 40:
        raise ValueError("At least 40 labeled transactions are required for model training.")

    labeled["is_known_fraud"] = labeled["is_known_fraud"].astype(int)
    if labeled["is_known_fraud"].nunique() < 2:
        raise ValueError("Training dataset must contain both legitimate and fraud examples.")

    labeled["_ts"] = pd.to_datetime(labeled["transaction_timestamp"], format="ISO8601", utc=True)
    labeled = labeled.sort_values(["_ts", "transaction_id"]).reset_index(drop=True)

    # Causal feature engineering (each row uses only prior transactions)
    X_all = compute_batch_features_causal(labeled)
    y_all = labeled["is_known_fraud"].values

    # Temporal split (prevents future leakage); fall back to stratified only if split lacks both classes
    split_idx = int(len(labeled) * (1.0 - test_size))
    X_train_raw, X_test_raw = X_all.iloc[:split_idx].copy(), X_all.iloc[split_idx:].copy()
    y_train, y_test = y_all[:split_idx], y_all[split_idx:]

    if len(np.unique(y_train)) < 2 or len(np.unique(y_test)) < 2:
        from sklearn.model_selection import train_test_split

        X_train_raw, X_test_raw, y_train, y_test = train_test_split(
            X_all,
            y_all,
            test_size=test_size,
            stratify=y_all,
            random_state=random_state,
        )

    # Fit preprocessing strictly on X_train_raw
    preprocessor = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    X_train_proc = preprocessor.fit_transform(X_train_raw)
    X_test_proc = preprocessor.transform(X_test_raw)

    # Optional SMOTE applied ONLY inside training partition
    X_fit, y_fit = X_train_proc, y_train
    smote_applied = False
    minority_count = int(np.sum(y_train == 1))
    if use_smote and minority_count >= 6 and minority_count < int(np.sum(y_train == 0)) * 0.5:
        k_neighbors = min(5, minority_count - 1)
        smote = SMOTE(sampling_strategy=0.35, k_neighbors=k_neighbors, random_state=random_state)
        X_fit, y_fit = smote.fit_resample(X_train_proc, y_train)
        smote_applied = True

    clf = _build_classifier(algorithm=algorithm, random_state=random_state)
    clf.fit(X_fit, y_fit)

    # Evaluate on untouched test set
    y_prob = clf.predict_proba(X_test_proc)[:, 1]
    y_pred = (y_prob >= 0.5).astype(int)

    roc_auc = float(roc_auc_score(y_test, y_prob))
    pr_auc = float(average_precision_score(y_test, y_prob))
    f1 = float(f1_score(y_test, y_pred, zero_division=0))
    precision = float(precision_score(y_test, y_pred, zero_division=0))
    recall = float(recall_score(y_test, y_pred, zero_division=0))
    tn, fp, fn, tp = confusion_matrix(y_test, y_pred, labels=[0, 1]).ravel()

    # Collect training feature statistics & importances for explainability
    feature_stats = {
        col: {
            "mean": float(X_train_raw[col].mean()),
            "std": float(X_train_raw[col].std(ddof=0)) or 1.0,
        }
        for col in FEATURE_COLUMNS
    }
    feature_importances: Dict[str, float] = {}
    linear_coefs: Dict[str, float] = {}
    if hasattr(clf, "feature_importances_"):
        feature_importances = {
            col: float(imp) for col, imp in zip(FEATURE_COLUMNS, clf.feature_importances_)
        }
    elif hasattr(clf, "coef_"):
        linear_coefs = {col: float(c) for col, c in zip(FEATURE_COLUMNS, clf.coef_[0])}

    tag = version_tag or f"v{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = artifacts_dir / f"finshield_{tag}.joblib"

    bundle = {
        "version_tag": tag,
        "algorithm": algorithm,
        "feature_columns": FEATURE_COLUMNS,
        "preprocessor": preprocessor,
        "classifier": clf,
        "feature_stats": feature_stats,
        "feature_importances": feature_importances,
        "linear_coefs": linear_coefs,
        "smote_applied": smote_applied,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    joblib.dump(bundle, artifact_path)

    return {
        "version_tag": tag,
        "algorithm": algorithm,
        "artifact_path": str(artifact_path),
        "feature_columns": FEATURE_COLUMNS,
        "hyperparameters": {
            "algorithm": algorithm,
            "smote_applied": smote_applied,
            "test_size": test_size,
            "random_state": random_state,
        },
        "train_samples": int(len(X_train_raw)),
        "test_samples": int(len(X_test_raw)),
        "fraud_rate_train": round(float(np.mean(y_train)), 5),
        "fraud_rate_test": round(float(np.mean(y_test)), 5),
        "roc_auc": round(roc_auc, 4),
        "pr_auc": round(pr_auc, 4),
        "f1_score": round(f1, 4),
        "precision_score": round(precision, 4),
        "recall_score": round(recall, 4),
        "confusion_matrix": {
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "tp": int(tp),
        },
    }

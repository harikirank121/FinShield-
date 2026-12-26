"""Tests for causal feature engineering and leakage-free ML model training."""

from pathlib import Path

import pandas as pd

from ml.features import FEATURE_COLUMNS, compute_batch_features_causal
from ml.trainer import train_fraud_model
from pipelines.synthetic_generator import generate_synthetic_transactions


def test_causal_features_have_no_future_leakage():
    base_records = generate_synthetic_transactions(count=30, fraud_rate=0.1, seed=11)
    df_base = pd.DataFrame(base_records)
    feats_base = compute_batch_features_causal(df_base)

    # Append future high-value transactions and verify earlier features do NOT change
    extra_records = generate_synthetic_transactions(count=20, fraud_rate=0.2, seed=99)
    # Shift extra timestamps strictly into the future
    for i, r in enumerate(extra_records):
        r["transaction_timestamp"] = f"2027-05-01T10:{i:02d}:00+00:00"
    df_extended = pd.DataFrame(base_records + extra_records)
    feats_extended = compute_batch_features_causal(df_extended).iloc[: len(df_base)]

    pd.testing.assert_frame_equal(feats_base.reset_index(drop=True), feats_extended.reset_index(drop=True))


def test_leakage_free_training_and_artifact_creation(tmp_path: Path):
    records = generate_synthetic_transactions(count=220, fraud_rate=0.12, seed=55)
    df = pd.DataFrame(records)
    metrics = train_fraud_model(
        df=df,
        artifacts_dir=tmp_path,
        algorithm="random_forest",
        use_smote=True,
        test_size=0.25,
        version_tag="test_v1",
    )
    assert metrics["version_tag"] == "test_v1"
    assert Path(metrics["artifact_path"]).exists()
    assert metrics["feature_columns"] == FEATURE_COLUMNS
    assert 0.0 <= metrics["roc_auc"] <= 1.0
    assert 0.0 <= metrics["pr_auc"] <= 1.0
    assert metrics["train_samples"] + metrics["test_samples"] == len(df)

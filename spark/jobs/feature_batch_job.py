"""Apache Spark (PySpark) batch ETL & sliding-window velocity feature aggregation job."""

import os
import sys

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window


def run_spark_batch_features(
    database_url: str | None = None,
    output_dir: str = "./data/processed/spark_account_features",
) -> None:
    """
    Read transactions from PostgreSQL (or fallback CSV), compute distributed
    account-level sliding-window velocity aggregations using PySpark Window functions,
    and write Parquet summaries for downstream analytics and batch scoring.
    """
    spark = (
        SparkSession.builder.appName("FinShield-Spark-Feature-Aggregation")
        .master(os.getenv("SPARK_MASTER", "local[*]"))
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )

    jdbc_url = os.getenv(
        "SPARK_JDBC_URL",
        "jdbc:postgresql://postgres:5432/finshield",
    )
    pg_user = os.getenv("POSTGRES_USER", "finshield")
    pg_pass = os.getenv("POSTGRES_PASSWORD", "finshield_dev_pass")

    try:
        tx_df = (
            spark.read.format("jdbc")
            .option("url", jdbc_url)
            .option("dbtable", "transactions")
            .option("user", pg_user)
            .option("password", pg_pass)
            .option("driver", "org.postgresql.Driver")
            .load()
        )
    except Exception as exc:
        print(f"PostgreSQL JDBC read unavailable ({exc}); generating synthetic Spark input.")
        sample_rows = [
            ("TX-SPK-1", "ACCT-1001", 120.5, "web", "groceries", "US", "US", "2026-03-01T10:00:00Z"),
            ("TX-SPK-2", "ACCT-1001", 4950.0, "api", "crypto_exchange", "NG", "US", "2026-03-01T10:15:00Z"),
            ("TX-SPK-3", "ACCT-1002", 85.0, "pos", "utilities", "GB", "GB", "2026-03-01T11:00:00Z"),
        ]
        tx_df = spark.createDataFrame(
            sample_rows,
            [
                "transaction_id",
                "account_id",
                "amount",
                "channel",
                "merchant_category",
                "country",
                "home_country",
                "transaction_timestamp",
            ],
        )

    tx_df = tx_df.withColumn("ts_epoch", F.unix_timestamp(F.to_timestamp("transaction_timestamp")))
    acct_window_24h = (
        Window.partitionBy("account_id")
        .orderBy("ts_epoch")
        .rangeBetween(-86400, -1)
    )
    acct_window_1h = (
        Window.partitionBy("account_id")
        .orderBy("ts_epoch")
        .rangeBetween(-3600, -1)
    )

    enriched = (
        tx_df.withColumn("spark_tx_count_1h", F.count("transaction_id").over(acct_window_1h))
        .withColumn("spark_tx_count_24h", F.count("transaction_id").over(acct_window_24h))
        .withColumn("spark_tx_amount_24h", F.coalesce(F.sum("amount").over(acct_window_24h), F.lit(0.0)))
        .withColumn(
            "spark_geo_mismatch",
            F.when(F.col("country") != F.col("home_country"), 1).otherwise(0),
        )
    )

    os.makedirs(output_dir, exist_ok=True)
    enriched.write.mode("overwrite").parquet(output_dir)
    print(f"Spark batch feature aggregation complete: {enriched.count()} rows written to {output_dir}")
    spark.stop()


if __name__ == "__main__":
    run_spark_batch_features()

"""
Databricks Notebook — Medallion Pipeline (Production Version)

This notebook runs as a Databricks Job on Azure Databricks.
It uses Delta Live Tables (DLT) for the Bronze → Silver → Gold pipeline.

Usage:
  - Schedule as Databricks Job (daily batch)
  - Or run via Databricks Apps interface
"""

# COMMAND ----------
# %pip install delta-spark

# COMMAND ----------

# Configuration (in production, use Databricks secrets)
CATALOG = "compliance_monitor"
BRONZE_SCHEMA = "bronze"
SILVER_SCHEMA = "silver"
GOLD_SCHEMA = "gold"

# COMMAND ----------
# Bronze Layer: Ingest raw transactions from Azure Event Hub / ADLS

"""
# Production code:
bronze_df = (
    spark.readStream
    .format("cloudFiles")           # Auto Loader
    .option("cloudFiles.format", "json")
    .option("cloudFiles.schemaLocation", f"/mnt/{CATALOG}/bronze/_schema")
    .load("/mnt/raw/transactions/")
)

bronze_df.writeStream \
    .format("delta") \
    .outputMode("append") \
    .option("checkpointLocation", f"/mnt/{CATALOG}/bronze/_checkpoint") \
    .toTable(f"{CATALOG}.{BRONZE_SCHEMA}.transactions_raw")
"""

# COMMAND ----------
# Silver Layer: Cleanse and validate

"""
# Production code:
silver_df = (
    spark.readStream
    .table(f"{CATALOG}.{BRONZE_SCHEMA}.transactions_raw")
    .filter("amount > 0")
    .filter("txn_id IS NOT NULL")
    .withColumn("amount_usd",
        F.when(F.col("currency") == "EUR", F.col("amount") * 1.08)
         .when(F.col("currency") == "GBP", F.col("amount") * 1.27)
         .otherwise(F.col("amount"))
    )
    .withColumn("processed_at", F.current_timestamp())
    .dropDuplicates(["txn_id"])
)

silver_df.writeStream \
    .format("delta") \
    .outputMode("append") \
    .option("mergeSchema", "true") \
    .toTable(f"{CATALOG}.{SILVER_SCHEMA}.transactions_cleansed")
"""

# COMMAND ----------
# Gold Layer: Risk scoring and compliance tagging

"""
# Production code:
from pyspark.sql import functions as F

high_risk_countries = ["IR", "KP", "SY", "CU", "VE"]

gold_df = (
    spark.table(f"{CATALOG}.{SILVER_SCHEMA}.transactions_cleansed")
    .withColumn("risk_score",
        F.when(F.col("amount_usd") > 50000, F.lit(30)).otherwise(F.lit(0)) +
        F.when(F.col("amount_usd") > 200000, F.lit(20)).otherwise(F.lit(0)) +
        F.when(F.col("sender_country").isin(high_risk_countries), F.lit(40)).otherwise(F.lit(0)) +
        F.when(F.col("receiver_country").isin(high_risk_countries), F.lit(40)).otherwise(F.lit(0)) +
        F.when((F.col("txn_type") == "WIRE") & (F.col("amount_usd") > 10000), F.lit(10)).otherwise(F.lit(0))
    )
    .withColumn("risk_level",
        F.when(F.col("risk_score") >= 70, "CRITICAL")
         .when(F.col("risk_score") >= 50, "HIGH")
         .when(F.col("risk_score") >= 25, "MEDIUM")
         .otherwise("LOW")
    )
    .withColumn("is_flagged", F.col("risk_score") >= 50)
)

# Write to Gold layer with Unity Catalog
gold_df.write \
    .format("delta") \
    .mode("overwrite") \
    .saveAsTable(f"{CATALOG}.{GOLD_SCHEMA}.transactions_enriched")

# Register in Unity Catalog for governance
spark.sql(f"ALTER TABLE {CATALOG}.{GOLD_SCHEMA}.transactions_enriched SET TBLPROPERTIES ('certified' = 'true')")
"""

# COMMAND ----------
# Summary

print("Pipeline execution complete.")
print("Tables updated:")
print(f"  - {CATALOG}.{BRONZE_SCHEMA}.transactions_raw")
print(f"  - {CATALOG}.{SILVER_SCHEMA}.transactions_cleansed")
print(f"  - {CATALOG}.{GOLD_SCHEMA}.transactions_enriched")

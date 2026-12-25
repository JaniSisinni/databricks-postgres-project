import os
from pathlib import Path

from delta.tables import DeltaTable
from pyspark.sql import SparkSession
from pyspark.sql.functions import col, max as spark_max, current_timestamp
import yaml

from src.common.logger import get_logger
from src.common.helpers import get_last_ingested_value, update_ingestion_checkpoint

logger = get_logger(__name__)

CONFIG_PATH = os.getenv(
    "BRONZE_CONFIG_PATH",
    "/Workspace/Repos/databricks-postgres-project/config/bronze_config.yml",
)

if not Path(CONFIG_PATH).exists():
    CONFIG_PATH = str(Path(__file__).resolve().parents[2] / "config" / "bronze_config.yml")

with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

BRONZE_BUCKET = config["gcs"]["bronze_bucket"]
TABLES = config["source"]["tables"]
DB_NAME = os.getenv("DB_NAME", config["source"]["db_name"].replace("${DB_NAME}", ""))
JDBC_HOST = os.getenv("JDBC_HOST", config["source"]["jdbc_host"].replace("${JDBC_HOST}", ""))
JDBC_PORT = os.getenv("JDBC_PORT", config["source"]["jdbc_port"].replace("${JDBC_PORT}", ""))
CHECKPOINT_PATH = config["checkpoint_path"]

if not DB_NAME or not JDBC_HOST or not JDBC_PORT:
    raise RuntimeError("DB_NAME, JDBC_HOST, and JDBC_PORT are required")

try:
    DB_USER = dbutils.secrets.get(scope=config["secrets"]["scope"], key="db_username")
    DB_PASS = dbutils.secrets.get(scope=config["secrets"]["scope"], key="db_password")
except NameError as exc:
    raise RuntimeError("dbutils is required for Databricks secret access") from exc

spark = SparkSession.builder.appName("bronze_ingest").getOrCreate()

jdbc_url = f"jdbc:postgresql://{JDBC_HOST}:{JDBC_PORT}/{DB_NAME}"

connection_properties = {
    "user": DB_USER,
    "password": DB_PASS,
    "driver": "org.postgresql.Driver",
    "ssl": "true",
    "sslmode": "require",
}


def ingest_table(table_name: str):
    logger.info(f"Starting ingestion for table: {table_name}")

    if table_name not in TABLES:
        raise ValueError(f"Table is not allowlisted: {table_name}")

    incremental_col = "id"
    checkpoint_file = f"{CHECKPOINT_PATH}/{table_name}.json"

    last_value = get_last_ingested_value(spark, checkpoint_file)
    logger.info(f"Latest ingested value for {table_name}: {last_value}")

    query = f"(SELECT * FROM \"{table_name}\""
    if last_value is not None:
        query += f' WHERE "{incremental_col}" > {int(last_value)}'
    query += ") AS tmp"

    try:
        df = (
            spark.read.format("jdbc")
            .option("url", jdbc_url)
            .option("query", query)
            .options(**connection_properties)
            .load()
        )
    except Exception as e:
        logger.error(f"Error reading from PostgreSQL: {table_name} — {e}")
        raise

    row_count = df.count()
    if row_count == 0:
        logger.info(f"No new rows for {table_name}. Skipping write.")
        return

    ingested_df = (
        df.dropDuplicates([incremental_col])
        .withColumn("ingested_at", current_timestamp())
    )
    new_max = ingested_df.select(spark_max(col(incremental_col))).collect()[0][0]
    logger.info(f"New max ID for table {table_name}: {new_max}")

    target_path = f"{BRONZE_BUCKET}/{table_name}/"
    if DeltaTable.isDeltaTable(spark, target_path):
        target = DeltaTable.forPath(spark, target_path)
        (
            target.alias("target")
            .merge(
                ingested_df.alias("source"),
                f"target.{incremental_col} = source.{incremental_col}",
            )
            .whenMatchedUpdateAll()
            .whenNotMatchedInsertAll()
            .execute()
        )
    else:
        ingested_df.write.format("delta").mode("append").save(target_path)

    update_ingestion_checkpoint(spark, checkpoint_file, new_max)

    logger.info(f"Successfully ingested {table_name}, rows={row_count}")


for table in TABLES:
    ingest_table(table)

logger.info("Bronze ingestion completed successfully.")

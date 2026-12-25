from pyspark.sql import SparkSession
from pyspark.sql.utils import AnalysisException


def get_last_ingested_value(spark: SparkSession, path: str):
    try:
        df = spark.read.json(path)
        return df.collect()[0]["last_value"]
    except AnalysisException:
        return None
    except IndexError:
        return None


def update_ingestion_checkpoint(spark: SparkSession, path: str, value):
    if value is None:
        return
    data = [{"last_value": value}]
    spark.createDataFrame(data).write.mode("overwrite").json(path)

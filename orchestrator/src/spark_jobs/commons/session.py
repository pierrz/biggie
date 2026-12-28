"""
Spark session configuration
"""

import os
from pathlib import Path
from typing import Dict

from config import main_config
from pyspark.sql import SparkSession  # pylint: disable=E0611


def init_spark_session(session: SparkSession, config: Dict):
    """Spark session igniter, will be useful as test fixture"""
    for param, settings in config.items():
        session = session.config(param, settings)
    return session.getOrCreate()


def session_check():
    """Basic operation to check whether the session is active."""

    data = [("Alice", 34), ("Bob", 45), ("Charlie", 29)]
    columns = ["Name", "Age"]
    df = spark_session.createDataFrame(data, columns)
    return df


# the Mongo and Postgres connectors, put into the image by its Dockerfile; Spark hands them to the executors
jars = sorted(Path(os.getenv("SPARK_JARS_DIR", "/opt/spark-jars")).glob("*.jar"))

spark_config = {
    # has to fit, with its overhead, inside the memory of a worker container
    "spark.executor.memory": os.getenv("SPARK_EXECUTOR_MEMORY", "2g"),
    "spark.cores.max": "2",
    "spark.mongodb.connection.uri": main_config.MONGODB_URI,
    "spark.jars": ",".join(str(jar) for jar in jars),
    # on by default since Spark 4.2: it needs pyarrow and stores NaN as null, the job relies on neither
    "spark.sql.execution.arrow.pyspark.enabled": "false",
}

spark_session_base = SparkSession.builder.appName("Biggie/Spark IO").master(
    "spark://spark-master:7077"
)

spark_session = init_spark_session(session=spark_session_base, config=spark_config)

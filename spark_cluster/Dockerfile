# The public Jupyter image with Spark, also the base of the notebook: master, workers and notebook run the
# same Spark 4.3.0, and the same Python 3.14 as the orchestrator, which PySpark requires
FROM quay.io/jupyter/pyspark-notebook:2026-12-14@sha256:1f1f3145ecde07d2a17c90a4a09d4b06fcdbc3a010d36ce023582cb0a07815f3

# The REST submission server, on by default, takes jobs from anyone who reaches its port
ENV SPARK_MASTER_OPTS="-Dspark.master.rest.enabled=false"

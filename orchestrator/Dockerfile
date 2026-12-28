FROM python:3.14.11-trixie

# Java (required for PySpark)
RUN apt-get clean \
    && apt-get update \
    && apt-get install -qy openjdk-21-jdk-headless curl

# Environment
# PYSPARK_PYTHON is the interpreter the Spark workers start: their own python3, of the same minor version
ENV JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64 \
    PYSPARK_HADOOP_VERSION=3 \
    PYSPARK_DRIVER_PYTHON=/usr/local/bin/python3.14 \
    PYSPARK_PYTHON=python3 \
    # python environment
    PYTHONFAULTHANDLER=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=random \
    PIP_NO_CACHE_DIR=off \
    PIP_DISABLE_PIP_VERSION_CHECK=off \
    PIP_DEFAULT_TIMEOUT=100 \
    PATH="/root/.local/bin:$PATH"

# Install UV
RUN curl -LsSf https://astral.sh/uv/install.sh | sh

# Spark looks its user up by number and does not start without an entry for it: this one lets a container run as 1000
RUN useradd --uid 1000 --no-create-home --shell /usr/sbin/nologin biggie

# The Mongo connector with the Java driver it depends on, and the Postgres driver: fetched when the image is
# built and checked, not from Maven at every start of the application
# The folder is made first, so that it does not take the mode of the files and a normal user can enter it
RUN mkdir /opt/spark-jars
ADD --checksum=sha256:4d86033264c4294e4f9a9794389c0126918c1091cefa4932dafd3ee0a4587dbb --chmod=644 \
    https://repo1.maven.org/maven2/org/mongodb/spark/mongo-spark-connector_2.13/11.2.0/mongo-spark-connector_2.13-11.2.0.jar \
    /opt/spark-jars/
ADD --checksum=sha256:341880078296edd762756440e9d6b1d6d2bf4d6b91975c2638e3da611f28b1c2 --chmod=644 \
    https://repo1.maven.org/maven2/org/mongodb/mongodb-driver-sync/5.1.4/mongodb-driver-sync-5.1.4.jar \
    /opt/spark-jars/
ADD --checksum=sha256:ae3dbfd439d5afe9e0d6abbd61ef27d858ca2d38083bb7361f69e243aff31dec --chmod=644 \
    https://repo1.maven.org/maven2/org/mongodb/mongodb-driver-core/5.1.4/mongodb-driver-core-5.1.4.jar \
    /opt/spark-jars/
ADD --checksum=sha256:bba556a8acd4e87545c1b9a1cb25c12ce9587ed5bf01685f236c5d92abf1e676 --chmod=644 \
    https://repo1.maven.org/maven2/org/mongodb/bson/5.1.4/bson-5.1.4.jar \
    /opt/spark-jars/
ADD --checksum=sha256:698b2b9a10fdd49a3ed99ad2b7bcc8e797639c8c4a5c974de7f6fc8654bda655 --chmod=644 \
    https://repo1.maven.org/maven2/org/mongodb/bson-record-codec/5.1.4/bson-record-codec-5.1.4.jar \
    /opt/spark-jars/
ADD --checksum=sha256:9776fca62dfc84f312d5c1aff9791f6f3cf56d518a8eca4a3a8dca7a95ef8881 --chmod=644 \
    https://repo1.maven.org/maven2/org/postgresql/postgresql/42.7.15/postgresql-42.7.15.jar \
    /opt/spark-jars/

# Copy only requirements to cache them in docker layer
WORKDIR /opt/orchestrator
COPY ./orchestrator/pyproject.toml ./orchestrator/uv.lock* ./orchestrator/run.sh ./

# Project initialization (only main and security groups installed here)
RUN uv sync --group security

# Install test dependencies only in TEST_MODE
ARG TEST_MODE="False"
RUN if [ $(echo $TEST_MODE | tr -d '\"') = "True" ]; then \
        echo "Running in TEST mode"; \
        uv sync --only-group test; \
    else \
        echo "Running in normal mode"; \
    fi

# Include project files
COPY ./orchestrator ./
COPY ./db ./src/db
COPY ./commons ./src/commons

RUN if [ $(echo $TEST_MODE | tr -d '\"') != "True" ]; then \
        chmod +x run.sh; \
    fi

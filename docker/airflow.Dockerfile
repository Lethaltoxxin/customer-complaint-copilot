# Airflow plus this project's pipeline. "slim" = only Airflow's core, which is all we need.
FROM apache/airflow:slim-3.4.1-python3.11

# Naming the Airflow version again stops pip from quietly changing it.
COPY requirements-airflow.txt /requirements-airflow.txt
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /requirements-airflow.txt

COPY --chown=airflow:0 . /project

USER root
RUN mkdir -p /project/data/raw /project/data/interim \
 && chown -R airflow:0 /project/data \
 && chmod -R 2775 /project/data
USER airflow

ENV AIRFLOW__CORE__DAGS_FOLDER=/project/dags AIRFLOW__CORE__LOAD_EXAMPLES=false
CMD ["standalone"]

#!/bin/bash
# Instala o Airflow 3.4.0 com as versões testadas pelo próprio projeto (constraints)
PYTHON_VERSION="$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
pip install "apache-airflow==3.4.0" pandas pyarrow \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.0/constraints-${PYTHON_VERSION}.txt"

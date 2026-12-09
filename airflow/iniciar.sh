#!/bin/bash
# Liga o Airflow inteiro (banco, scheduler e interface web) usando esta pasta
export AIRFLOW_HOME="$(pwd)"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
airflow standalone

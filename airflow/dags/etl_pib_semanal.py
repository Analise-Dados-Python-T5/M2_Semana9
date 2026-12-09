from datetime import timedelta
from pathlib import Path

import pandas as pd
import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task

DADOS = Path(__file__).parent.parent / "dados"
UF = "SC"


@dag(
    schedule="0 6 * * 1",            # toda segunda-feira, às 6h
    start_date=pendulum.datetime(2026, 1, 1, tz="America/Sao_Paulo"),
    catchup=False,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=1)},
    tags=["semana9", "pib"],
)
def etl_pib_semanal():

    # 1. Sensor: espera o CSV chegar na pasta
    @task.sensor(poke_interval=30, timeout=600)
    def esperar_arquivo():
        return (DADOS / "pib_municipios.csv").exists()

    # 2. Transformar: filtra a UF e grava em Parquet
    @task
    def transformar():
        df = pd.read_csv(DADOS / "pib_municipios.csv")
        df_uf = df[df["uf"] == UF]
        destino = DADOS / f"pib_{UF}.parquet"
        df_uf.to_parquet(destino, index=False)
        return str(destino)

    # 3. Validar: confere se o arquivo tem linhas
    @task
    def validar(caminho):
        linhas = len(pd.read_parquet(caminho))
        if linhas == 0:
            raise ValueError("O arquivo processado está vazio!")
        return linhas

    # 4. Avisar: mensagem final no log
    avisar = BashOperator(
        task_id="avisar",
        bash_command="echo 'ETL do PIB concluído: "
                     "{{ ti.xcom_pull(task_ids=\"validar\") }} linhas'",
    )

    caminho = transformar()
    esperar_arquivo() >> caminho
    validar(caminho) >> avisar


etl_pib_semanal()

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag


@dag(
    schedule=None,                   # só roda quando você clicar em Trigger
    start_date=pendulum.datetime(2026, 1, 1, tz="America/Sao_Paulo"),
    catchup=False,
    tags=["semana9"],
)
def ola_airflow():
    extrair = BashOperator(task_id="extrair", bash_command="echo 'Extraindo...'")
    transformar = BashOperator(task_id="transformar", bash_command="echo 'Transformando...'")
    carregar = BashOperator(task_id="carregar", bash_command="echo 'Carregando...'")

    extrair >> transformar >> carregar


ola_airflow()

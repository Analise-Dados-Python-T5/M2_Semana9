# Dinâmica da Semana 9, Aula 3: do container ao DAG

Junta a Semana 8 (Docker) com a Semana 9 (Airflow) e com o PostgreSQL, usando uma amostra dos dados do projeto final:
as contratações públicas de SC e PR (Portal Nacional de Contratações Públicas).
Tudo roda no GitHub Codespaces, dentro da cota gratuita. Não precisa de cartão.

## O que vem no repositório

- `dados/raw/`: compras.csv (190), itens.csv (588) e resultados.csv (1.630). Sem CPF nem nome de fornecedor.
- `etl/etl.py`: o ETL pronto, com três etapas (extrair, transformar, carregar). Com a variável DATABASE_URL, o carregar grava no PostgreSQL; sem ela, num SQLite.
- `etl/requirements.txt`: pandas, SQLAlchemy e psycopg2-binary, com versões fixadas.
- `airflow/instalar.sh` e `airflow/iniciar.sh`: os mesmos da Semana 9.
- `airflow/dags/`: vazia. O DAG `pncp_semanal.py` você escreve na dinâmica.

Você também vai criar `etl/Dockerfile` e `etl/.dockerignore`. Siga os slides da dinâmica.

## Comandos principais

```bash
# terminal 2: instalar e ligar o Airflow
cd dinamica-pncp/airflow
bash instalar.sh
bash iniciar.sh

# terminal 1: Docker
cd dinamica-pncp
docker build -t etl-pncp:1.0 etl
docker run --rm -e UF=SC -v "$PWD/dados:/app/dados" etl-pncp:1.0 python etl.py extrair
docker run --rm -e UF=SC -v "$PWD/dados:/app/dados" etl-pncp:1.0 python etl.py transformar
docker run --rm -e UF=SC -v "$PWD/dados:/app/dados" etl-pncp:1.0 python etl.py carregar

# PostgreSQL num container
docker network create rede-pncp
docker run -d --name pg-pncp --network rede-pncp -e POSTGRES_PASSWORD=senha123 -e POSTGRES_DB=pncp postgres:16
URL=postgresql+psycopg2://postgres:senha123@pg-pncp:5432/pncp
docker run --rm --network rede-pncp -e UF=SC -e DATABASE_URL=$URL -v "$PWD/dados:/app/dados" etl-pncp:1.0 python etl.py carregar
docker exec -it pg-pncp psql -U postgres -d pncp -c "SELECT COUNT(*) FROM itens_sc;"
```

A senha `senha123` é só de exemplo, para a dinâmica.

Resultados esperados para SC: 70 compras, 188 itens e 823 resultados na extração; 154 itens tratados (2 ficam de fora); tabela `itens_sc` no SQLite e, depois, no PostgreSQL. Para PR: 335 itens tratados.

## Problemas comuns

- Erro com `\r` num script: fim de linha do Windows. Rode `sed -i 's/\r$//' *.sh` na pasta `airflow`.
- Os arquivos criados pelo container pertencem ao root. Para apagar: `sudo rm -r dados/staging dados/saida`.
- `could not translate host name pg-pncp`: faltou `--network rede-pncp` ou o banco está parado (`docker start pg-pncp`).
- `container name /pg-pncp is already in use`: o banco já existe; use `docker start pg-pncp`.

## No fim

Ctrl + C no terminal do Airflow. Depois, pare o Codespace (menu Codespaces, Stop current codespace).

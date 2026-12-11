"""ETL da dinâmica: contratações públicas (amostra do PNCP, SC e PR).

Uso:  python etl.py extrair | transformar | carregar
A UF vem da variável de ambiente UF (padrão: SC).
Tudo é lido e gravado na pasta /app/dados (montada com -v no docker run).
Se a variável DATABASE_URL existir, o carregar grava no PostgreSQL;
sem ela, grava num banco SQLite em dados/saida/pncp.db.
"""
import os
import sqlite3
import sys
from pathlib import Path

import pandas as pd

DADOS = Path(os.getenv("PASTA_DADOS", "/app/dados"))
UF = os.getenv("UF", "SC").upper()
DATABASE_URL = os.getenv("DATABASE_URL")  # ex.: postgresql+psycopg2://usuario:senha@host:5432/banco

RAW = DADOS / "raw"
STAGING = DADOS / "staging"
SAIDA = DADOS / "saida"


def converter_valor(texto):
    """'R$ 1.234,56' -> 1234.56   '1234.56' -> 1234.56   formato estranho -> None"""
    if pd.isna(texto):
        return None
    t = str(texto).replace("R$", "").strip()
    if t == "":
        return None
    if "," in t:  # formato brasileiro: ponto separa milhar, vírgula separa decimal
        t = t.replace(".", "").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def extrair():
    """Lê os três CSVs como texto e guarda só as compras da UF escolhida."""
    compras = pd.read_csv(RAW / "compras.csv", dtype=str)
    itens = pd.read_csv(RAW / "itens.csv", dtype=str)
    resultados = pd.read_csv(RAW / "resultados.csv", dtype=str)

    compras = compras[compras["uf_sigla"] == UF].copy()
    if compras.empty:
        raise ValueError(f"Nenhuma compra encontrada para a UF '{UF}'.")

    ids = set(compras["numero_controle_pncp"])
    itens = itens[itens["numero_controle_pncp"].isin(ids)]
    resultados = resultados[resultados["numero_controle_pncp"].isin(ids)]

    STAGING.mkdir(parents=True, exist_ok=True)
    compras.to_csv(STAGING / "compras.csv", index=False)
    itens.to_csv(STAGING / "itens.csv", index=False)
    resultados.to_csv(STAGING / "resultados.csv", index=False)
    print(f"[extrair] UF {UF}: {len(compras)} compras, {len(itens)} itens, {len(resultados)} resultados")


def transformar():
    """Converte valores, escolhe um resultado por item e calcula a economia."""
    compras = pd.read_csv(STAGING / "compras.csv", dtype=str)
    itens = pd.read_csv(STAGING / "itens.csv", dtype=str)
    resultados = pd.read_csv(STAGING / "resultados.csv", dtype=str)

    itens["estimado"] = itens["valor_total_estimado"].map(converter_valor)
    resultados["homologado"] = resultados["valor_total_homologado"].map(converter_valor)

    # Resultados cancelados não contam; fica o primeiro resultado válido de cada item
    resultados = resultados[resultados["data_cancelamento"].isna()].copy()
    resultados["seq"] = pd.to_numeric(resultados["sequencial_resultado"], errors="coerce")
    resultados = (resultados.sort_values("seq")
                  .drop_duplicates(["numero_controle_pncp", "numero_item"]))

    tabela = (itens.merge(resultados[["numero_controle_pncp", "numero_item", "homologado"]],
                          on=["numero_controle_pncp", "numero_item"], how="inner")
                   .merge(compras[["numero_controle_pncp", "municipio", "modalidade_nome"]],
                          on="numero_controle_pncp", how="left"))

    invalidos = tabela["estimado"].isna() | tabela["homologado"].isna()
    print(f"[transformar] {int(invalidos.sum())} itens com valor em formato desconhecido ficaram de fora")
    tabela = tabela[~invalidos].copy()
    tabela["economia"] = tabela["estimado"] - tabela["homologado"]

    if tabela.empty:
        raise ValueError("Nenhum item com resultado depois da transformação.")

    colunas = ["numero_controle_pncp", "numero_item", "municipio", "modalidade_nome",
               "descricao", "estimado", "homologado", "economia"]
    STAGING.mkdir(parents=True, exist_ok=True)
    tabela[colunas].to_csv(STAGING / "itens_tratados.csv", index=False)
    print(f"[transformar] {len(tabela)} itens tratados")


def carregar():
    """Grava a tabela no banco (PostgreSQL ou SQLite) e gera o resumo por modalidade."""
    tabela = pd.read_csv(STAGING / "itens_tratados.csv")
    SAIDA.mkdir(parents=True, exist_ok=True)
    nome_tabela = f"itens_{UF.lower()}"

    if DATABASE_URL:
        from sqlalchemy import create_engine
        motor = create_engine(DATABASE_URL)
        tabela.to_sql(nome_tabela, motor, if_exists="replace", index=False)
        destino = "no PostgreSQL"
    else:
        with sqlite3.connect(SAIDA / "pncp.db") as conexao:
            tabela.to_sql(nome_tabela, conexao, if_exists="replace", index=False)
        destino = "no SQLite (saida/pncp.db)"

    resumo = (tabela.groupby("modalidade_nome")
                    .agg(itens=("numero_item", "count"),
                         estimado=("estimado", "sum"),
                         homologado=("homologado", "sum"))
                    .sort_values("homologado", ascending=False))
    # Percentual certo: soma dividida por soma (nunca média de percentuais)
    resumo["economia_pct"] = (1 - resumo["homologado"] / resumo["estimado"]) * 100
    resumo.round(2).to_csv(SAIDA / f"resumo_{UF.lower()}.csv")

    print(f"[carregar] {len(tabela)} itens gravados {destino}, tabela {nome_tabela}")
    tela = resumo.copy()
    tela["estimado"] = (tela["estimado"] / 1e6).round(1)      # em R$ milhões
    tela["homologado"] = (tela["homologado"] / 1e6).round(1)  # em R$ milhões
    tela["economia_pct"] = tela["economia_pct"].round(1)
    print("Valores em R$ milhões:")
    print(tela.to_string())


ETAPAS = {"extrair": extrair, "transformar": transformar, "carregar": carregar}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ETAPAS:
        print("Uso: python etl.py extrair | transformar | carregar")
        sys.exit(1)
    ETAPAS[sys.argv[1]]()

"""Carga: grava o modelo estrela no PostgreSQL."""

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from etl import config


def conectar(url: str) -> Engine:
    # Aceita "postgres://" ou "postgresql://" (formato que o Neon fornece) e usa o driver psycopg 3.
    url = url.replace("postgres://", "postgresql://", 1).replace("postgresql://", "postgresql+psycopg://", 1)
    return create_engine(url, pool_pre_ping=True)


def criar_schema(engine: Engine) -> None:
    """Executa o Schema.sql (CREATE ... IF NOT EXISTS, pode rodar várias vezes)."""
    sql = config.ARQ_SCHEMA.read_text(encoding="utf-8")
    bruta = engine.raw_connection()
    try:
        bruta.driver_connection.autocommit = True  # o script já tem o próprio BEGIN/COMMIT
        with bruta.driver_connection.cursor() as cur:
            cur.execute(sql)
    finally:
        bruta.close()


def gravar(engine: Engine, dim_escola: pd.DataFrame, dim_contexto: pd.DataFrame,
           dim_tempo: pd.DataFrame, fato: pd.DataFrame) -> None:
    """Recarga completa em uma única transação: se algo falhar, o banco fica como estava."""
    with engine.begin() as con:
        con.execute(text("TRUNCATE fato_desempenho_escolar, dim_escola, dim_contexto, dim_tempo "
                         "RESTART IDENTITY CASCADE"))
        for nome, df in [("dim_escola", dim_escola), ("dim_contexto", dim_contexto),
                         ("dim_tempo", dim_tempo), ("fato_desempenho_escolar", fato)]:
            df.to_sql(nome, con, if_exists="append", index=False, method="multi", chunksize=500)
        # As dimensões foram gravadas com id explícito: acerta as sequências do SERIAL.
        for tabela, coluna in [("dim_contexto", "id_contexto"), ("dim_tempo", "id_tempo")]:
            con.execute(text(f"SELECT setval(pg_get_serial_sequence('{tabela}', '{coluna}'), "
                             f"(SELECT COALESCE(MAX({coluna}), 1) FROM {tabela}))"))


def conferir(engine: Engine) -> tuple[dict[str, int], dict[str, float]]:
    """Contagens e médias lidas de volta do banco, para a validação da carga."""
    with engine.connect() as con:
        contagens = {t: con.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one()
                     for t in ["dim_escola", "dim_contexto", "dim_tempo", "fato_desempenho_escolar"]}
        linha = con.execute(text("SELECT AVG(nu_nota_portugues), AVG(nu_nota_matematica), AVG(tx_abandono) "
                                 "FROM fato_desempenho_escolar")).one()
    medias = {"nu_nota_portugues": float(linha[0]), "nu_nota_matematica": float(linha[1]),
              "tx_abandono": float(linha[2])}
    return contagens, medias

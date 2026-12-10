"""Configurações do pipeline: caminhos das bases brutas e conexão com o banco."""

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

DADOS_BRUTOS = RAIZ / "Dados Brutos"
DOWNLOADS = DADOS_BRUTOS / "downloads_inep"

ARQ_IDEB = (DOWNLOADS / "divulgacao_ensino_medio_escolas_2023" / "divulgacao_ensino_medio_escolas_2023"
            / "divulgacao_ensino_medio_escolas_2023.xlsx")
ARQ_INSE = DADOS_BRUTOS / "INSE_2023_escolas.xlsx"
ARQ_TAXAS = DOWNLOADS / "tx_rend_escolas_2023" / "tx_rend_escolas_2023" / "tx_rend_escolas_2023.xlsx"
ARQ_CENSO = (DOWNLOADS / "microdados_censo_escolar_2023" / "microdados_censo_escolar_2023" / "dados"
             / "microdados_ed_basica_2023.csv")
# Opcional: CSV com colunas "municipio;nucleo_regional" (mapeamento SEED-PR).
ARQ_NRE = DADOS_BRUTOS / "municipio_nre.csv"

ARQ_SCHEMA = RAIZ / "Banco de Dados" / "Schema.sql"
PASTA_SAIDA = RAIZ / "saida"

ANO = 2023
UF_SIGLA = "PR"
UF_CODIGO = 41
TAMANHO_BLOCO = 50_000  # linhas por bloco ao ler o Censo (RNF01 - chunking)


def url_banco() -> str | None:
    """String de conexão do PostgreSQL, lida da variável DATABASE_URL (arquivo .env)."""
    return os.environ.get("DATABASE_URL")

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
# Um arquivo por edição do SAEB. O INEP não publicou INSE por escola em 2017.
ARQS_INSE = {
    2019: DOWNLOADS / "INSE_2019_escolas.xlsx",
    2021: DOWNLOADS / "INSE_2021_escolas.xlsx",
    2023: DADOS_BRUTOS / "INSE_2023_escolas.xlsx",
}
ARQS_TAXAS = {
    2017: DOWNLOADS / "TAXA_REND_2017_ESCOLAS" / "TAXA_REND_2017_ESCOLAS" / "TX_REND_ESCOLAS_2017.xlsx",
    2019: DOWNLOADS / "tx_rend_escolas_2019" / "tx_rend_escolas_2019" / "tx_rend_escolas_2019.xlsx",
    2021: DOWNLOADS / "tx_rend_escolas_2021" / "tx_rend_escolas_2021" / "tx_rend_escolas_2021.xlsx",
    2023: DOWNLOADS / "tx_rend_escolas_2023" / "tx_rend_escolas_2023" / "tx_rend_escolas_2023.xlsx",
}
ARQ_CENSO = (DOWNLOADS / "microdados_censo_escolar_2023" / "microdados_censo_escolar_2023" / "dados"
             / "microdados_ed_basica_2023.csv")
# Município -> Núcleo Regional de Educação, transcrito dos sites oficiais dos 32 NREs (veja o README).
ARQ_NRE = RAIZ / "dados_apoio" / "municipio_nre.csv"

ARQ_SCHEMA = RAIZ / "Banco de Dados" / "Schema.sql"
PASTA_SAIDA = RAIZ / "saida"

ANOS = [2017, 2019, 2021, 2023]  # edições do SAEB presentes no arquivo do IDEB 2023
UF_SIGLA = "PR"
UF_CODIGO = 41
TAMANHO_BLOCO = 50_000  # linhas por bloco ao ler o Censo (RNF01 - chunking)


def url_banco() -> str | None:
    """String de conexão do PostgreSQL, lida da variável DATABASE_URL (arquivo .env)."""
    return os.environ.get("DATABASE_URL")


def url_leitura() -> str | None:
    """Conexão do painel: usuário só de leitura, se houver (RNF04); senão, a DATABASE_URL."""
    return os.environ.get("DATABASE_URL_LEITURA") or url_banco()

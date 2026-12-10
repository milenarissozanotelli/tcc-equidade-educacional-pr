"""Extração: leitura das bases brutas do INEP, já recortadas para o Paraná."""

import pandas as pd

from etl import config


def ler_ideb(caminho=config.ARQ_IDEB) -> pd.DataFrame:
    """Resultados do IDEB 2023 por escola (Ensino Médio): notas SAEB de LP e MT."""
    colunas = ["SG_UF", "CO_MUNICIPIO", "NO_MUNICIPIO", "ID_ESCOLA", "NO_ESCOLA", "REDE",
               "VL_NOTA_PORTUGUES_2023", "VL_NOTA_MATEMATICA_2023"]
    df = pd.read_excel(caminho, header=9, usecols=colunas)  # linha 10 da planilha tem os códigos
    return df[df["SG_UF"] == config.UF_SIGLA].copy()


def ler_inse(caminho=config.ARQ_INSE) -> pd.DataFrame:
    """Indicador de Nível Socioeconômico (INSE) 2023 por escola."""
    colunas = ["SG_UF", "ID_ESCOLA", "MEDIA_INSE", "INSE_CLASSIFICACAO"]
    df = pd.read_excel(caminho, usecols=colunas)
    return df[df["SG_UF"] == config.UF_SIGLA].copy()


def ler_taxas(caminho=config.ARQ_TAXAS) -> pd.DataFrame:
    """Taxas de rendimento 2023 por escola. 1/2/3_CAT_MED = aprovação/reprovação/abandono no EM (total)."""
    colunas = ["SG_UF", "CO_ENTIDADE", "1_CAT_MED", "2_CAT_MED", "3_CAT_MED"]
    df = pd.read_excel(caminho, header=8, usecols=colunas)  # linha 9 da planilha tem os códigos
    return df[df["SG_UF"] == config.UF_SIGLA].copy()


def ler_censo(caminho=config.ARQ_CENSO, tamanho_bloco=config.TAMANHO_BLOCO) -> pd.DataFrame:
    """Microdados do Censo Escolar 2023 (~210 MB), lidos em blocos para não estourar a memória (RNF01)."""
    colunas = ["CO_UF", "CO_ENTIDADE", "TP_DEPENDENCIA", "IN_BANDA_LARGA", "IN_LABORATORIO_INFORMATICA"]
    blocos = pd.read_csv(caminho, sep=";", encoding="latin-1", usecols=colunas, chunksize=tamanho_bloco)
    return pd.concat(b[b["CO_UF"] == config.UF_CODIGO] for b in blocos)


def ler_nre(caminho=config.ARQ_NRE) -> pd.DataFrame | None:
    """Mapeamento município -> Núcleo Regional de Educação. Opcional: retorna None se o arquivo não existir."""
    if not caminho.exists():
        return None
    return pd.read_csv(caminho, sep=";", encoding="utf-8")

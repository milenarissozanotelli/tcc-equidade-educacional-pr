"""Extração: leitura das bases brutas do INEP, já recortadas para o Paraná."""

import pandas as pd

from etl import config


def ler_ideb(caminho=config.ARQ_IDEB) -> pd.DataFrame:
    """Resultados do IDEB 2023 por escola (Ensino Médio): notas SAEB de LP e MT de cada edição."""
    colunas = ["SG_UF", "CO_MUNICIPIO", "NO_MUNICIPIO", "ID_ESCOLA", "NO_ESCOLA", "REDE"]
    colunas += [f"VL_NOTA_{disciplina}_{ano}" for ano in config.ANOS for disciplina in ("PORTUGUES", "MATEMATICA")]
    df = pd.read_excel(caminho, header=9, usecols=colunas)  # linha 10 da planilha tem os códigos
    return df[df["SG_UF"] == config.UF_SIGLA].copy()


def ler_inse(ano: int) -> pd.DataFrame:
    """Indicador de Nível Socioeconômico (INSE) por escola, com os nomes de coluna de 2021/2023."""
    if ano == 2019:
        df = pd.read_excel(config.ARQS_INSE[ano],
                           usecols=["CO_UF", "CO_ESCOLA", "INSE_VALOR_ABSOLUTO", "INSE_CLASSIFICACAO"])
        df = df.rename(columns={"CO_ESCOLA": "ID_ESCOLA", "INSE_VALOR_ABSOLUTO": "MEDIA_INSE"})
    else:
        df = pd.read_excel(config.ARQS_INSE[ano], usecols=["CO_UF", "ID_ESCOLA", "MEDIA_INSE", "INSE_CLASSIFICACAO"])
    return df[df["CO_UF"] == config.UF_CODIGO].copy()


def ler_taxas(ano: int) -> pd.DataFrame:
    """Taxas de rendimento por escola. 1/2/3_CAT_MED = aprovação/reprovação/abandono no EM (total)."""
    # Até 2019 o INEP usava outros códigos para as mesmas colunas.
    antigos = {"tap_MED": "1_CAT_MED", "tre_MED": "2_CAT_MED", "tab_MED": "3_CAT_MED"}
    medidas = list(antigos) if ano <= 2019 else list(antigos.values())
    df = pd.read_excel(config.ARQS_TAXAS[ano], header=8, usecols=["SG_UF", "CO_ENTIDADE", *medidas])
    return df[df["SG_UF"] == config.UF_SIGLA].rename(columns=antigos)


def ler_censo(caminho=config.ARQ_CENSO, tamanho_bloco=config.TAMANHO_BLOCO) -> pd.DataFrame:
    """Microdados do Censo Escolar 2023 (~210 MB), lidos em blocos para não estourar a memória (RNF01)."""
    colunas = ["CO_UF", "CO_ENTIDADE", "TP_DEPENDENCIA", "IN_BANDA_LARGA", "IN_LABORATORIO_INFORMATICA"]
    blocos = pd.read_csv(caminho, sep=";", encoding="latin-1", usecols=colunas, chunksize=tamanho_bloco)
    return pd.concat(b[b["CO_UF"] == config.UF_CODIGO] for b in blocos)


def ler_nre(caminho=config.ARQ_NRE) -> pd.DataFrame | None:
    """Mapeamento município -> Núcleo Regional de Educação. Retorna None se o arquivo não existir."""
    if not caminho.exists():
        return None
    return pd.read_csv(caminho, sep=";", encoding="utf-8")

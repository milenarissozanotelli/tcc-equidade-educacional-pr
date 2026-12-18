"""Transformação: limpeza, cruzamento pelo Código INEP e montagem do modelo estrela.

As funções aqui não leem arquivos nem acessam o banco, para poderem ser testadas isoladamente.
"""

import pandas as pd

REDES_PUBLICAS = {"Federal", "Estadual", "Municipal"}
DEPENDENCIA = {1: "Federal", 2: "Estadual", 3: "Municipal", 4: "Privada"}
ORDEM_FAIXAS = ["Nível I", "Nível II", "Nível III", "Nível IV",
                "Nível V", "Nível VI", "Nível VII", "Nível VIII"]


def para_numero(serie: pd.Series) -> pd.Series:
    """Converte para número. Marcadores do INEP como '-', '--' e '***' (sem dado/sigilo) viram nulo."""
    return pd.to_numeric(serie.astype(str).str.strip().str.replace(",", ".", regex=False), errors="coerce")


def para_codigo(serie: pd.Series) -> pd.Series:
    """Código INEP como inteiro (aceita nulos)."""
    return pd.to_numeric(serie, errors="coerce").astype("Int64")


def para_booleano(serie: pd.Series) -> pd.Series:
    """Indicador 0/1 do Censo como booleano (aceita nulos)."""
    return pd.to_numeric(serie, errors="coerce").map({1: True, 0: False}).astype("boolean")


def preparar_ideb(ideb: pd.DataFrame, ano: int) -> pd.DataFrame:
    """Escolas públicas com nota do SAEB no Ensino Médio na edição informada."""
    df = pd.DataFrame({
        "co_entidade": para_codigo(ideb["ID_ESCOLA"]),
        "no_entidade": ideb["NO_ESCOLA"].astype(str).str.strip(),
        "municipio": ideb["NO_MUNICIPIO"].astype(str).str.strip(),
        "rede": ideb["REDE"].astype(str).str.strip(),
        "nu_nota_portugues": para_numero(ideb[f"VL_NOTA_PORTUGUES_{ano}"]),
        "nu_nota_matematica": para_numero(ideb[f"VL_NOTA_MATEMATICA_{ano}"]),
        "nu_ano": ano,
    })
    df = df[df["co_entidade"].notna() & df["rede"].isin(REDES_PUBLICAS)]
    df = df[df["nu_nota_portugues"].notna() | df["nu_nota_matematica"].notna()]
    return df.drop_duplicates("co_entidade").reset_index(drop=True)


def preparar_inse(inse: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame({
        "co_entidade": para_codigo(inse["ID_ESCOLA"]),
        "nu_inse_valor": para_numero(inse["MEDIA_INSE"]).round(2),
        "faixa_inse": inse["INSE_CLASSIFICACAO"].astype("string").str.strip(),
    })
    return df.dropna(subset=["co_entidade", "nu_inse_valor"]).drop_duplicates("co_entidade")


def preparar_taxas(taxas: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame({
        "co_entidade": para_codigo(taxas["CO_ENTIDADE"]),
        "tx_aprovacao": para_numero(taxas["1_CAT_MED"]),
        "tx_reprovacao": para_numero(taxas["2_CAT_MED"]),
        "tx_abandono": para_numero(taxas["3_CAT_MED"]),
    })
    df = df.dropna(subset=["co_entidade"])
    df = df.dropna(subset=["tx_aprovacao", "tx_reprovacao", "tx_abandono"], how="all")
    return df.drop_duplicates("co_entidade")


def preparar_censo(censo: pd.DataFrame) -> pd.DataFrame:
    df = pd.DataFrame({
        "co_entidade": para_codigo(censo["CO_ENTIDADE"]),
        "dependencia_adm": pd.to_numeric(censo["TP_DEPENDENCIA"], errors="coerce").map(DEPENDENCIA),
        "fl_internet": para_booleano(censo["IN_BANDA_LARGA"]),
        "fl_laboratorio": para_booleano(censo["IN_LABORATORIO_INFORMATICA"]),
    })
    return df.dropna(subset=["co_entidade"]).drop_duplicates("co_entidade")


def montar_dim_escola(universo: pd.DataFrame, censo: pd.DataFrame, nre: pd.DataFrame | None) -> pd.DataFrame:
    """Uma linha por escola, mesmo que ela apareça em várias edições. A infraestrutura é a do Censo 2023."""
    escolas = universo.drop_duplicates("co_entidade")
    dim = escolas.merge(censo, on="co_entidade", how="left")
    # Sem registro no Censo, a dependência vem da própria planilha do IDEB.
    dim["dependencia_adm"] = dim["dependencia_adm"].fillna(dim["rede"])
    if nre is not None:
        mapa = dict(zip(nre["municipio"].str.strip().str.upper(), nre["nucleo_regional"].str.strip()))
        dim["nucleo_regional"] = dim["municipio"].str.upper().map(mapa)
    else:
        dim["nucleo_regional"] = None
    return dim[["co_entidade", "no_entidade", "dependencia_adm", "municipio",
                "nucleo_regional", "fl_internet", "fl_laboratorio"]]


def montar_dim_contexto(inse: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por combinação distinta (valor do INSE, faixa)."""
    dim = (inse[["nu_inse_valor", "faixa_inse"]].drop_duplicates()
           .sort_values(["nu_inse_valor", "faixa_inse"]).reset_index(drop=True))
    dim.insert(0, "id_contexto", range(1, len(dim) + 1))
    return dim


def montar_dim_tempo(anos: list[int]) -> pd.DataFrame:
    return pd.DataFrame({"id_tempo": range(1, len(anos) + 1), "nu_ano": anos})


def montar_fato(universo: pd.DataFrame, inse: pd.DataFrame, dim_contexto: pd.DataFrame,
                taxas: pd.DataFrame, dim_tempo: pd.DataFrame) -> pd.DataFrame:
    """Grão escola-ano: uma linha por escola em cada edição do SAEB em que ela tem nota."""
    chave = ["co_entidade", "nu_ano"]
    fato = (universo[[*chave, "nu_nota_portugues", "nu_nota_matematica"]]
            .merge(inse, on=chave, how="left")
            .merge(dim_contexto, on=["nu_inse_valor", "faixa_inse"], how="left")
            .merge(taxas, on=chave, how="left")
            .merge(dim_tempo, on="nu_ano", how="left"))
    fato = fato.rename(columns={"co_entidade": "co_entidade_fk", "id_contexto": "id_contexto_fk",
                                "id_tempo": "id_tempo_fk"})
    fato["id_contexto_fk"] = fato["id_contexto_fk"].astype("Int64")
    return fato[["co_entidade_fk", "id_contexto_fk", "id_tempo_fk", "nu_nota_portugues",
                 "nu_nota_matematica", "tx_aprovacao", "tx_reprovacao", "tx_abandono"]]

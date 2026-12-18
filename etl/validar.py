"""Testes de validação de dados do pipeline (seção 2.5 do TCC 1).

Cada verificação devolve um Resultado. Se alguma verificação crítica falhar, o pipeline para
antes de gravar no banco.
"""

from dataclasses import dataclass

import pandas as pd


@dataclass
class Resultado:
    nome: str
    ok: bool
    detalhe: str
    critica: bool = True

    def __str__(self) -> str:
        status = "OK   " if self.ok else ("FALHA" if self.critica else "AVISO")
        return f"[{status}] {self.nome}: {self.detalhe}"


def validar_modelo(universo: pd.DataFrame, dim_escola: pd.DataFrame, dim_contexto: pd.DataFrame,
                   dim_tempo: pd.DataFrame, fato: pd.DataFrame) -> list[Resultado]:
    r = []
    n, escolas = len(universo), universo["co_entidade"].nunique()

    r.append(Resultado("Nenhuma escola perdida", len(fato) == n and len(dim_escola) == escolas,
                       f"fonte: {escolas} escolas e {n} pares escola-ano; "
                       f"modelo: dim_escola={len(dim_escola)}, fato={len(fato)}"))

    dup_dim = int(dim_escola["co_entidade"].duplicated().sum())
    dup_fato = int(fato.duplicated(["co_entidade_fk", "id_tempo_fk"]).sum())
    r.append(Resultado("Sem duplicidade (Código INEP / grão escola-ano)", dup_dim == 0 and dup_fato == 0,
                       f"duplicadas na dim_escola={dup_dim}, no fato={dup_fato}"))

    orfas_escola = int((~fato["co_entidade_fk"].isin(dim_escola["co_entidade"])).sum())
    ctx = fato["id_contexto_fk"].dropna()
    orfas_ctx = int((~ctx.isin(dim_contexto["id_contexto"])).sum())
    orfas_tempo = int((~fato["id_tempo_fk"].isin(dim_tempo["id_tempo"])).sum())
    r.append(Resultado("Integridade referencial", orfas_escola == orfas_ctx == orfas_tempo == 0,
                       f"fato sem escola={orfas_escola}, com contexto inexistente={orfas_ctx}, "
                       f"sem ano={orfas_tempo}"))

    notas = pd.concat([fato["nu_nota_portugues"], fato["nu_nota_matematica"]]).dropna()
    fora = int(((notas < 0) | (notas > 500)).sum())
    r.append(Resultado("Notas SAEB na escala 0-500", fora == 0,
                       f"{fora} valores fora; min={notas.min():.2f}, max={notas.max():.2f}"))

    taxas = fato[["tx_aprovacao", "tx_reprovacao", "tx_abandono"]]
    fora_taxa = int(((taxas < 0) | (taxas > 100)).sum().sum())
    r.append(Resultado("Taxas de rendimento entre 0 e 100", fora_taxa == 0, f"{fora_taxa} valores fora"))

    completas = taxas.dropna()
    soma = completas.sum(axis=1)
    incoerentes = int(((soma - 100).abs() > 0.5).sum())
    r.append(Resultado("Aprovação + reprovação + abandono = 100%", incoerentes == 0,
                       f"{incoerentes} de {len(completas)} registros com soma fora de 100 ± 0,5"))

    for col_fonte, col_fato in [("nu_nota_portugues", "nu_nota_portugues"),
                                ("nu_nota_matematica", "nu_nota_matematica")]:
        m_fonte, m_fato = universo[col_fonte].mean(), fato[col_fato].mean()
        r.append(Resultado(f"Média de {col_fato} igual à fonte", abs(m_fonte - m_fato) < 1e-9,
                           f"fonte={m_fonte:.4f}, fato={m_fato:.4f}"))

    # Cobertura do cruzamento: informativa (escola sem INSE/Censo/taxa continua no painel, com campo vazio).
    coberturas = []
    for id_tempo, ano in zip(dim_tempo["id_tempo"], dim_tempo["nu_ano"]):
        do_ano = fato[fato["id_tempo_fk"] == id_tempo]
        coberturas += [(f"INSE {ano}", do_ano["id_contexto_fk"]),
                       (f"taxas de rendimento {ano}", do_ano["tx_aprovacao"])]
    for nome, serie in [*coberturas, ("Censo (internet)", dim_escola["fl_internet"]),
                        ("NRE", dim_escola["nucleo_regional"])]:
        pct = 100 * serie.notna().mean()
        r.append(Resultado(f"Cobertura {nome}", pct >= 90, f"{pct:.1f}%", critica=False))
    return r


def validar_carga(contagens_banco: dict[str, int], esperado: dict[str, int],
                  medias_banco: dict[str, float], medias_esperadas: dict[str, float]) -> list[Resultado]:
    """Compara o que está no PostgreSQL com o que o pipeline montou (teste de integração)."""
    r = []
    for tabela, qtd in esperado.items():
        r.append(Resultado(f"Linhas em {tabela} no banco", contagens_banco.get(tabela) == qtd,
                           f"banco={contagens_banco.get(tabela)}, esperado={qtd}"))
    for col, valor in medias_esperadas.items():
        banco = medias_banco.get(col)
        r.append(Resultado(f"Média de {col} no banco", banco is not None and abs(banco - valor) < 0.01,
                           f"banco={banco}, esperado={valor:.4f}"))
    return r

"""Testes unitários da transformação e das validações do ETL, com dados pequenos e controlados."""

import pandas as pd
import pytest

from etl import fontes
from etl import transformar as tf
from etl import validar


def ideb_exemplo():
    return pd.DataFrame({
        "ID_ESCOLA": [41000001, 41000002, 41000003, 41000004, 41000001],
        "NO_ESCOLA": ["A", "B", "C", "D", "A"],
        "NO_MUNICIPIO": ["Dois Vizinhos", "Curitiba", "Curitiba", "Curitiba", "Dois Vizinhos"],
        "REDE": ["Estadual", "Privada", "Federal", "Estadual", "Estadual"],
        "VL_NOTA_PORTUGUES_2023": ["280.5", "300", "290", "-", "280.5"],
        "VL_NOTA_MATEMATICA_2023": ["270", "310", "295", "-", "270"],
        "VL_NOTA_PORTUGUES_2021": ["275", "300", "-", "260", "275"],
        "VL_NOTA_MATEMATICA_2021": ["265", "310", "-", "250", "265"],
    })


def montar_tudo():
    universo = tf.preparar_ideb(ideb_exemplo(), 2023)
    inse = tf.preparar_inse(pd.DataFrame({
        "ID_ESCOLA": [41000001, 41000003], "MEDIA_INSE": [4.81, 5.30],
        "INSE_CLASSIFICACAO": ["Nível IV", "Nível V"]})).assign(nu_ano=2023)
    taxas = tf.preparar_taxas(pd.DataFrame({
        "CO_ENTIDADE": [41000001, 41000003], "1_CAT_MED": ["95", "--"],
        "2_CAT_MED": ["4", "--"], "3_CAT_MED": ["1", "--"]})).assign(nu_ano=2023)
    censo = tf.preparar_censo(pd.DataFrame({
        "CO_ENTIDADE": [41000001, 41000003], "TP_DEPENDENCIA": [2, 1],
        "IN_BANDA_LARGA": [1, 0], "IN_LABORATORIO_INFORMATICA": [0, None]}))
    dim_escola = tf.montar_dim_escola(universo, censo, None)
    dim_contexto = tf.montar_dim_contexto(inse)
    dim_tempo = tf.montar_dim_tempo([2023])
    fato = tf.montar_fato(universo, inse, dim_contexto, taxas, dim_tempo)
    return universo, dim_escola, dim_contexto, dim_tempo, fato


def test_universo_so_publicas_com_nota_e_sem_duplicadas():
    universo = tf.preparar_ideb(ideb_exemplo(), 2023)
    # 41000002 é privada, 41000004 não tem nota, 41000001 aparece duas vezes.
    assert sorted(universo["co_entidade"].tolist()) == [41000001, 41000003]


def test_marcadores_do_inep_viram_nulo():
    serie = tf.para_numero(pd.Series(["10,5", "-", "--", "***", "7"]))
    assert serie.iloc[0] == 10.5 and serie.iloc[4] == 7
    assert serie.iloc[1:4].isna().all()


def test_modelo_estrela_montado_corretamente():
    universo, dim_escola, dim_contexto, dim_tempo, fato = montar_tudo()
    assert len(fato) == len(dim_escola) == 2
    a = fato.set_index("co_entidade_fk").loc[41000001]
    assert a["tx_aprovacao"] == 95 and a["nu_nota_matematica"] == 270
    esc = dim_escola.set_index("co_entidade")
    assert esc.loc[41000001, "fl_internet"] == True  # noqa: E712
    assert esc.loc[41000001, "dependencia_adm"] == "Estadual"
    assert pd.isna(esc.loc[41000003, "fl_laboratorio"])
    assert pd.isna(fato.set_index("co_entidade_fk").loc[41000003, "tx_aprovacao"])
    assert len(dim_contexto) == 2


def test_validacao_passa_com_dados_corretos():
    resultados = validar.validar_modelo(*montar_tudo())
    assert all(r.ok for r in resultados if r.critica), [str(r) for r in resultados if not r.ok]


def nomes_que_falham(*modelo):
    return {r.nome for r in validar.validar_modelo(*modelo)
            if r.critica and not r.ok}


@pytest.mark.parametrize("estrago, verificacao", [
    (lambda u, e, c, t, f: (u, e, c, t, f.iloc[:1]), "Nenhuma escola perdida"),
    (lambda u, e, c, t, f: (u, e, c, t, pd.concat([f, f.iloc[:1]])), "Sem duplicidade (Código INEP / grão escola-ano)"),
    (lambda u, e, c, t, f: (u, e, c, t, f.assign(id_contexto_fk=pd.array([99, None], dtype="Int64"))),
     "Integridade referencial"),
    (lambda u, e, c, t, f: (u, e, c, t, f.assign(nu_nota_portugues=[700.0, 290.0])), "Notas SAEB na escala 0-500"),
    (lambda u, e, c, t, f: (u, e, c, t, f.assign(tx_abandono=[150.0, None])), "Taxas de rendimento entre 0 e 100"),
    (lambda u, e, c, t, f: (u, e, c, t, f.assign(tx_reprovacao=[10.0, None])),
     "Aprovação + reprovação + abandono = 100%"),
])
def test_validacao_detecta_cada_tipo_de_erro(estrago, verificacao):
    # Prova de que os testes de validação pegam falhas de verdade (não são sempre verdes).
    assert verificacao in nomes_que_falham(*estrago(*montar_tudo()))


def test_validar_carga_detecta_diferenca_no_banco():
    r = validar.validar_carga({"fato": 10}, {"fato": 11}, {"nota": 280.0}, {"nota": 280.0})
    assert [x.ok for x in r] == [False, True]


def test_varios_anos_uma_escola_e_uma_linha_de_fato_por_edicao():
    universo = pd.concat([tf.preparar_ideb(ideb_exemplo(), ano) for ano in (2021, 2023)], ignore_index=True)
    inse = tf.preparar_inse(pd.DataFrame({
        "ID_ESCOLA": [41000001], "MEDIA_INSE": [4.5], "INSE_CLASSIFICACAO": ["Nível IV"]})).assign(nu_ano=2021)
    taxas = tf.preparar_taxas(pd.DataFrame({
        "CO_ENTIDADE": [41000001], "1_CAT_MED": ["90"], "2_CAT_MED": ["7"], "3_CAT_MED": ["3"]})).assign(nu_ano=2023)
    censo = tf.preparar_censo(pd.DataFrame({
        "CO_ENTIDADE": [41000001], "TP_DEPENDENCIA": [2], "IN_BANDA_LARGA": [1], "IN_LABORATORIO_INFORMATICA": [1]}))
    dim_escola = tf.montar_dim_escola(universo, censo, None)
    dim_contexto, dim_tempo = tf.montar_dim_contexto(inse), tf.montar_dim_tempo([2021, 2023])
    fato = tf.montar_fato(universo, inse, dim_contexto, taxas, dim_tempo)

    # 2021: escolas 1 e 4; 2023: escolas 1 e 3. A escola 1 aparece uma vez na dimensão e duas no fato.
    assert len(dim_escola) == 3 and len(fato) == 4
    a = fato[fato["co_entidade_fk"] == 41000001].set_index("id_tempo_fk")
    assert a.loc[1, "nu_nota_portugues"] == 275 and a.loc[2, "nu_nota_portugues"] == 280.5
    # INSE e taxas não vazam de um ano para o outro.
    assert pd.notna(a.loc[1, "id_contexto_fk"]) and pd.isna(a.loc[2, "id_contexto_fk"])
    assert pd.isna(a.loc[1, "tx_aprovacao"]) and a.loc[2, "tx_aprovacao"] == 90
    resultados = validar.validar_modelo(universo, dim_escola, dim_contexto, dim_tempo, fato)
    assert all(r.ok for r in resultados if r.critica), [str(r) for r in resultados if not r.ok]


def test_nre_preenchido_pelo_municipio():
    nre = pd.DataFrame({"municipio": ["Dois Vizinhos"], "nucleo_regional": ["Dois Vizinhos"]})
    censo = tf.preparar_censo(pd.DataFrame({
        "CO_ENTIDADE": [41000001], "TP_DEPENDENCIA": [2], "IN_BANDA_LARGA": [1], "IN_LABORATORIO_INFORMATICA": [1]}))
    dim = tf.montar_dim_escola(tf.preparar_ideb(ideb_exemplo(), 2023), censo, nre).set_index("co_entidade")
    assert dim.loc[41000001, "nucleo_regional"] == "Dois Vizinhos"
    assert pd.isna(dim.loc[41000003, "nucleo_regional"])


def test_tabela_nre_tem_os_399_municipios_e_os_32_nucleos():
    nre = fontes.ler_nre()
    assert len(nre) == nre["municipio"].nunique() == 399
    assert nre["nucleo_regional"].nunique() == 32

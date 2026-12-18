"""F1 - Pipeline de ETL educacional.

Uso:
    python -m etl.pipeline              # extrai, transforma, valida e carrega no PostgreSQL
    python -m etl.pipeline --sem-banco  # só extrai, transforma e valida (gera os CSVs em saida/)
"""

import argparse
import sys
import time

import pandas as pd

from etl import config, fontes, transformar as tf, validar


def log(msg: str) -> None:
    print(f"{time.strftime('%H:%M:%S')}  {msg}", flush=True)


def executar(sem_banco: bool = False) -> int:
    inicio = time.time()

    log("Extraindo bases do INEP (recorte Paraná)...")
    ideb = fontes.ler_ideb()
    inse = {ano: fontes.ler_inse(ano) for ano in config.ARQS_INSE}
    taxas = {ano: fontes.ler_taxas(ano) for ano in config.ARQS_TAXAS}
    censo = fontes.ler_censo()
    nre = fontes.ler_nre()
    log(f"  IDEB/SAEB EM: {len(ideb)} | INSE: {sum(map(len, inse.values()))} | Taxas: {sum(map(len, taxas.values()))} | Censo: {len(censo)} | "
        f"NRE: {'não informado' if nre is None else len(nre)}")

    log("Transformando...")
    universo = pd.concat([tf.preparar_ideb(ideb, ano) for ano in config.ANOS], ignore_index=True)
    inse_ok = pd.concat([tf.preparar_inse(df).assign(nu_ano=ano) for ano, df in inse.items()])
    # Só os contextos usados por alguma escola-ano do universo entram na dimensão.
    inse_ok = inse_ok.merge(universo[["co_entidade", "nu_ano"]], on=["co_entidade", "nu_ano"])
    taxas_ok = pd.concat([tf.preparar_taxas(df).assign(nu_ano=ano) for ano, df in taxas.items()])
    censo_ok = tf.preparar_censo(censo)

    dim_escola = tf.montar_dim_escola(universo, censo_ok, nre)
    dim_contexto = tf.montar_dim_contexto(inse_ok)
    dim_tempo = tf.montar_dim_tempo(config.ANOS)
    fato = tf.montar_fato(universo, inse_ok, dim_contexto, taxas_ok, dim_tempo)
    por_ano = ", ".join(f"{ano}: {n}" for ano, n in universo["nu_ano"].value_counts().sort_index().items())
    log(f"  Escolas públicas de EM no PR com nota no SAEB, por edição: {por_ano}")

    config.PASTA_SAIDA.mkdir(exist_ok=True)
    for nome, df in [("dim_escola", dim_escola), ("dim_contexto", dim_contexto),
                     ("dim_tempo", dim_tempo), ("fato_desempenho_escolar", fato)]:
        df.to_csv(config.PASTA_SAIDA / f"{nome}.csv", sep=";", index=False, encoding="utf-8-sig")

    log("Validando o modelo...")
    resultados = validar.validar_modelo(universo, dim_escola, dim_contexto, dim_tempo, fato)

    if not any(r.critica and not r.ok for r in resultados) and not sem_banco:
        url = config.url_banco()
        if not url:
            log("ERRO: defina DATABASE_URL no arquivo .env (veja .env.example) ou use --sem-banco.")
            return 2
        from etl import carregar  # só importa o driver do banco quando for usar
        log("Carregando no PostgreSQL...")
        engine = carregar.conectar(url)
        carregar.criar_schema(engine)
        carregar.gravar(engine, dim_escola, dim_contexto, dim_tempo, fato)
        contagens, medias = carregar.conferir(engine)
        esperado = {"dim_escola": len(dim_escola), "dim_contexto": len(dim_contexto),
                    "dim_tempo": len(dim_tempo), "fato_desempenho_escolar": len(fato)}
        medias_esperadas = {c: float(fato[c].mean()) for c in medias}
        resultados += validar.validar_carga(contagens, esperado, medias, medias_esperadas)

    duracao = time.time() - inicio
    relatorio = [str(r) for r in resultados] + [f"Tempo total: {duracao:.1f} s"]
    (config.PASTA_SAIDA / "relatorio_validacao.txt").write_text("\n".join(relatorio) + "\n", encoding="utf-8")
    print("\n".join(relatorio))

    falhas = [r for r in resultados if r.critica and not r.ok]
    if falhas:
        log(f"{len(falhas)} verificação(ões) crítica(s) falharam. Veja saida/relatorio_validacao.txt.")
        return 1
    log("Pipeline concluído." + (" (sem banco)" if sem_banco else " Dados carregados no PostgreSQL."))
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipeline de ETL educacional (TCC 2)")
    parser.add_argument("--sem-banco", action="store_true", help="não grava no PostgreSQL")
    sys.exit(executar(parser.parse_args().sem_banco))

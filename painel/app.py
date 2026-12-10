"""F2 - Painel Gerencial Interativo de Equidade (Streamlit).

Rodar localmente:  streamlit run painel/app.py
"""

import os
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from dotenv import load_dotenv  # noqa: E402

from etl.transformar import ORDEM_FAIXAS  # noqa: E402

load_dotenv(RAIZ / ".env")

CONSULTA = """
SELECT e.co_entidade, e.no_entidade, e.dependencia_adm, e.municipio, e.nucleo_regional,
       e.fl_internet, e.fl_laboratorio, c.nu_inse_valor, c.faixa_inse, t.nu_ano,
       f.nu_nota_portugues, f.nu_nota_matematica, f.tx_aprovacao, f.tx_reprovacao, f.tx_abandono
FROM fato_desempenho_escolar f
JOIN dim_escola e        ON e.co_entidade = f.co_entidade_fk
JOIN dim_tempo t         ON t.id_tempo = f.id_tempo_fk
LEFT JOIN dim_contexto c ON c.id_contexto = f.id_contexto_fk
"""


@st.cache_data(ttl=3600)
def carregar_dados() -> tuple[pd.DataFrame, str]:
    url = os.environ.get("DATABASE_URL")
    if url:
        from etl.carregar import conectar
        return pd.read_sql(CONSULTA, conectar(url)), "PostgreSQL"
    # Sem banco configurado: usa os CSVs gerados pelo ETL (modo de desenvolvimento).
    s = RAIZ / "saida"
    ler = lambda n: pd.read_csv(s / f"{n}.csv", sep=";", encoding="utf-8-sig")  # noqa: E731
    df = (ler("fato_desempenho_escolar")
          .merge(ler("dim_escola"), left_on="co_entidade_fk", right_on="co_entidade")
          .merge(ler("dim_tempo"), left_on="id_tempo_fk", right_on="id_tempo")
          .merge(ler("dim_contexto"), left_on="id_contexto_fk", right_on="id_contexto", how="left"))
    return df, "arquivos CSV locais (DATABASE_URL não configurada)"


def sim_nao(valor) -> str:
    if pd.isna(valor):
        return "Sem informação"
    return "Sim" if bool(valor) else "Não"


st.set_page_config(page_title="Equidade Educacional - Ensino Médio PR", layout="wide")
dados, origem = carregar_dados()
dados["nota_media"] = dados[["nu_nota_portugues", "nu_nota_matematica"]].mean(axis=1)
dados["internet"] = dados["fl_internet"].map(sim_nao)
dados["laboratorio"] = dados["fl_laboratorio"].map(sim_nao)
faixas_presentes = [f for f in ORDEM_FAIXAS if f in set(dados["faixa_inse"].dropna())]

# ---------------------------------------------------------------- filtros
st.sidebar.header("Filtros")
municipios = st.sidebar.multiselect("Município", sorted(dados["municipio"].unique()),
                                    placeholder="Todos")
if dados["nucleo_regional"].notna().any():
    nres = st.sidebar.multiselect("Núcleo Regional (NRE)", sorted(dados["nucleo_regional"].dropna().unique()),
                                  placeholder="Todos")
else:
    nres = []
faixas = st.sidebar.multiselect("Faixa do INSE", faixas_presentes, placeholder="Todas")
redes = st.sidebar.multiselect("Dependência administrativa", sorted(dados["dependencia_adm"].unique()),
                               placeholder="Todas")
lab = st.sidebar.radio("Laboratório de informática", ["Todos", "Sim", "Não"], horizontal=True)
net = st.sidebar.radio("Internet banda larga", ["Todos", "Sim", "Não"], horizontal=True)
st.sidebar.caption(f"Fonte dos dados: {origem}")

df = dados
if municipios:
    df = df[df["municipio"].isin(municipios)]
if nres:
    df = df[df["nucleo_regional"].isin(nres)]
if faixas:
    df = df[df["faixa_inse"].isin(faixas)]
if redes:
    df = df[df["dependencia_adm"].isin(redes)]
if lab != "Todos":
    df = df[df["laboratorio"] == lab]
if net != "Todos":
    df = df[df["internet"] == net]

# ---------------------------------------------------------------- cabeçalho e indicadores
st.title("Equidade Educacional no Ensino Médio do Paraná")
st.caption("Escolas públicas com resultado no SAEB 2023. Fontes: INEP (IDEB/SAEB, INSE, Censo Escolar e "
           "Taxas de Rendimento 2023).")

if df.empty:
    st.warning("Nenhuma escola atende aos filtros selecionados.")
    st.stop()

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Escolas", f"{len(df):,}".replace(",", "."))
c2.metric("Nota média LP", f"{df['nu_nota_portugues'].mean():.1f}")
c3.metric("Nota média MT", f"{df['nu_nota_matematica'].mean():.1f}")
c4.metric("Aprovação média", f"{df['tx_aprovacao'].mean():.1f}%")
c5.metric("Abandono médio", f"{df['tx_abandono'].mean():.1f}%")

# ---------------------------------------------------------------- gráficos
esq, dir_ = st.columns(2)
with esq:
    st.subheader("Nível socioeconômico × desempenho")
    fig = px.scatter(df, x="nu_inse_valor", y="nota_media", color="laboratorio",
                     hover_name="no_entidade", hover_data={"municipio": True, "nu_inse_valor": ":.2f",
                                                           "nota_media": ":.1f", "laboratorio": False},
                     labels={"nu_inse_valor": "INSE da escola", "nota_media": "Nota média SAEB (LP+MT)/2",
                             "laboratorio": "Laboratório"},
                     color_discrete_map={"Sim": "#1f77b4", "Não": "#ff7f0e", "Sem informação": "#9e9e9e"})
    st.plotly_chart(fig)
    r = df["nu_inse_valor"].corr(df["nota_media"])
    if pd.notna(r):
        st.caption(f"Correlação de Pearson entre INSE e nota média nas escolas filtradas: r = {r:.2f}")

with dir_:
    st.subheader("Nota média por faixa do INSE e laboratório")
    tabela = (df.dropna(subset=["faixa_inse"])
              .pivot_table(index="faixa_inse", columns="laboratorio", values="nota_media", aggfunc="mean")
              .reindex([f for f in faixas_presentes if f in set(df["faixa_inse"])]))
    fig = px.imshow(tabela, text_auto=".1f", aspect="auto", color_continuous_scale="Blues",
                    labels={"x": "Laboratório de informática", "y": "Faixa do INSE", "color": "Nota média"})
    st.plotly_chart(fig)

st.subheader("Taxas de rendimento por faixa do INSE")
fluxo = (df.dropna(subset=["faixa_inse"]).groupby("faixa_inse")[["tx_aprovacao", "tx_reprovacao", "tx_abandono"]]
         .mean().reindex([f for f in faixas_presentes if f in set(df["faixa_inse"])]).reset_index()
         .melt(id_vars="faixa_inse", var_name="taxa", value_name="percentual"))
fluxo["taxa"] = fluxo["taxa"].map({"tx_aprovacao": "Aprovação", "tx_reprovacao": "Reprovação",
                                   "tx_abandono": "Abandono"})
fig = px.bar(fluxo, x="faixa_inse", y="percentual", color="taxa", barmode="group", text_auto=".1f",
             labels={"faixa_inse": "Faixa do INSE", "percentual": "% (média das escolas)", "taxa": ""})
st.plotly_chart(fig)

# ---------------------------------------------------------------- destaques (outliers positivos)
st.subheader("Escolas que superam o esperado para o seu contexto")
st.caption("Escolas com INSE abaixo da mediana do Paraná e nota média acima da mediana do Paraná.")
med_inse, med_nota = dados["nu_inse_valor"].median(), dados["nota_media"].median()
destaque = df[(df["nu_inse_valor"] < med_inse) & (df["nota_media"] > med_nota)]

colunas = {"no_entidade": "Escola", "municipio": "Município", "dependencia_adm": "Rede",
           "faixa_inse": "Faixa INSE", "nu_inse_valor": "INSE", "nu_nota_portugues": "Nota LP",
           "nu_nota_matematica": "Nota MT", "tx_aprovacao": "Aprovação %", "tx_abandono": "Abandono %",
           "laboratorio": "Laboratório", "internet": "Internet"}
if destaque.empty:
    st.info("Nenhuma escola nesse perfil com os filtros atuais.")
else:
    st.dataframe(destaque.sort_values("nota_media", ascending=False)[list(colunas)].rename(columns=colunas),
                 hide_index=True)

st.subheader("Todas as escolas filtradas")
st.dataframe(df.sort_values("no_entidade")[list(colunas)].rename(columns=colunas), hide_index=True)

"""F2 - Painel Gerencial Interativo de Equidade (Streamlit).

Rodar localmente:  streamlit run painel/app.py
"""

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from etl import config  # noqa: E402
from etl.transformar import ORDEM_FAIXAS  # noqa: E402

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
    url = config.url_leitura()  # lê o .env ou os segredos do Streamlit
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
todos, origem = carregar_dados()
todos["nota_media"] = todos[["nu_nota_portugues", "nu_nota_matematica"]].mean(axis=1)
todos["internet"] = todos["fl_internet"].map(sim_nao)
todos["laboratorio"] = todos["fl_laboratorio"].map(sim_nao)

# ---------------------------------------------------------------- filtros
st.sidebar.header("Filtros")
ano = st.sidebar.selectbox("Ano do SAEB", sorted(todos["nu_ano"].unique(), reverse=True))
dados = todos[todos["nu_ano"] == ano]
tem_inse = dados["nu_inse_valor"].notna().any()
faixas_presentes = [f for f in ORDEM_FAIXAS if f in set(dados["faixa_inse"].dropna())]

municipios = st.sidebar.multiselect("Município", sorted(todos["municipio"].unique()),
                                    placeholder="Todos")
if todos["nucleo_regional"].notna().any():
    nres = st.sidebar.multiselect("Núcleo Regional (NRE)", sorted(todos["nucleo_regional"].dropna().unique()),
                                  placeholder="Todos")
else:
    nres = []
faixas = st.sidebar.multiselect("Faixa do INSE", faixas_presentes, placeholder="Todas")
redes = st.sidebar.multiselect("Dependência administrativa", sorted(dados["dependencia_adm"].unique()),
                               placeholder="Todas")
lab = st.sidebar.radio("Laboratório de informática", ["Todos", "Sim", "Não"], horizontal=True)
net = st.sidebar.radio("Internet banda larga", ["Todos", "Sim", "Não"], horizontal=True)
st.sidebar.caption(f"Fonte dos dados: {origem}")


def filtrar_escolas(df: pd.DataFrame) -> pd.DataFrame:
    """Filtros que descrevem a escola e valem para todos os anos."""
    for coluna, valores in [("municipio", municipios), ("nucleo_regional", nres), ("dependencia_adm", redes)]:
        if valores:
            df = df[df[coluna].isin(valores)]
    for coluna, valor in [("laboratorio", lab), ("internet", net)]:
        if valor != "Todos":
            df = df[df[coluna] == valor]
    return df


df = filtrar_escolas(dados)
if faixas:
    df = df[df["faixa_inse"].isin(faixas)]

# ---------------------------------------------------------------- cabeçalho e indicadores
st.title("Equidade Educacional no Ensino Médio do Paraná")
st.caption(f"Escolas públicas com resultado no SAEB {ano}. Fontes: INEP (IDEB/SAEB, INSE, Taxas de Rendimento e "
           "Censo Escolar) e Secretaria da Educação do Paraná (NRE). Laboratório e internet: Censo Escolar 2023.")
if not tem_inse:
    st.info(f"O INEP não publicou o INSE por escola em {ano}: as análises por nível socioeconômico ficam vazias.")

if df.empty:
    st.warning("Nenhuma escola atende aos filtros selecionados.")
    st.stop()

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Escolas", f"{len(df):,}".replace(",", "."))
c2.metric("Nota média LP", f"{df['nu_nota_portugues'].mean():.1f}")
c3.metric("Nota média MT", f"{df['nu_nota_matematica'].mean():.1f}")
c4.metric("Aprovação média", f"{df['tx_aprovacao'].mean():.1f}%")
c5.metric("Abandono médio", f"{df['tx_abandono'].mean():.1f}%")

colunas = {"no_entidade": "Escola", "municipio": "Município", "nucleo_regional": "NRE",
           "dependencia_adm": "Rede",
           "faixa_inse": "Faixa INSE", "nu_inse_valor": "INSE", "nu_nota_portugues": "Nota LP",
           "nu_nota_matematica": "Nota MT", "tx_aprovacao": "Aprovação %", "tx_abandono": "Abandono %",
           "laboratorio": "Laboratório", "internet": "Internet"}

# ---------------------------------------------------------------- gráficos
if tem_inse:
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

    if destaque.empty:
        st.info("Nenhuma escola nesse perfil com os filtros atuais.")
    else:
        st.dataframe(destaque.sort_values("nota_media", ascending=False)[list(colunas)].rename(columns=colunas),
                     hide_index=True)

# ---------------------------------------------------------------- evolução
st.subheader("Evolução da nota nas mesmas escolas")
ANOS_EVOLUCAO = [2019, 2021, 2023]
historico = filtrar_escolas(todos[todos["nu_ano"].isin(ANOS_EVOLUCAO)]).dropna(subset=["nota_media"])
# Só entram escolas com nota nas três edições; senão, a média mudaria só por mudar o conjunto de escolas.
historico = historico[historico.groupby("co_entidade")["nu_ano"].transform("nunique") == len(ANOS_EVOLUCAO)]
if historico.empty:
    st.info("Nenhuma escola com nota em 2019, 2021 e 2023 nos filtros atuais.")
else:
    evolucao = (historico.groupby("nu_ano")[["nu_nota_portugues", "nu_nota_matematica"]].mean().reset_index()
                .melt(id_vars="nu_ano", var_name="disciplina", value_name="nota"))
    evolucao["disciplina"] = evolucao["disciplina"].map({"nu_nota_portugues": "Língua Portuguesa",
                                                         "nu_nota_matematica": "Matemática"})
    fig = px.line(evolucao, x="nu_ano", y="nota", color="disciplina", markers=True,
                  labels={"nu_ano": "Ano", "nota": "Nota média SAEB", "disciplina": ""})
    fig.update_xaxes(tickvals=ANOS_EVOLUCAO)
    st.plotly_chart(fig)
    st.caption(f"{historico['co_entidade'].nunique()} escolas com nota em 2019, 2021 e 2023. O filtro de faixa do "
               "INSE não se aplica aqui, porque a faixa da escola pode mudar. Em 2021, a participação no SAEB caiu "
               "com a pandemia.")

st.subheader("Todas as escolas filtradas")
st.dataframe(df.sort_values("no_entidade")[list(colunas)].rename(columns=colunas), hide_index=True)

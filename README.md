# Dashboard de Equidade Educacional – Ensino Médio do Paraná (TCC 2)

Produto de software do TCC: um pipeline de ETL em Python (F1) carrega dados públicos do INEP em um
modelo estrela no PostgreSQL, e um painel web em Streamlit (F2) cruza desempenho no SAEB, nível
socioeconômico (INSE) e infraestrutura das escolas públicas de Ensino Médio do Paraná.

**Painel publicado:** https://equidade-educacional-pr.streamlit.app

## Estrutura

```
Desenvolvimento/
├── Banco de Dados/Schema.sql   modelo estrela (Quadros 3 a 6 do TCC 1)
├── etl/                        F1 – pipeline de ETL
│   ├── config.py               caminhos das bases e conexão (DATABASE_URL)
│   ├── fontes.py               extração (Censo lido em blocos – RNF01)
│   ├── transformar.py          limpeza, cruzamento pelo Código INEP, montagem do modelo
│   ├── validar.py              testes de validação de dados e de carga
│   ├── carregar.py             carga no PostgreSQL (transação única)
│   └── pipeline.py             ponto de entrada
├── painel/app.py               F2 – painel Streamlit
├── tests/                      testes automatizados (pytest)
├── saida/                      CSVs do modelo e relatorio_validacao.txt (gerados pelo ETL)
└── Dados Brutos/               bases do INEP (não vão para o Git)
```

## Bases utilizadas (todas do INEP, ano 2023)

| Base | Arquivo | Uso |
|---|---|---|
| Resultados do IDEB por escola – Ensino Médio | `divulgacao_ensino_medio_escolas_2023.zip` | notas SAEB de LP e MT, nome, município |
| INSE por escola | `INSE_2023_escolas.xlsx` | valor e faixa do INSE |
| Censo Escolar (microdados) | `microdados_censo_escolar_2023.zip` | internet banda larga, laboratório, dependência |
| Taxas de Rendimento por escola | `tx_rend_escolas_2023.zip` | aprovação, reprovação e abandono |

Os três `.zip` ficam em `Dados Brutos/downloads_inep/`, extraídos cada um na pasta de mesmo nome.
Opcional: `Dados Brutos/municipio_nre.csv` (colunas `municipio;nucleo_regional`) ativa o filtro por NRE.

## Como rodar (PowerShell, dentro de `Desenvolvimento`)

Instalar as dependências (uma vez):

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

Configurar o banco: crie um projeto gratuito em https://neon.tech, copie a string de conexão
(botão **Connect**), copie `.env.example` para `.env` e cole a string em `DATABASE_URL`.

Rodar o ETL (cria as tabelas pelo `Schema.sql`, carrega e valida):

```powershell
.venv\Scripts\python -m etl.pipeline
```

Sem banco (só gera e valida os CSVs em `saida/`):

```powershell
.venv\Scripts\python -m etl.pipeline --sem-banco
```

Abrir o painel no navegador (lê do PostgreSQL; sem `DATABASE_URL`, lê os CSVs de `saida/`):

```powershell
.venv\Scripts\python -m streamlit run painel/app.py
```

Rodar os testes automatizados:

```powershell
.venv\Scripts\python -m pytest -v
```

## Publicar o painel na web (RNF03)

1. Suba a pasta `Desenvolvimento` para um repositório no GitHub (o `.gitignore` já exclui `.env` e as bases brutas).
2. Em https://share.streamlit.io, crie um app apontando para `painel/app.py`.
3. Em **Advanced settings > Secrets**, cole: `DATABASE_URL = "postgresql://...neon.tech/...?sslmode=require"`.

## Resultado da última execução (10/12/2026, carga no PostgreSQL do Neon, região São Paulo)

Carga concluída em cerca de 38 s, e duas execuções seguidas não duplicam dados. Contagens lidas de volta do
banco: dim_escola 1.369, dim_contexto 162, dim_tempo 1, fato 1.369, com médias iguais às do pipeline.
1.369 escolas públicas de Ensino Médio do PR com nota no SAEB 2023; todas as verificações críticas
passaram (nenhuma escola perdida ou duplicada, integridade referencial, notas e taxas em faixa válida,
aprovação + reprovação + abandono = 100%). Cobertura: INSE 100%, taxas 100%, Censo 99,9%, NRE 0%
(mapeamento não fornecido). Detalhes em `saida/relatorio_validacao.txt`.

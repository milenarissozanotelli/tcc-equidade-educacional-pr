# Mudanças em relação ao TCC 1 e justificativas

Texto-base para o relatório do TCC 2 (seções "Tecnologias Utilizadas" e "Avaliação/Testes").
Mudanças combinadas com o orientador em 30/11/2026.

## 1. Painel em Streamlit no lugar do Power BI

- **RNF03 (portabilidade):** o painel roda no navegador, sem instalar nada, e pode ser publicado de graça
  no Streamlit Community Cloud. No Power BI, publicar na web exige licença Pro ou o recurso "Publicar na
  Web", que expõe o relatório sem controle.
- **Engenharia de Software:** o painel vira código-fonte versionável e testável (Git, pytest), no mesmo
  ecossistema Python do ETL. Isso permite reproduzir o produto e revisar mudanças, o que um arquivo
  `.pbix` binário não permite.
- **Custo zero:** Python, Streamlit, Plotly e PostgreSQL são todos de código aberto, o que segue o
  argumento de economia para a gestão pública que o TCC 1 já usa para o PostgreSQL.
- **F2 continua igual:** filtros por município, NRE (quando houver mapeamento), faixa do INSE, dependência
  administrativa e infraestrutura. Também há indicadores consolidados, gráfico de dispersão INSE × nota,
  mapa de calor faixa do INSE × laboratório e a identificação de escolas que superam o esperado para o
  seu contexto (outliers).

## 2. Notas vindas dos resultados do IDEB por escola, e não dos microdados do SAEB

- Nos microdados do SAEB 2023, o INEP **mascarou os códigos de escola e de município** (adequação à
  LGPD). No teste, nenhuma das 1.368 escolas de Ensino Médio do PR dos microdados casou com o INSE pelo
  código.
- A planilha oficial "Resultados do IDEB por escola – Ensino Médio 2023" traz a **mesma proficiência
  média do SAEB** (Língua Portuguesa e Matemática, mesma escala), com o Código INEP real. Isso viabiliza
  o cruzamento com o INSE, o Censo Escolar e as Taxas de Rendimento previsto no TCC 1.
- Evidência de equivalência: os microdados têm 1.368 escolas públicas do PR com nota no EM e média de LP
  de 284,13; a planilha do IDEB tem 1.369 escolas e média de 284,15.
- O modelo estrela do TCC 1 (Quadros 3 a 6) foi mantido sem alteração.

## 3. Recorte temporal: somente 2023

- O INSE e as bases de infraestrutura usadas são de 2023. A DIM_TEMPO continua existindo, e o pipeline
  aceita novos anos como trabalho futuro (a planilha do IDEB já traz notas de 2017, 2019 e 2021).

## 4. Núcleo Regional de Educação (NRE)

- Não foi encontrada base oficial de dados abertos que ligue município a NRE. O pipeline aceita um
  arquivo opcional `municipio_nre.csv`, e o filtro de NRE aparece no painel quando esse arquivo existe.
  Sem ele, a análise geográfica é feita por município. Isso deve ser registrado como limitação.

## 5. Banco de dados

- Mantido o PostgreSQL (TCC 1), hospedado no Neon (serviço gerenciado gratuito). Com isso, o painel
  publicado na web consegue acessar o banco, e backup e disponibilidade ficam a cargo do provedor.

## Evidências para "Avaliação/Testes"

- **Validação de dados do pipeline** (`etl/validar.py`, resultado em `saida/relatorio_validacao.txt`):
  nenhuma escola perdida (1.369 → 1.369), sem duplicidade de Código INEP, integridade referencial, notas
  entre 0 e 500, taxas entre 0 e 100, e aprovação + reprovação + abandono = 100% nas 1.369 escolas.
- **Integração com o banco:** depois da carga, contagens e médias são lidas de volta do PostgreSQL e
  comparadas com o que o pipeline montou. Na execução de 10/12/2026 no Neon, o banco tinha 1.369 escolas,
  162 contextos, 1 ano e 1.369 fatos, com médias de LP (284,15), MT (278,47) e abandono (0,64%) iguais às
  do pipeline. Rodar a carga duas vezes não duplica dados, e os índices do Schema.sql foram criados.
- **Testes automatizados** (`tests/test_pipeline.py`, 11 testes): incluem testes que corrompem os dados de
  propósito para provar que cada validação detecta o erro.
- **Aceitação (cenário do TCC 1):** o filtro "Dois Vizinhos" mostrou 7 escolas públicas com média de LP de
  279,4, o mesmo valor calculado manualmente a partir da planilha do INEP.
- **RNF01:** o Censo (210 MB) é lido em blocos de 50 mil linhas. O pipeline completo levou cerca de 39 s.
- **RNF02:** os dados (cerca de 1.400 linhas) são carregados uma vez e ficam em cache. Os filtros respondem
  sem consultar o banco de novo.

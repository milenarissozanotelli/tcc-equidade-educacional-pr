-- ============================================================================
-- schema.sql
-- Modelo dimensional (Star Schema) do dashboard de equidade educacional
-- TCC 2 - Milena Risso Zanotelli
--
-- Implementa exatamente os Quadros 3, 4, 5 e 6 do TCC 1:
--   - FATO_DESEMPENHO_ESCOLAR (Quadro 3)
--   - DIM_ESCOLA               (Quadro 4)
--   - DIM_CONTEXTO             (Quadro 5)
--   - DIM_TEMPO                (Quadro 6)
--
-- Execute este script uma única vez, no seu banco PostgreSQL
-- (local, ou em um serviço gratuito como Neon / Supabase).
-- ============================================================================

BEGIN;

-- ----------------------------------------------------------------------------
-- DIM_ESCOLA
-- Grão: uma linha por escola (Código INEP único)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_escola (
    co_entidade      INTEGER PRIMARY KEY,        -- Código INEP (chave natural)
    no_entidade      VARCHAR(150) NOT NULL,
    dependencia_adm  VARCHAR(30),
    municipio        VARCHAR(100),
    nucleo_regional  VARCHAR(100),                -- NRE (mapeamento complementar SEED-PR)
    fl_internet      BOOLEAN,
    fl_laboratorio   BOOLEAN
);

-- Índices B-Tree em colunas de busca/filtro frequente (RNF02 - tempo de resposta)
CREATE INDEX IF NOT EXISTS idx_dim_escola_municipio       ON dim_escola (municipio);
CREATE INDEX IF NOT EXISTS idx_dim_escola_nucleo_regional ON dim_escola (nucleo_regional);

-- ----------------------------------------------------------------------------
-- DIM_CONTEXTO
-- Grão: uma linha por combinação (valor de INSE, faixa) associada a uma escola/ano
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_contexto (
    id_contexto   SERIAL PRIMARY KEY,
    nu_inse_valor NUMERIC(4,2),
    faixa_inse    VARCHAR(20)                     -- ex: Baixo, Médio-baixo, Médio, Médio-alto, Alto
);

CREATE INDEX IF NOT EXISTS idx_dim_contexto_faixa ON dim_contexto (faixa_inse);

-- ----------------------------------------------------------------------------
-- DIM_TEMPO
-- Grão: um ano de referência por linha
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_tempo (
    id_tempo SERIAL PRIMARY KEY,
    nu_ano   INTEGER NOT NULL UNIQUE
);

-- ----------------------------------------------------------------------------
-- FATO_DESEMPENHO_ESCOLAR
-- Grão: uma linha por escola, por ano letivo (escola-ano), conforme seção 2.3.1 do TCC1
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fato_desempenho_escolar (
    id_fato             SERIAL PRIMARY KEY,
    co_entidade_fk      INTEGER NOT NULL REFERENCES dim_escola (co_entidade),
    id_contexto_fk      INTEGER REFERENCES dim_contexto (id_contexto),
    id_tempo_fk         INTEGER NOT NULL REFERENCES dim_tempo (id_tempo),
    nu_nota_portugues   NUMERIC(5,2),
    nu_nota_matematica  NUMERIC(5,2),
    tx_aprovacao        NUMERIC(5,2),
    tx_reprovacao       NUMERIC(5,2),
    tx_abandono         NUMERIC(5,2),

    -- garante o grão escola-ano: não deixa duplicar a mesma escola no mesmo ano
    CONSTRAINT uq_fato_escola_ano UNIQUE (co_entidade_fk, id_tempo_fk)
);

-- Índice composto para acelerar filtros combinados entre INSE e desempenho
-- (citado explicitamente na seção 2.3 do TCC1)
CREATE INDEX IF NOT EXISTS idx_fato_contexto_tempo
    ON fato_desempenho_escolar (id_contexto_fk, id_tempo_fk);

CREATE INDEX IF NOT EXISTS idx_fato_escola
    ON fato_desempenho_escolar (co_entidade_fk);

COMMIT;

-- ============================================================================
-- Acesso somente-leitura para o Power BI (RNF04 - seção 2.3 do TCC1)
-- Rode este bloco separadamente, ajustando a senha antes de usar.
-- Se estiver com pouco tempo, pode pular esta parte (ver "Simplificação"
-- na seção 4 do guia) e conectar o Power BI com o usuário principal.
-- ============================================================================
-- CREATE ROLE powerbi_readonly WITH LOGIN PASSWORD 'defina-uma-senha-forte-aqui';
-- GRANT CONNECT ON DATABASE <nome_do_seu_banco> TO powerbi_readonly;
-- GRANT USAGE ON SCHEMA public TO powerbi_readonly;
-- GRANT SELECT ON dim_escola, dim_contexto, dim_tempo, fato_desempenho_escolar
--     TO powerbi_readonly;
-- -- garante que tabelas futuras criadas pelo seu usuário também fiquem
-- -- automaticamente visíveis em modo leitura para o Power BI:
-- ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO powerbi_readonly;

-- ============================================================================
-- Consultas de verificação rápida (rode depois do ETL para conferir a carga)
-- ============================================================================
-- SELECT COUNT(*) AS total_escolas FROM dim_escola;
-- SELECT COUNT(*) AS total_registros_fato FROM fato_desempenho_escolar;
-- SELECT nu_ano, COUNT(*) FROM fato_desempenho_escolar f
--   JOIN dim_tempo t ON t.id_tempo = f.id_tempo_fk GROUP BY nu_ano;

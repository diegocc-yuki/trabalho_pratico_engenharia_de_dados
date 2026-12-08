-- Parte do Vinícius: disciplina e fato de turma.
-- Execute em dw_universidade, como proprietário (o mesmo que rodou 01_criar_dw.sql).
-- Não apaga nada: só cria tabelas de estágio e views novas.
BEGIN;
DO $$ BEGIN IF current_database() <> 'dw_universidade' THEN RAISE EXCEPTION 'Execute apenas em dw_universidade'; END IF; END $$;

CREATE TABLE IF NOT EXISTS stg.disciplina (
 fonte text NOT NULL, codigo text NOT NULL, nome text, creditos integer, depto text,
 PRIMARY KEY(fonte,codigo)
);
-- Uma linha por turma, com as métricas já calculadas na origem (evita multiplicar por professor).
CREATE TABLE IF NOT EXISTS stg.turma (
 fonte text NOT NULL, id_turma text NOT NULL, codigo_turma text, cod_disc text NOT NULL,
 ano integer NOT NULL, periodo integer NOT NULL,
 matriculados integer, media_notas numeric(8,4), aprovados integer, reprovados integer,
 PRIMARY KEY(fonte,id_turma)
);
CREATE TABLE IF NOT EXISTS stg.leciona (
 fonte text NOT NULL, id_turma text NOT NULL, matricula text NOT NULL,
 PRIMARY KEY(fonte,id_turma,matricula)
);

-- Disciplina: PostgreSQL tem prioridade sobre MongoDB quando a chave AULA:<cod_disc> se repete.
CREATE OR REPLACE VIEW stg.v_disciplina AS
WITH p AS (
 SELECT DISTINCT ON (chave_origem) * FROM (
  SELECT CASE WHEN fonte='UFS' THEN 'UFS:' ELSE 'AULA:' END || codigo AS chave_origem,
         codigo,nome,creditos,depto,fonte,
         CASE fonte WHEN 'PG' THEN 1 WHEN 'MONGO' THEN 2 ELSE 1 END prioridade
  FROM stg.disciplina
 ) x ORDER BY chave_origem,prioridade
)
SELECT p.chave_origem,p.codigo,p.nome,p.creditos AS cr_total,
       COALESCE(d.nome,p.depto) AS departamento_responsavel,
       d.chave_origem AS chave_departamento_responsavel,p.fonte
FROM p LEFT JOIN LATERAL (
 SELECT MIN(d.chave_origem) AS chave_origem, MIN(d.nome) AS nome
 FROM stg.v_departamento d
 WHERE (p.fonte='UFS' AND d.fonte='UFS' AND (d.chave_origem='UFS:'||p.depto
        OR upper(trim(d.nome))=upper(trim(p.depto)) OR upper(trim(d.codigo))=upper(trim(p.depto))))
    OR (p.fonte<>'UFS' AND d.chave_origem='AULA:'||p.depto)
 HAVING count(*)=1
) d ON true;

-- Turma: uma linha por chave de turma; PG > MONGO.
CREATE OR REPLACE VIEW stg.v_turma AS
SELECT DISTINCT ON (chave_turma) * FROM (
 SELECT CASE WHEN fonte='UFS' THEN 'UFS:' ELSE 'AULA:' END || id_turma AS chave_turma,
        CASE WHEN fonte='UFS' THEN 'UFS:' ELSE 'AULA:' END AS prefixo,
        id_turma,codigo_turma,cod_disc,ano,periodo,matriculados,media_notas,aprovados,reprovados,fonte,
        CASE fonte WHEN 'PG' THEN 1 WHEN 'MONGO' THEN 2 ELSE 1 END prioridade
 FROM stg.turma
) x ORDER BY chave_turma,prioridade;

-- Fato: grão turma x professor. Os professores vêm da mesma fonte que "venceu" para a turma.
-- Turmas sem professor, disciplina ou semestre na dimensão ficam de fora (ver 07_validar_disciplina_fato.sql).
CREATE OR REPLACE VIEW stg.v_fato_turma AS
SELECT t.chave_turma,t.codigo_turma,t.fonte,
       dp.id_professor,dd.id_disciplina,dep.id_departamento,ds.id_semestre,
       t.matriculados,t.media_notas,t.aprovados,t.reprovados
FROM stg.v_turma t
JOIN stg.leciona l ON l.fonte=t.fonte AND l.id_turma=t.id_turma
JOIN dw.dim_professor dp ON dp.chave_origem=t.prefixo||l.matricula
JOIN dw.dim_disciplina dd ON dd.chave_origem=t.prefixo||t.cod_disc
LEFT JOIN dw.dim_departamento dep ON dep.chave_origem=dd.chave_departamento_responsavel
JOIN dw.dim_semestre ds ON ds.ano=t.ano AND ds.periodo=t.periodo;

-- Novas tabelas e views precisam de permissão para o usuário do ETL.
GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA dw,stg TO dw_etl;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA dw,stg TO dw_etl;
COMMIT;

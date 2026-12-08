-- Execute em dw_universidade depois de carregar as três fontes.
-- Verifica cobertura das chaves de origem e conflitos entre as bases didáticas.
SELECT 'departamento' AS entidade, fonte, count(*) AS quantidade
FROM stg.departamento GROUP BY fonte
UNION ALL SELECT 'professor', fonte, count(*) FROM stg.professor GROUP BY fonte
UNION ALL SELECT 'semestre', fonte, count(*) FROM stg.semestre GROUP BY fonte
ORDER BY 1,2;

SELECT 'departamento' AS dimensao, count(*) AS pendentes
FROM stg.v_departamento v
WHERE NOT EXISTS (SELECT 1 FROM dw.dim_departamento d WHERE d.chave_origem=v.chave_origem)
UNION ALL
SELECT 'professor', count(*) FROM stg.v_professor v
WHERE NOT EXISTS (SELECT 1 FROM dw.dim_professor d WHERE d.chave_origem=v.chave_origem)
UNION ALL
SELECT 'semestre', count(*) FROM stg.v_semestre v
WHERE NOT EXISTS (SELECT 1 FROM dw.dim_semestre d WHERE d.ano=v.ano AND d.periodo=v.periodo);

-- Mesma chave de aula, atributos divergentes: revisar antes de considerar a carga final.
SELECT p.codigo, p.nome AS nome_pg, m.nome AS nome_mongo
FROM stg.departamento p
JOIN stg.departamento m ON p.codigo=m.codigo AND m.fonte='MONGO'
WHERE p.fonte='PG' AND p.nome IS DISTINCT FROM m.nome;

SELECT p.matricula, p.nome AS nome_pg, m.nome AS nome_mongo,
       p.jornada AS jornada_pg, m.jornada AS jornada_mongo,
       p.formacao AS formacao_pg, m.formacao AS formacao_mongo,
       p.lotacao AS lotacao_pg, m.lotacao AS lotacao_mongo
FROM stg.professor p
JOIN stg.professor m ON p.matricula=m.matricula AND m.fonte='MONGO'
WHERE p.fonte='PG' AND (p.nome,p.jornada,p.formacao,p.lotacao)
    IS DISTINCT FROM (m.nome,m.jornada,m.formacao,m.lotacao);

-- Executar em dw_universidade após os pipelines.
SELECT 'dim_departamento' tabela,count(*) quantidade FROM dw.dim_departamento
UNION ALL SELECT 'dim_professor',count(*) FROM dw.dim_professor
UNION ALL SELECT 'dim_semestre',count(*) FROM dw.dim_semestre
UNION ALL SELECT 'dim_disciplina',count(*) FROM dw.dim_disciplina
UNION ALL SELECT 'fato_turma',count(*) FROM dw.fato_turma;
SELECT fonte,count(*) FROM dw.dim_professor GROUP BY fonte ORDER BY fonte;
SELECT fonte,count(*) FROM dw.dim_departamento GROUP BY fonte ORDER BY fonte;
SELECT ano,periodo FROM dw.dim_semestre ORDER BY ano,periodo;
SELECT * FROM dw.dim_professor WHERE chave_departamento_lotacao IS NULL;
SELECT fonte,count(*) FROM stg.professor GROUP BY fonte;
SELECT fonte,count(*) FROM stg.departamento GROUP BY fonte;
SELECT fonte,count(*) FROM stg.semestre GROUP BY fonte;

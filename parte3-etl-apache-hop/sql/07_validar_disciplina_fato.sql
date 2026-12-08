-- Executar em dw_universidade depois dos pipelines 05 e 06.
SELECT 'dim_disciplina' tabela,count(*) quantidade FROM dw.dim_disciplina
UNION ALL SELECT 'fato_turma (linhas)',count(*) FROM dw.fato_turma
UNION ALL SELECT 'fato_turma (turmas distintas)',count(DISTINCT chave_turma) FROM dw.fato_turma;
SELECT fonte,count(*) FROM dw.dim_disciplina GROUP BY fonte ORDER BY fonte;
SELECT fonte,count(DISTINCT chave_turma) turmas,count(*) linhas FROM dw.fato_turma GROUP BY fonte ORDER BY fonte;
-- Turmas do estágio que NÃO entraram na fato (e o motivo provável)
SELECT t.chave_turma,t.fonte,
 CASE WHEN NOT EXISTS (SELECT 1 FROM stg.leciona l WHERE l.fonte=t.fonte AND l.id_turma=t.id_turma) THEN 'sem professor no estágio'
      WHEN NOT EXISTS (SELECT 1 FROM dw.dim_disciplina d WHERE d.chave_origem=t.prefixo||t.cod_disc) THEN 'disciplina fora da dimensão'
      WHEN NOT EXISTS (SELECT 1 FROM dw.dim_semestre s WHERE s.ano=t.ano AND s.periodo=t.periodo) THEN 'semestre fora da dimensão'
      ELSE 'professor fora da dimensão' END motivo
FROM stg.v_turma t
WHERE NOT EXISTS (SELECT 1 FROM dw.fato_turma f WHERE f.chave_turma=t.chave_turma)
ORDER BY 3,1 LIMIT 50;
-- Métricas ausentes devem estar como NULL, nunca zero por falta de dado
SELECT count(*) FILTER (WHERE media_notas IS NULL) sem_media,
       count(*) FILTER (WHERE aprovados IS NULL) sem_aprovados,
       count(*) FILTER (WHERE reprovados IS NULL) sem_reprovados,
       count(*) FILTER (WHERE matriculados IS NULL) sem_matriculados
FROM dw.fato_turma;
-- Disciplinas sem departamento resolvido (quantidade e amostra)
SELECT fonte,count(*) FROM dw.dim_disciplina WHERE chave_departamento_responsavel IS NULL GROUP BY fonte;
SELECT chave_origem,codigo,nome FROM dw.dim_disciplina WHERE chave_departamento_responsavel IS NULL ORDER BY 1 LIMIT 30;

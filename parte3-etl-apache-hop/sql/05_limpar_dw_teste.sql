-- SOMENTE no database dw_universidade, como proprietário. Apaga apenas DW/staging.
-- Para simular avaliação, nunca execute nos bancos operacionais.
-- (Atualizado: inclui também o estágio de disciplina, turma e leciona, criado por 06_disciplina_fato.sql.)
BEGIN;
DO $$ BEGIN IF current_database() <> 'dw_universidade' THEN RAISE EXCEPTION 'Execute apenas em dw_universidade'; END IF; END $$;
TRUNCATE dw.fato_turma,dw.dim_disciplina,dw.dim_professor,dw.dim_departamento,dw.dim_semestre RESTART IDENTITY;
TRUNCATE stg.professor,stg.departamento,stg.semestre,stg.disciplina,stg.turma,stg.leciona;
COMMIT;

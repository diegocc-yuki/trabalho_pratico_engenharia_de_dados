-- Consultas somente de leitura para demonstrar o banco ao professor.
-- Nunca altera tabelas, usuários ou dados.
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'universidade' AND table_type = 'BASE TABLE'
ORDER BY table_name;

SELECT COUNT(*) AS usuarios FROM universidade.usuario;
SELECT COUNT(*) AS professores FROM universidade.professor;
SELECT COUNT(*) AS turmas FROM universidade.turma;
SELECT COUNT(*) AS alocacoes_de_docentes FROM universidade.leciona;

SELECT cpf, nome, login, data_nascimento
FROM universidade.usuario
ORDER BY nome LIMIT 30;

SELECT p.mat_professor, u.nome, p.departamento, p.formacao, p.tipo_jornada_trabalho
FROM universidade.professor p
LEFT JOIN universidade.usuario u ON u.cpf = p.cpf
ORDER BY p.mat_professor LIMIT 30;

SELECT t.id_turma, t.cod_disc, t.numero, t.ano, t.semestre
FROM universidade.turma t
ORDER BY t.id_turma LIMIT 30;

SELECT l.id_turma, l.mat_professor, u.nome AS professor
FROM universidade.leciona l
JOIN universidade.professor p ON p.mat_professor = l.mat_professor
LEFT JOIN universidade.usuario u ON u.cpf = p.cpf
ORDER BY l.id_turma, l.mat_professor LIMIT 30;

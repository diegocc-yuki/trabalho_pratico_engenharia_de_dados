-- EXECUTAR somente após conferir o diagnóstico no aplicativo.
-- No dump original a sequência seq_turma inicia em 1, enquanto
-- as turmas são inseridas com IDs explícitos (1, 2, ...).
-- Ajusta a sequência sem apagar/alterar as turmas existentes e sem retroceder.
SELECT setval(
    'universidade.seq_turma'::regclass,
    GREATEST(
        COALESCE((SELECT MAX(id_turma) FROM universidade.turma), 1),
        (SELECT last_value FROM universidade.seq_turma),
        1
    ),
    EXISTS (SELECT 1 FROM universidade.turma)
);

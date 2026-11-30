"""Conexão e regras de integridade referencial (o MongoDB não faz isso sozinho)."""
import os
from pymongo import MongoClient

# coleção: [(campos locais, coleção referenciada, campos lá)]
REFERENCIAS = {
    "professor":    [(("cpf",), "usuario", ("cpf",)),
                     (("departamento",), "departamento", ("cod_depto",))],
    "departamento": [(("chefe",), "professor", ("mat_professor",))],
    "estudante":    [(("cpf",), "usuario", ("cpf",))],
    "vinculo":      [(("mat_estudante",), "estudante", ("mat_estudante",)),
                     (("curso",), "curso", ("idCurso",))],
    "plano":        [(("id_projeto",), "projeto", ("id_projeto",)),
                     (("mat_professor",), "professor", ("mat_professor",)),
                     (("mat_estudante",), "estudante", ("mat_estudante",))],
    "disciplina":   [(("pre_req",), "disciplina", ("cod_disc",)),
                     (("depto_responsavel",), "departamento", ("cod_depto",))],
    "turma":        [(("cod_disc",), "disciplina", ("cod_disc",)),
                     (("ano", "semestre"), "semestre", ("ano", "semestre"))],
    "leciona":      [(("id_turma",), "turma", ("id_turma",)),
                     (("mat_professor",), "professor", ("mat_professor",))],
    "cursa":        [(("mat_estudante",), "estudante", ("mat_estudante",)),
                     (("id_turma",), "turma", ("id_turma",))],
}


def conectar():
    uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
    cliente = MongoClient(uri, serverSelectionTimeoutMS=5000)
    cliente.admin.command("ping")
    return cliente["engenharia_dados"]


def checar_referencias(db, colecao, doc):
    for locais, alvo, remotos in REFERENCIAS.get(colecao, []):
        valores = [doc.get(c) for c in locais]
        if any(v is None for v in valores):
            continue  # igual ao SQL: referência vazia é permitida
        if not db[alvo].find_one(dict(zip(remotos, valores))):
            raise ValueError(f"{colecao}: não existe {alvo} com {dict(zip(remotos, valores))}")

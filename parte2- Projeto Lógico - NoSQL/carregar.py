"""Cria as coleções com validações e carrega os dados de universidade.sql.
ATENÇÃO: apaga e recria as coleções do banco 'engenharia_dados' no MongoDB (pede confirmação)."""
import ast
import re
from datetime import datetime
from pathlib import Path
from banco import conectar, checar_referencias

TXT, INT, NUM, DATA, LISTA = "string", ["int", "long"], ["double", "int", "long"], "date", "array"


def campo(tipo, obrigatorio=False, **regras):
    return {"tipo": tipo, "obrigatorio": obrigatorio, "regras": regras}


MAT = dict(maxLength=7)
# A ordem dos campos é a mesma das colunas no .sql
COLECOES = {
    "usuario": {"cpf": campo(TXT, True, pattern="^[0-9]{1,13}$"), "nome": campo(TXT, True, maxLength=100),
                "data_nascimento": campo(DATA), "email": campo(LISTA, items={"bsonType": "string"}),
                "telefone": campo(LISTA, items={"bsonType": "string"}), "login": campo(TXT, maxLength=45),
                "senha": campo(TXT, maxLength=32)},
    "professor": {"mat_professor": campo(TXT, True, **MAT), "cpf": campo(TXT), "departamento": campo(TXT, maxLength=5),
                  "formacao": campo(TXT, enum=["Graduação", "Especialização", "Mestrado", "Doutorado"]),
                  "data_admissao": campo(DATA), "tipo_jornada_trabalho": campo(TXT, enum=["20h", "40h", "DE"]),
                  "salario": campo(NUM)},
    "departamento": {"cod_depto": campo(TXT, True, maxLength=5), "nome": campo(TXT, True, maxLength=50),
                     "chefe": campo(TXT, **MAT), "orcamento": campo(NUM, minimum=0, exclusiveMinimum=True),
                     "comissal": campo(NUM)},
    "curso": {"idCurso": campo(INT, True), "nome": campo(TXT, True, maxLength=100),
              "grau": campo(TXT, enum=["Bacharelado", "Licenciatura Plena"]),
              "turno": campo(TXT, True, enum=["Matutino", "Vespertino", "Noturno", "Turno Indefinido"]),
              "campus": campo(TXT, maxLength=100),
              "nivel": campo(TXT, enum=["Graduação", "Mestrado", "Doutorado", "Lato"])},
    "estudante": {"mat_estudante": campo(TXT, True, **MAT), "cpf": campo(TXT), "mc": campo(NUM),
                  "ano_ingresso": campo(INT)},
    "vinculo": {"idVinculo": campo(INT, True), "mat_estudante": campo(TXT, **MAT), "curso": campo(INT),
                "data_entrada": campo(DATA),
                "status": campo(TXT, enum=["Ativo", "Cancelada", "Formando", "Graduado"]),
                "data_saida": campo(DATA)},
    "projeto": {"id_projeto": campo(INT, True), "descricao": campo(TXT)},
    "plano": {"id_projeto": campo(INT), "mat_professor": campo(TXT), "mat_estudante": campo(TXT, True),
              "ano": campo(INT, True)},
    "disciplina": {"cod_disc": campo(TXT, True, maxLength=8), "nome": campo(TXT, True, maxLength=40),
                   "pre_req": campo(TXT, maxLength=8), "creditos": campo(INT, minimum=1, maximum=11),
                   "depto_responsavel": campo(TXT, maxLength=5)},
    "semestre": {"ano": campo(INT, True), "semestre": campo(INT, True), "data_inicio": campo(DATA),
                 "data_fom": campo(DATA)},
    "sala": {"id_sala": campo(INT, True), "descricao": campo(TXT)},
    "horario": {"id_horario": campo(INT, True), "dia": campo(TXT, True, maxLength=15), "slot": campo(INT, True)},
    "turma": {"id_turma": campo(INT, True), "cod_disc": campo(TXT, True), "numero": campo(INT),
              "ano": campo(INT), "semestre": campo(INT)},
    "leciona": {"id_turma": campo(INT, True), "mat_professor": campo(TXT, True)},
    "alocacao": {"id_turma": campo(INT, True), "id_horario": campo(INT, True), "id_sala": campo(INT)},
    "cursa": {"mat_estudante": campo(TXT, True), "id_turma": campo(INT, True), "nota": campo(NUM)},
}

# chaves primárias e UNIQUE
UNICOS = {
    "usuario": [["cpf"], ["login"]], "professor": [["mat_professor"], ["cpf"]],
    "departamento": [["cod_depto"]], "curso": [["idCurso"], ["nome", "turno", "campus", "nivel"]],
    "estudante": [["mat_estudante"], ["cpf"]], "vinculo": [["idVinculo"]], "projeto": [["id_projeto"]],
    "plano": [["mat_estudante", "ano"]], "disciplina": [["cod_disc"]], "semestre": [["ano", "semestre"]],
    "sala": [["id_sala"]], "horario": [["id_horario"]],
    "turma": [["id_turma"], ["cod_disc", "numero", "semestre", "ano"]],
    "leciona": [["id_turma", "mat_professor"]], "alocacao": [["id_turma", "id_horario"], ["id_horario", "id_sala"]],
    "cursa": [["mat_estudante", "id_turma"]],
}


def esquema(campos):
    props = {}
    for nome, c in campos.items():
        tipos = c["tipo"] if isinstance(c["tipo"], list) else [c["tipo"]]
        regras = dict(c["regras"])
        if not c["obrigatorio"]:
            tipos = tipos + ["null"]
            if "enum" in regras:
                regras["enum"] = regras["enum"] + [None]
        props[nome] = {"bsonType": tipos, **regras}
    return {"$jsonSchema": {"bsonType": "object", "properties": props,
                            "required": [n for n, c in campos.items() if c["obrigatorio"]]}}


def valores(texto):
    """Converte o conteúdo de VALUES(...) em uma lista Python."""
    texto = re.sub(r"\{([^}]*)\}",
                   lambda m: repr([x.strip().strip('"') for x in m.group(1).split(",")]).replace("'{", "{"), texto)
    texto = re.sub(r"'(\[.*?\])'", r"\1", texto)
    texto = re.sub(r"\bNULL\b", "None", texto, flags=re.I)
    return list(ast.literal_eval("(" + texto + ",)"))


def converter(tipo, v):
    if v is None:
        return None
    if tipo == DATA:
        return datetime.strptime(v, "%Y/%m/%d")
    if tipo == TXT:
        return str(v)
    if tipo == INT:
        return int(v)
    if tipo == NUM:
        return float(v)
    return v


def ler_sql(caminho="universidade.sql"):
    sql = Path(caminho).read_text(encoding="utf-8")
    dados = {nome: [] for nome in COLECOES}
    padrao = r"insert\s+into\s+universidade\.(\w+)\s+values\s*\((.*?)\)\s*;"
    for nome, corpo in re.findall(padrao, sql, flags=re.I | re.S):
        campos = COLECOES[nome]
        dados[nome].append({n: converter(c["tipo"], v) for (n, c), v in zip(campos.items(), valores(corpo))})
    padrao = r"UPDATE universidade\.departamento SET chefe = '(\w+)' WHERE cod_depto = '(\w+)'"
    for chefe, depto in re.findall(padrao, sql):
        next(d for d in dados["departamento"] if d["cod_depto"] == depto)["chefe"] = chefe
    return dados


def main():
    dados = ler_sql()
    db = conectar()
    existentes = db.list_collection_names()
    if existentes:
        print("Coleções que já existem em", db.name)
        for nome in sorted(existentes):
            aviso = "SERÁ APAGADA" if nome in COLECOES else "não será mexida"
            print(f"  {nome}: {db[nome].count_documents({})} documento(s) - {aviso}")
        if input("Digite SIM para continuar: ").strip() != "SIM":
            print("Cancelado. Nada foi alterado.")
            return
    for nome, campos in COLECOES.items():
        db.drop_collection(nome)
        db.create_collection(nome, validator=esquema(campos))
        for chaves in UNICOS[nome]:
            opcoes = {"unique": True}
            # campo único opcional (login, cpf): vários vazios são permitidos, como no SQL
            if len(chaves) == 1 and not campos[chaves[0]]["obrigatorio"]:
                opcoes["partialFilterExpression"] = {chaves[0]: {"$type": "string"}}
            db[nome].create_index([(k, 1) for k in chaves], **opcoes)
    for nome, docs in dados.items():
        if docs:
            db[nome].insert_many(docs)
        print(f"{nome:13} {len(docs):3} documentos")
    # confere as referências depois de tudo carregado (há referências circulares)
    for nome, docs in dados.items():
        for d in docs:
            checar_referencias(db, nome, d)
    print("Carga concluída e referências conferidas.")


if __name__ == "__main__":
    main()

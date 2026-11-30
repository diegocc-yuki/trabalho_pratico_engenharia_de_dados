"""CRUD no terminal para usuario, estudante, vinculo e curso."""
from pymongo.errors import DuplicateKeyError, WriteError
from banco import conectar, checar_referencias
from carregar import COLECOES, converter, DATA, LISTA

CHAVES = {"usuario": "cpf", "estudante": "mat_estudante", "vinculo": "idVinculo", "curso": "idCurso"}
AUTOMATICAS = {"vinculo", "curso"}  # id gerado pelo programa (era SERIAL)


def ler_campo(nome, info):
    dica = {DATA: " (AAAA/MM/DD)", LISTA: " (separe por vírgula)"}.get(str(info["tipo"]), "")
    if "enum" in info["regras"]:
        dica = f" {info['regras']['enum']}"
    texto = input(f"  {nome}{dica}: ").strip()
    if not texto:
        return None
    if info["tipo"] == LISTA:
        return [x.strip() for x in texto.split(",")]
    return converter(info["tipo"], texto)


def ler_chave(colecao):
    chave = CHAVES[colecao]
    return {chave: converter(COLECOES[colecao][chave]["tipo"], input(f"  {chave}: ").strip())}


def criar(db, colecao):
    chave = CHAVES[colecao]
    doc = {}
    if colecao in AUTOMATICAS:
        ultimo = db[colecao].find_one(sort=[(chave, -1)])
        doc[chave] = ultimo[chave] + 1 if ultimo else 1
    for nome, info in COLECOES[colecao].items():
        if nome not in doc:
            doc[nome] = ler_campo(nome, info)
    checar_referencias(db, colecao, doc)
    db[colecao].insert_one(doc)
    print("Inserido:", doc)


def consultar(db, colecao):
    texto = input(f"  {CHAVES[colecao]} (vazio = todos): ").strip()
    filtro = {}
    if texto:
        chave = CHAVES[colecao]
        filtro = {chave: converter(COLECOES[colecao][chave]["tipo"], texto)}
    docs = list(db[colecao].find(filtro, {"_id": 0}))
    for d in docs:
        print(d)
    print(f"{len(docs)} documento(s).")


def atualizar(db, colecao):
    filtro = ler_chave(colecao)
    atual = db[colecao].find_one(filtro)
    if not atual:
        return print("Não encontrado.")
    print("Atual:", atual)
    print("Digite os novos valores (vazio = manter). A chave não pode ser alterada.")
    novos = {}
    for nome, info in COLECOES[colecao].items():
        if nome != CHAVES[colecao]:
            valor = ler_campo(nome, info)
            if valor is not None:
                novos[nome] = valor
    if not novos:
        return print("Nada a alterar.")
    checar_referencias(db, colecao, {**atual, **novos})
    db[colecao].update_one(filtro, {"$set": novos})
    print("Atualizado:", db[colecao].find_one(filtro))


def excluir(db, colecao):
    filtro = ler_chave(colecao)
    doc = db[colecao].find_one(filtro)
    if not doc:
        return print("Não encontrado.")
    # Reproduz o ON DELETE do script SQL
    if colecao == "usuario":
        db.professor.update_many({"cpf": doc["cpf"]}, {"$set": {"cpf": None}})
        db.estudante.update_many({"cpf": doc["cpf"]}, {"$set": {"cpf": None}})
    elif colecao == "curso":
        db.vinculo.update_many({"curso": doc["idCurso"]}, {"$set": {"curso": None}})
    elif colecao == "estudante":
        mat = {"mat_estudante": doc["mat_estudante"]}
        # no SQL, plano.mat_estudante faz parte da chave primária: não aceita SET NULL
        if db.plano.find_one(mat):
            return print("Exclusão negada: o estudante tem plano de trabalho.")
        db.vinculo.update_many(mat, {"$set": {"mat_estudante": None}})
        db.cursa.delete_many(mat)
    db[colecao].delete_one(filtro)
    print("Excluído:", doc)


def main():
    db = conectar()
    acoes = {"1": criar, "2": consultar, "3": atualizar, "4": excluir}
    nomes = list(CHAVES)
    while True:
        print("\nColeção: " + "  ".join(f"{i}) {n}" for i, n in enumerate(nomes, 1)) + "  0) sair")
        c = input("> ").strip()
        if c == "0":
            break
        if c not in ("1", "2", "3", "4"):
            continue
        print("1) criar  2) consultar  3) atualizar  4) excluir")
        acao = acoes.get(input("> ").strip())
        if not acao:
            continue
        try:
            acao(db, nomes[int(c) - 1])
        except DuplicateKeyError:
            print("ERRO: chave ou valor único repetido.")
        except WriteError as e:
            print("ERRO: o banco recusou (campo obrigatório ou valor inválido).", e.details.get("errmsg", ""))
        except ValueError as e:
            print("ERRO:", e)


if __name__ == "__main__":
    main()

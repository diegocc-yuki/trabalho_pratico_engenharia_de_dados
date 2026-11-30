"""Só consulta: lista as coleções existentes. Não altera nada."""
from banco import conectar

db = conectar()
nomes = db.list_collection_names()
print("Conectado ao banco", db.name)
for nome in sorted(nomes):
    print(f"  {nome}: {db[nome].count_documents({})} documento(s)")
if not nomes:
    print("  (nenhuma coleção)")

"""Extrai MongoDB ao vivo, sem escrita, para CSV intermediário do Hop.
Mapeamento padrão conferido com banco.py e carregar.py da Parte 2.
"""
import argparse, json, os, getpass
from pathlib import Path
from preparar_csv import write, clean, OUT

def get(doc,path):
    for key in (path or '').split('.'):
        if not key or not isinstance(doc,dict): return None
        doc=doc.get(key)
    return doc

def val(doc, spec, key): return clean(get(doc,spec.get(key)))

def cpf_key(s):
    # Compatibiliza representação numérica do dump com string Mongo.
    s=str(s or '').strip()
    return str(int(s)) if s.isdigit() else s

def export(db, spec):
    required=('departamento','professor','semestre','usuario')
    for k in required:
        if spec[k]['collection'] not in db.list_collection_names(): raise ValueError('Coleção não encontrada: '+spec[k]['collection'])
    us=spec.get('usuario'); names={}
    if us and us['collection'] in db.list_collection_names():
        for doc in db[us['collection']].find({}, {us['cpf']:1,us['nome']:1}):
            k=cpf_key(val(doc,us,'cpf'))
            if k: names[k]=val(doc,us,'nome')
    d=spec['departamento']; p=spec['professor']; s=spec['semestre']
    dep=[dict(fonte='MONGO',codigo=val(x,d,'codigo'),nome=val(x,d,'nome'),sigla=val(x,d,'codigo')) for x in db[d['collection']].find({})]
    prof=[dict(fonte='MONGO',matricula=val(x,p,'matricula'),nome=val(x,p,'nome') or names.get(cpf_key(val(x,p,'cpf')),''),jornada=val(x,p,'jornada'),formacao=val(x,p,'formacao'),lotacao=val(x,p,'lotacao')) for x in db[p['collection']].find({})]
    sem=[dict(fonte='MONGO',ano=str(int(val(x,s,'ano'))),periodo=str(int(val(x,s,'periodo')))) for x in db[s['collection']].find({})]
    if any(not x['nome'] for x in dep): raise ValueError('Departamento sem nome; confira o mapeamento')
    if not all((dep,prof,sem)): raise ValueError('Coleção vazia; confira a carga e o mapeamento')
    OUT.mkdir(parents=True,exist_ok=True)
    write('mongo_departamento.csv',['fonte','codigo','nome','sigla'],dep,['codigo'])
    write('mongo_professor.csv',['fonte','matricula','nome','jornada','formacao','lotacao'],prof,['matricula'])
    write('mongo_semestre.csv',['fonte','ano','periodo'],sem,['ano','periodo'])

if __name__=='__main__':
    from pymongo import MongoClient
    ap=argparse.ArgumentParser(); ap.add_argument('--mapa',default=str(Path(__file__).resolve().parent / 'mongo_mapeamento.example.json')); args=ap.parse_args()
    config=json.loads(Path(args.mapa).read_text(encoding='utf-8'))
    uri=os.environ.get('MONGO_URI') or getpass.getpass('URI MongoDB (oculta): ')
    with MongoClient(uri,serverSelectionTimeoutMS=10000) as client:
        client.admin.command('ping');export(client[config['database']],config['collections'])

"""Extrai disciplina, turma e leciona do MongoDB (somente leitura) para CSV do Hop.
As métricas da turma são calculadas a partir da coleção 'cursa', uma vez por turma:
  matriculados = documentos de cursa; media/aprovados/reprovados só existem se houver nota (senão vazio = NULL).
Usa a variável de ambiente MONGO_URI (ou pergunta, sem mostrar o que é digitado)."""
import getpass, os
from preparar_csv import write, clean, OUT

DATABASE = 'engenharia_dados'
APROVACAO = 5.0


def texto(v):
    return '' if v is None else clean(v)


def inteiro(v):
    return '' if v in (None, '') else str(int(v))


def metricas(notas):
    """notas: lista com uma entrada por aluno matriculado (None = sem nota)."""
    validas = [float(n) for n in notas if n is not None]
    if not validas:
        return dict(matriculados=str(len(notas)), media_notas='', aprovados='', reprovados='')
    return dict(matriculados=str(len(notas)), media_notas=f'{sum(validas)/len(validas):.4f}',
                aprovados=str(sum(n >= APROVACAO for n in validas)),
                reprovados=str(sum(n < APROVACAO for n in validas)))


def export(db):
    for nome in ('disciplina', 'turma', 'leciona', 'cursa'):
        if nome not in db.list_collection_names():
            raise ValueError('Coleção não encontrada: ' + nome)
    notas = {}
    for c in db['cursa'].find({}):
        notas.setdefault(int(c['id_turma']), []).append(c.get('nota'))
    disc = [dict(fonte='MONGO', codigo=texto(d['cod_disc']), nome=texto(d.get('nome')), creditos=inteiro(d.get('creditos')),
                 depto=texto(d.get('depto_responsavel'))) for d in db['disciplina'].find({})]
    turmas = []
    for t in db['turma'].find({}):
        turmas.append(dict(fonte='MONGO', id_turma=str(int(t['id_turma'])), codigo_turma=texto(t.get('numero')),
                           cod_disc=texto(t['cod_disc']), ano=inteiro(t['ano']), periodo=inteiro(t['semestre']),
                           **metricas(notas.get(int(t['id_turma']), []))))
    lec = [dict(fonte='MONGO', id_turma=str(int(x['id_turma'])), matricula=texto(x['mat_professor'])) for x in db['leciona'].find({})]
    if not disc or not turmas:
        raise ValueError('Coleção vazia; confira a carga do MongoDB')
    OUT.mkdir(parents=True, exist_ok=True)
    write('mongo_disciplina.csv', ['fonte', 'codigo', 'nome', 'creditos', 'depto'], disc, ['codigo'])
    write('mongo_turma.csv', ['fonte', 'id_turma', 'codigo_turma', 'cod_disc', 'ano', 'periodo', 'matriculados', 'media_notas', 'aprovados', 'reprovados'], turmas, ['id_turma'])
    write('mongo_leciona.csv', ['fonte', 'id_turma', 'matricula'], lec, ['id_turma', 'matricula'])


if __name__ == '__main__':
    from pymongo import MongoClient
    uri = os.environ.get('MONGO_URI') or getpass.getpass('URI MongoDB (oculta): ')
    with MongoClient(uri, serverSelectionTimeoutMS=10000) as client:
        client.admin.command('ping')
        export(client[DATABASE])

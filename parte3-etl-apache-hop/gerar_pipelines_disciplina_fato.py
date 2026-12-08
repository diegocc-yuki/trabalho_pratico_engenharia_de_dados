"""Gera os pipelines Apache Hop da disciplina e da fato (05_* estágio, 06_* dimensão/fato).
Mesmo formato dos pipelines do Diego (CSVInput/TableInput + InsertUpdate)."""
from pathlib import Path
import xml.etree.ElementTree as E

ROOT = Path(__file__).resolve().parent / 'pipelines'
INTEIROS = {'ano', 'periodo', 'creditos', 'matriculados', 'aprovados', 'reprovados'}
NUMEROS = {'media_notas'}


def sub(parent, tag, value=None):
    e = E.SubElement(parent, tag)
    if value is not None:
        e.text = str(value)
    return e


def add(parent, items):
    for k, v in items.items():
        sub(parent, k, v)


def node(root, name, typ, fields, x):
    t = sub(root, 'transform')
    add(t, dict(name=name, type=typ, description='', distribute='Y', custom_distribution='', copies=1))
    add(sub(t, 'partitioning'), dict(method='none', schema_name=''))
    fields(t)
    sub(t, 'attributes')
    add(sub(t, 'GUI'), dict(xloc=x, yloc=160))


def pipeline(name, description, src_type, src_fields, schema, table, columns, keys):
    root = E.Element('pipeline')
    info = sub(root, 'info')
    add(info, dict(name=name, name_sync_with_filename='Y', description=description, extended_description='',
                   pipeline_version='1.0', pipeline_type='Normal', pipeline_status=0))
    params = sub(info, 'parameters')
    if src_type == 'CSVInput':
        add(sub(params, 'parameter'), dict(name='DIR_DADOS', default_value='${PROJECT_HOME}/dados/preparados',
                                           description='Pasta absoluta dos CSVs preparados'))
    add(info, dict(capture_transform_performance='N', transform_performance_capturing_delay=1000,
                   transform_performance_capturing_size_limit=100))
    sub(root, 'notepads')
    add(sub(sub(root, 'order'), 'hop'), {'from': 'Extrair dados', 'to': 'Inserir ou atualizar', 'enabled': 'Y'})
    node(root, 'Extrair dados', src_type, src_fields, 120)

    def output(t):
        add(t, dict(connection='DW_AWS', commit=500, update_bypassed='N'))
        lk = sub(t, 'lookup')
        add(lk, dict(schema=schema, table=table))
        for k in keys:
            add(sub(lk, 'key'), dict(name=k, field=k, condition='=', name2=''))
        for c in columns:
            add(sub(lk, 'value'), dict(name=c, rename=c, update='N' if c in keys else 'Y'))
    node(root, 'Inserir ou atualizar', 'InsertUpdate', output, 440)
    sub(root, 'transform_error_handling')
    sub(root, 'attributes')
    E.indent(root, space='  ')
    E.ElementTree(root).write(ROOT / (name + '.hpl'), encoding='utf-8', xml_declaration=True)


def tabela(conexao, sql):
    return lambda t: add(t, dict(connection=conexao, sql=sql, limit=0, lookup='', execute_each_row='N', variables_active='N'))


def csv_(arquivo, cols):
    def fn(t):
        add(t, dict(filename='${DIR_DADOS}/' + arquivo, filename_field='', rownum_field='', include_filename='N',
                    separator=';', enclosure='"', header='Y', buffer_size=50000, lazy_conversion='N',
                    add_filename_result='N', parallel='N', newline_possible='N', encoding='UTF-8'))
        campos = sub(t, 'fields')
        for c in cols:
            tipo = 'Integer' if c in INTEIROS else 'Number' if c in NUMEROS else 'String'
            add(sub(campos, 'field'), dict(name=c, type=tipo, format='#.####' if tipo == 'Number' else '', currency='',
                                           decimal='.', group='', length=-1, precision=-1, trim_type='both'))
    return fn


SQL_PG = {
    'disciplina': "SELECT 'PG'::text fonte,cod_disc::text codigo,nome::text nome,creditos::integer creditos,"
                  "depto_responsavel::text depto FROM universidade.disciplina",
    'turma': "SELECT 'PG'::text fonte,t.id_turma::text id_turma,t.numero::text codigo_turma,t.cod_disc::text cod_disc,"
             "t.ano::integer ano,t.semestre::integer periodo,"
             "count(c.mat_estudante)::integer matriculados,"
             "round(avg(c.nota)::numeric,4) media_notas,"
             "CASE WHEN count(c.nota)=0 THEN NULL ELSE (count(*) FILTER (WHERE c.nota>=5))::integer END aprovados,"
             "CASE WHEN count(c.nota)=0 THEN NULL ELSE (count(*) FILTER (WHERE c.nota<5))::integer END reprovados "
             "FROM universidade.turma t LEFT JOIN universidade.cursa c ON c.id_turma=t.id_turma "
             "GROUP BY t.id_turma,t.numero,t.cod_disc,t.ano,t.semestre",
    'leciona': "SELECT 'PG'::text fonte,id_turma::text id_turma,mat_professor::text matricula FROM universidade.leciona"}
ESTAGIO = {
    'disciplina': (['fonte', 'codigo', 'nome', 'creditos', 'depto'], ['fonte', 'codigo']),
    'turma': (['fonte', 'id_turma', 'codigo_turma', 'cod_disc', 'ano', 'periodo', 'matriculados', 'media_notas',
               'aprovados', 'reprovados'], ['fonte', 'id_turma']),
    'leciona': (['fonte', 'id_turma', 'matricula'], ['fonte', 'id_turma', 'matricula'])}
PROFESSOR_EXTRA = (['fonte', 'matricula', 'nome', 'jornada', 'formacao', 'lotacao'], ['fonte', 'matricula'])

if __name__ == '__main__':
    n = 0
    for origem in ('pg', 'ufs', 'mongo'):
        for nome, (cols, keys) in ESTAGIO.items():
            n += 1
            if origem == 'pg':
                pipeline(f'05_{n:02d}_pg_{nome}', 'Extrai dados atuais do banco relacional para o estágio', 'TableInput',
                         tabela('PG_AWS', SQL_PG[nome]), 'stg', nome, cols, keys)
            else:
                pipeline(f'05_{n:02d}_{origem}_{nome}', f'Carrega CSV ({origem}) para o estágio', 'CSVInput',
                         csv_(f'{origem}_{nome}.csv', cols), 'stg', nome, cols, keys)
        if origem == 'ufs':
            n += 1
            cols, keys = PROFESSOR_EXTRA
            pipeline(f'05_{n:02d}_ufs_professor_extra', 'Docentes que aparecem nas turmas mas não em docentes.csv',
                     'CSVInput', csv_('ufs_professor_extra.csv', cols), 'stg', 'professor', cols, keys)
    cols = ['chave_origem', 'codigo', 'nome', 'cr_total', 'departamento_responsavel',
            'chave_departamento_responsavel', 'fonte']
    pipeline('06_1_dim_disciplina', 'Integra as fontes e povoa dw.dim_disciplina', 'TableInput',
             tabela('DW_AWS', 'SELECT ' + ','.join(cols) + ' FROM stg.v_disciplina'), 'dw', 'dim_disciplina', cols,
             ['chave_origem'])
    cols = ['chave_turma', 'codigo_turma', 'fonte', 'id_professor', 'id_disciplina', 'id_departamento', 'id_semestre',
            'matriculados', 'media_notas', 'aprovados', 'reprovados']
    pipeline('06_2_fato_turma', 'Resolve as chaves das dimensões e povoa dw.fato_turma', 'TableInput',
             tabela('DW_AWS', 'SELECT ' + ','.join(cols) + ' FROM stg.v_fato_turma'), 'dw', 'fato_turma', cols,
             ['chave_turma', 'id_professor'])

"""Gera pipelines Apache Hop em XML (metadados nativos)."""
from pathlib import Path
import xml.etree.ElementTree as E
ROOT=Path(__file__).resolve().parent/'pipelines'

def sub(parent,tag,value=None):
    e=E.SubElement(parent,tag)
    if value is not None:e.text=str(value)
    return e

def add(parent,items):
    for k,v in items.items():sub(parent,k,v)

def node(root,name,typ,fields,x):
    t=sub(root,'transform');add(t,dict(name=name,type=typ,description='',distribute='Y',custom_distribution='',copies=1));add(sub(t,'partitioning'),dict(method='none',schema_name=''))
    fields(t);sub(t,'attributes');add(sub(t,'GUI'),dict(xloc=x,yloc=160));return t

def pipeline(name,description,src_type,src_fields,target_schema,target_table,columns,keys):
    root=E.Element('pipeline');info=sub(root,'info');add(info,dict(name=name,name_sync_with_filename='Y',description=description,extended_description='',pipeline_version='1.0',pipeline_type='Normal',pipeline_status=0));params=sub(info,'parameters')
    if src_type=='CSVInput':add(sub(params,'parameter'),dict(name='DIR_DADOS',default_value='${PROJECT_HOME}/dados/preparados',description='Pasta absoluta dos CSVs preparados'))
    add(info,dict(capture_transform_performance='N',transform_performance_capturing_delay=1000,transform_performance_capturing_size_limit=100));sub(root,'notepads');order=sub(root,'order');add(sub(order,'hop'),{'from':'Extrair dados','to':'Inserir ou atualizar','enabled':'Y'})
    node(root,'Extrair dados',src_type,src_fields,120)
    def output(t):
        add(t,dict(connection='DW_AWS',commit=500,update_bypassed='N'));l=sub(t,'lookup');add(l,dict(schema=target_schema,table=target_table))
        for k in keys:add(sub(l,'key'),dict(name=k,field=k,condition='=',name2=''))
        for c in columns:add(sub(l,'value'),dict(name=c,rename=c,update='N' if c in keys else 'Y'))
    node(root,'Inserir ou atualizar','InsertUpdate',output,440);sub(root,'transform_error_handling');sub(root,'attributes')
    E.indent(root,space='  ');E.ElementTree(root).write(ROOT/(name+'.hpl'),encoding='utf-8',xml_declaration=True)

def table(connection,sql):
    return lambda t:add(t,dict(connection=connection,sql=sql,limit=0,lookup='',execute_each_row='N',variables_active='N'))

def csvfile(filename,cols):
    def fn(t):
        add(t,dict(filename='${DIR_DADOS}/'+filename,filename_field='',rownum_field='',include_filename='N',separator=';',enclosure='"',header='Y',buffer_size=50000,lazy_conversion='N',add_filename_result='N',parallel='N',newline_possible='N',encoding='UTF-8'))
        fields=sub(t,'fields')
        for c in cols:add(sub(fields,'field'),dict(name=c,type='Integer' if c in ('ano','periodo') else 'String',format='',currency='',decimal='.',group='',length=-1,precision=-1,trim_type='both'))
    return fn

spec={
 'departamento':(['fonte','codigo','nome','sigla'],['fonte','codigo'],"SELECT 'PG'::text fonte,cod_depto::text codigo,nome::text nome,cod_depto::text sigla FROM universidade.departamento"),
 'professor':(['fonte','matricula','nome','jornada','formacao','lotacao'],['fonte','matricula'],"SELECT 'PG'::text fonte,p.mat_professor::text matricula,u.nome::text nome,p.tipo_jornada_trabalho::text jornada,p.formacao::text formacao,p.departamento::text lotacao FROM universidade.professor p LEFT JOIN universidade.usuario u ON p.cpf=u.cpf"),
 'semestre':(['fonte','ano','periodo'],['fonte','ano','periodo'],"SELECT 'PG'::text fonte,ano::integer ano,semestre::integer periodo FROM universidade.semestre")}
for i,(name,(cols,keys,sql)) in enumerate(spec.items(),1):
    pipeline(f'01_{i}_pg_{name}','Extrai dados atuais do banco relacional', 'TableInput',table('PG_AWS',sql),'stg',name,cols,keys)
    pipeline(f'02_{i}_ufs_{name}','Carrega CSV oficial projetado na área de estágio','CSVInput',csvfile('ufs_'+name+'.csv',cols),'stg',name,cols,keys)
    pipeline(f'03_{i}_mongo_{name}','Carrega exportação atual do MongoDB, conforme contrato','CSVInput',csvfile('mongo_'+name+'.csv',cols),'stg',name,cols,keys)
for i,(name,cols,keys) in enumerate([
 ('departamento',['chave_origem','codigo','nome','fonte'],['chave_origem']),
 ('professor',['chave_origem','matricula','nome','tipo_jornada_trabalho','formacao','departamento_lotacao','chave_departamento_lotacao','fonte'],['chave_origem']),
 ('semestre',['ano','periodo'],['ano','periodo'])],1):
    pipeline(f'04_{i}_dim_{name}','Integra fontes, resolve chaves e povoa dimensão do DW','TableInput',table('DW_AWS','SELECT '+','.join(cols)+' FROM stg.v_'+name),'dw','dim_'+name,cols,keys)

import csv, tempfile, unittest, sys, json, xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
BASE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(BASE))
import preparar_csv as prep
import exportar_mongo as mongo

class TestProjeto(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.raw=Path(self.tmp.name)/'brutos';self.raw.mkdir();self.out=Path(self.tmp.name)/'preparados';self.out.mkdir()
    def file(self,name,text): (self.raw/name).write_text(text,encoding='utf-8')
    def read(self,name):
        with (self.out/name).open(encoding='utf-8',newline='') as f: return list(csv.DictReader(f,delimiter=';'))
    def test_preparacao(self):
        self.file('unidades.csv','id_unidade;nome;sigla;sigla_academica\n1;Departamento Exemplo;DEP;DEP\n')
        self.file('docentes.csv','siape;nome;formacao;tipo_jornada_trabalho;lotacao\n123;Docente Exemplo;Doutorado;DE;Departamento Exemplo\n')
        for year in range(2020,2027):self.file(f'turmas_{year}.csv',f'ano;periodo\n{year};1\n{year};1\n{year};2\n')
        with patch.object(prep,'RAW',self.raw),patch.object(prep,'OUT',self.out):prep.prepare()
        self.assertEqual(len(self.read('ufs_semestre.csv')),14)
        self.assertEqual(self.read('ufs_professor.csv')[0]['matricula'],'123')
        self.assertEqual(self.read('ufs_departamento.csv')[0]['codigo'],'1')
    def test_siape_mascarado(self):
        a=prep.professor_key('183****','Docente A')
        b=prep.professor_key('183****','Docente B')
        self.assertNotEqual(a,b)
        self.assertEqual(a,prep.professor_key('183****','  DOCENTE   A '))
        self.assertTrue(a.startswith('MASK:183****:'))
    def test_conflito_chave(self):
        with patch.object(prep,'OUT',self.out):
            with self.assertRaises(ValueError):prep.write('x.csv',['id','nome'],[{'id':'1','nome':'A'},{'id':'1','nome':'B'}],['id'])
    def test_cabecalho_invalido(self):
        self.file('x.csv','id;nome\n1;A\n')
        with self.assertRaises(ValueError):list(prep.rows(self.raw/'x.csv',['siape']))
    def test_mongo_adaptador(self):
        class Collection:
            def __init__(self,items):self.items=items
            def find(self,*a,**k):return self.items
        class DB(dict):
            def list_collection_names(self):return list(self)
        db=DB(departamento=Collection([dict(cod_depto='DCOMP',nome='Computação')]),professor=Collection([dict(mat_professor='P100',cpf=123,tipo_jornada_trabalho='DE',formacao='Doutorado',departamento='DCOMP')]),usuario=Collection([dict(cpf='000123',nome='Professor Exemplo')]),semestre=Collection([dict(ano=2026,semestre=2)]))
        cfg=json.loads((BASE/'mongo_mapeamento.example.json').read_text())['collections']
        with patch.object(prep,'OUT',self.out),patch.object(mongo,'OUT',self.out):mongo.export(db,cfg)
        self.assertEqual(self.read('mongo_professor.csv')[0]['nome'],'Professor Exemplo')
        self.assertEqual(self.read('mongo_semestre.csv')[0]['periodo'],'2')
    def test_estrutura_hop(self):
        files=list((BASE/'pipelines').glob('0[1-4]_*.hpl'));self.assertEqual(len(files),12)
        for f in files:
            root=ET.parse(f).getroot();self.assertEqual(root.tag,'pipeline');self.assertEqual(root.findtext('info/name'),f.stem)
            t=root.findall('transform');self.assertEqual(len(t),2);self.assertIn(t[0].findtext('type'),['CSVInput','TableInput']);self.assertEqual(t[1].findtext('type'),'InsertUpdate')
            keys=[k.findtext('name') for k in t[1].findall('lookup/key')];vals=[k.findtext('name') for k in t[1].findall('lookup/value')]
            self.assertTrue(set(keys)<=set(vals));self.assertEqual(t[1].findtext('connection'),'DW_AWS')
            if t[0].findtext('type')=='CSVInput':self.assertEqual([x.findtext('name') for x in t[0].findall('fields/field')],vals)
if __name__=='__main__':unittest.main()

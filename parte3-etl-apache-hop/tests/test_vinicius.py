import csv, tempfile, unittest, sys, xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
BASE = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(BASE))
import preparar_csv as base
import preparar_disciplina_fato as pdf
import exportar_mongo_disciplina_fato as mexp


class TestVinicius(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.raw = Path(self.tmp.name) / 'brutos'; self.raw.mkdir()
        self.out = Path(self.tmp.name) / 'preparados'; self.out.mkdir()

    def file(self, name, text): (self.raw / name).write_text(text, encoding='utf-8')

    def read(self, name):
        with (self.out / name).open(encoding='utf-8', newline='') as f: return list(csv.DictReader(f, delimiter=';'))

    def test_metricas_mongo(self):
        self.assertEqual(mexp.metricas([10, 4.5, 0]), dict(matriculados='3', media_notas='4.8333', aprovados='1', reprovados='2'))
        sem_notas = mexp.metricas([None, None])
        self.assertEqual((sem_notas['matriculados'], sem_notas['media_notas'], sem_notas['aprovados'], sem_notas['reprovados']), ('2', '', '', ''))
        self.assertEqual(mexp.metricas([8, None])['aprovados'], '1')  # aluno sem nota não vira reprovado
        self.assertEqual(mexp.metricas([5.0])['aprovados'], '1')      # nota 5 aprova

    def test_exportar_mongo(self):
        class C:
            def __init__(s, items): s.items = items
            def find(s, *a, **k): return s.items
        class DB(dict):
            def list_collection_names(s): return list(s)
        db = DB(disciplina=C([dict(cod_disc='X1', nome='Teste', creditos=4, depto_responsavel='DMA', pre_req=None)]),
                turma=C([dict(id_turma=1, cod_disc='X1', numero=1, ano=2017, semestre=2), dict(id_turma=2, cod_disc='X1', numero=2, ano=2017, semestre=2)]),
                leciona=C([dict(id_turma=1, mat_professor='P100')]),
                cursa=C([dict(mat_estudante='E1', id_turma=1, nota=10.0), dict(mat_estudante='E2', id_turma=1, nota=2.0)]))
        with patch.object(base, 'OUT', self.out), patch.object(mexp, 'OUT', self.out): mexp.export(db)
        t = {r['id_turma']: r for r in self.read('mongo_turma.csv')}
        self.assertEqual((t['1']['matriculados'], t['1']['media_notas'], t['1']['aprovados'], t['1']['reprovados']), ('2', '6.0000', '1', '1'))
        self.assertEqual((t['2']['matriculados'], t['2']['media_notas'], t['2']['aprovados']), ('0', '', ''))
        self.assertEqual(self.read('mongo_leciona.csv')[0]['matricula'], 'P100')

    def prepara_ufs(self, componentes, turmas_ano, docentes=None):
        self.file('componentes.csv', componentes)
        for ano in range(2020, 2027): self.file(f'turmas_{ano}.csv', turmas_ano(ano))
        if docentes is not None:
            (self.out / 'ufs_professor.csv').write_text(docentes, encoding='utf-8')
        with patch.object(base, 'OUT', self.out): pdf.preparar(self.raw, self.out)

    def test_ufs_preparacao(self):
        self.prepara_ufs('id_componente;codigo;nome;cr_total;id_unidade\n1;A1;Alg;4;10\n',
            lambda a: f'id_turma;codigo_componente;codigo_turma;ano;periodo;matriculados;siape;nome_docente;nivel\n'
                      f'{a}1;A1;01;{a};1;20;;Ana;GRADUAÇÃO\n{a}2;A1;02;{a};1;;;Ana;PÓS-GRADUAÇÃO\n{a}3;ZZ;01;{a};1;5;;Ana;GRADUAÇÃO\n',
            'fonte;matricula;nome;jornada;formacao;lotacao\nUFS;111;Ana;DE;Doutorado;X\n')
        t = self.read('ufs_turma.csv')
        self.assertEqual(len(t), 7)  # só a turma de graduação com disciplina válida, uma por ano
        self.assertEqual(t[0]['media_notas'], ''); self.assertEqual(t[0]['aprovados'], '')  # ausente = vazio, nunca 0
        self.assertEqual({r['matricula'] for r in self.read('ufs_leciona.csv')}, {'111'})   # casou pelo nome único
        self.assertEqual(self.read('ufs_professor_extra.csv'), [])

    def test_ufs_docente_novo_e_sem_docente(self):
        self.prepara_ufs('codigo;nome;cr_total;id_unidade\nA1;Alg;4;10\n',
            lambda a: f'codigo_componente;codigo_turma;ano;periodo;siape;nome_docente\nA1;01;{a};1;;Bia\nA1;02;{a};1;;\n')
        ids = {r['matricula'] for r in self.read('ufs_leciona.csv')}
        self.assertIn('DESCONHECIDO', ids); self.assertEqual(len(ids), 2)  # Bia (chave técnica) e o membro DESCONHECIDO
        self.assertEqual(len(self.read('ufs_professor_extra.csv')), 2)


    def test_ufs_formato_real(self):
        """Cabeçalhos e formato reais (vírgula, aspas, docentes juntos, nível só em componentes)."""
        comp = ('id_componente,nivel,tipo_componente,codigo,nome,departamento,cr_total\n'
                '"1","G","DISCIPLINA","DAA0001","DISPENSA","CAA","0"\n'
                '"2","S","DISCIPLINA","PPIZ0001","SEMINÁRIOS","PPIZ","2"\n')
        cab = 'componente_curricular,codigo_componente,codigo_turma,campus_turma,ano,periodo,docentes,matriculados\n'
        def turmas(a):
            return (cab + f'"X","DAA0001","TURMA 01","NÃO INFORMADO","{a}","1","Ana Souza (40h), Bia Lima","3"\n'
                    f'"X","PPIZ0001","TURMA 01","NÃO INFORMADO","{a}","1","Ana Souza","4"\n'
                    f'"X","DAA0001","TURMA 02","NÃO INFORMADO","{a}","1","","")\n'.replace('"")', '"0"'))
        self.prepara_ufs(comp, turmas, 'fonte;matricula;nome;jornada;formacao;lotacao\nUFS;111;ANA SOUZA;DE;Doutorado;X\n')
        self.assertEqual([r['codigo'] for r in self.read('ufs_disciplina.csv')], ['DAA0001'])  # só graduação
        tur = self.read('ufs_turma.csv')
        self.assertEqual(len(tur), 14)  # 2 turmas de graduação por ano; a de pós ficou de fora
        self.assertTrue(all(r['media_notas'] == '' and r['aprovados'] == '' for r in tur))
        lec = {(r['id_turma'], r['matricula']) for r in self.read('ufs_leciona.csv')}
        id1 = next(r['id_turma'] for r in tur if r['codigo_turma'] == 'TURMA 01' and r['ano'] == '2020')
        self.assertIn((id1, '111'), lec)                 # Ana casou com docentes.csv pelo nome (sem acento/caixa)
        self.assertEqual(len({m for i, m in lec if i == id1}), 2)  # turma com dois docentes
        self.assertEqual(len(self.read('ufs_professor_extra.csv')), 2)  # Bia (nova) e DESCONHECIDO

    def test_lista_docentes(self):
        self.assertEqual(pdf.lista_docentes('A B (40h), C D; E F'), ['A B', 'C D', 'E F'])
        self.assertEqual(pdf.lista_docentes(''), [])

    def test_ufs_cabecalho_ausente(self):
        with self.assertRaises(ValueError) as e:
            self.prepara_ufs('x;y\n1;2\n', lambda a: 'ano;periodo\n2020;1\n')
        self.assertIn('ufs_colunas.json', str(e.exception))

    def test_estrutura_hop(self):
        files = sorted((BASE / 'pipelines').glob('0[56]_*.hpl')); self.assertEqual(len(files), 12)
        for f in files:
            root = ET.parse(f).getroot(); self.assertEqual(root.findtext('info/name'), f.stem)
            t = root.findall('transform'); self.assertEqual(len(t), 2); self.assertEqual(t[1].findtext('type'), 'InsertUpdate')
            keys = [k.findtext('name') for k in t[1].findall('lookup/key')]; vals = [k.findtext('name') for k in t[1].findall('lookup/value')]
            self.assertTrue(set(keys) <= set(vals)); self.assertEqual(t[1].findtext('connection'), 'DW_AWS')
            if t[0].findtext('type') == 'CSVInput': self.assertEqual([x.findtext('name') for x in t[0].findall('fields/field')], vals)


if __name__ == '__main__': unittest.main()

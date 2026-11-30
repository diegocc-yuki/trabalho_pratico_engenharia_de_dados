"""Testes de integração locais da lógica SQL (SQLite substitui somente o motor de testes).

A entrega real continua usando PostgreSQL na AWS. Não toca o servidor remoto.
"""
import unittest
from sqlalchemy import (
    Column, ForeignKey, ForeignKeyConstraint, Integer, MetaData, Numeric, String,
    Table, create_engine, event,
)
from sqlalchemy.exc import IntegrityError

from database import Repositorio


class TesteCRUD(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite+pysqlite:///:memory:")
        @event.listens_for(self.engine, "connect")
        def ativar_fks(conexao, _):
            conexao.execute("PRAGMA foreign_keys=ON")
        meta = MetaData()
        Table("usuario", meta,
              Column("cpf", Numeric(13, 0), primary_key=True),
              Column("nome", String(100), nullable=False),
              Column("login", String(45), unique=True))
        Table("professor", meta,
              Column("mat_professor", String(7), primary_key=True),
              Column("cpf", Numeric(13, 0), ForeignKey("usuario.cpf", ondelete="SET NULL"), unique=True),
              Column("departamento", String(5)))
        Table("turma", meta,
              Column("id_turma", Integer, primary_key=True, autoincrement=True),
              Column("cod_disc", String(8), nullable=False),
              Column("numero", Integer))
        Table("leciona", meta,
              Column("id_turma", Integer, ForeignKey("turma.id_turma", ondelete="CASCADE"), primary_key=True),
              Column("mat_professor", String(7), ForeignKey("professor.mat_professor", ondelete="CASCADE"), primary_key=True))
        meta.create_all(self.engine)
        self.repo = Repositorio(self.engine, schema=None)

    def tearDown(self):
        self.engine.dispose()

    def _base(self):
        self.repo.inserir("usuario", {"cpf": 12345678901, "nome": "Professor Teste", "login": "teste"})
        self.repo.inserir("professor", {"mat_professor": "P999", "cpf": 12345678901})
        self.repo.inserir("professor", {"mat_professor": "P998", "cpf": None})
        self.repo.inserir("turma", {"id_turma": 501, "cod_disc": "COMP0001", "numero": 1})
        self.repo.inserir("turma", {"id_turma": 502, "cod_disc": "COMP0002", "numero": 1})

    def test_usuario_criar_ler_atualizar_apagar(self):
        chave = self.repo.inserir("usuario", {"cpf": 12345678901, "nome": "Teste", "login": "u1"})
        self.assertEqual(str(chave["cpf"]), "12345678901")
        self.assertEqual(self.repo.contar("usuario"), 1)
        self.assertEqual(len(self.repo.listar("usuario", "Teste")), 1)
        self.assertEqual(self.repo.atualizar("usuario", chave, {"nome": "Teste Alterado"}), 1)
        self.assertEqual(self.repo.listar("usuario")[0]["nome"], "Teste Alterado")
        self.assertEqual(self.repo.excluir("usuario", chave), 1)
        self.assertEqual(self.repo.contar("usuario"), 0)

    def test_professor_crud_e_referencias(self):
        self.repo.inserir("usuario", {"cpf": 12345678901, "nome": "Referência"})
        chave = self.repo.inserir("professor", {"mat_professor": "P999", "cpf": 12345678901})
        self.assertEqual(self.repo.atualizar("professor", chave, {"departamento": "DCOMP"}), 1)
        self.assertEqual(self.repo.listar("professor")[0]["departamento"], "DCOMP")
        self.assertEqual(self.repo.excluir("professor", chave), 1)

    def test_leciona_chave_composta_permite_update(self):
        self._base()
        pk = self.repo.inserir("leciona", {"id_turma": 501, "mat_professor": "P999"})
        self.assertEqual(set(pk), {"id_turma", "mat_professor"})
        self.assertEqual(self.repo.atualizar("leciona", pk, {"id_turma": 502, "mat_professor": "P998"}), 1)
        linhas = self.repo.listar("leciona")
        self.assertEqual((linhas[0]["id_turma"], linhas[0]["mat_professor"]), (502, "P998"))
        self.assertEqual(self.repo.excluir("leciona", {"id_turma": 502, "mat_professor": "P998"}), 1)

    def test_turma_crud(self):
        pk = self.repo.inserir("turma", {"cod_disc": "COMP0001", "numero": 1})
        self.assertTrue(pk["id_turma"] > 0)
        self.assertEqual(self.repo.atualizar("turma", pk, {"numero": 2}), 1)
        self.assertEqual(self.repo.listar("turma")[0]["numero"], 2)
        self.assertEqual(self.repo.excluir("turma", pk), 1)

    def test_falha_nao_persiste_registro_invalido(self):
        self._base()
        with self.assertRaises(IntegrityError):
            self.repo.inserir("usuario", {"cpf": 12345678901, "nome": "Duplicado"})
        self.assertEqual(self.repo.contar("usuario"), 1)
        with self.assertRaises(IntegrityError):
            self.repo.inserir("leciona", {"id_turma": 999, "mat_professor": "P999"})
        self.assertEqual(self.repo.contar("leciona"), 0)

    def test_nao_permite_editar_pk_de_outras_tabelas(self):
        self.repo.inserir("usuario", {"cpf": 12345678901, "nome": "Teste"})
        with self.assertRaises(ValueError):
            self.repo.atualizar("usuario", {"cpf": 12345678901}, {"cpf": 22222222222})


if __name__ == "__main__":
    unittest.main()

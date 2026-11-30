"""Camada de acesso aos dados para o CRUD relacional da universidade.

SQLAlchemy Core trabalha com parâmetros vinculados e tabelas refletidas do banco.
NÃO cria, remove ou altera o esquema na inicialização.
"""
from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import MetaData, Table, and_, cast, create_engine, delete, func, insert, inspect, or_, select, update
from sqlalchemy.engine import Engine, URL
from sqlalchemy.sql.sqltypes import String

load_dotenv()

TABELAS_CRUD = ("usuario", "professor", "leciona", "turma")
SCHEMA_PADRAO = "universidade"


def criar_engine() -> Engine:
    """Lê os segredos do ambiente, sem colocar credenciais no repositório."""
    obrigatorias = ["PGHOST", "PGDATABASE", "PGUSER", "PGPASSWORD"]
    ausentes = [n for n in obrigatorias if not os.getenv(n)]
    if ausentes:
        raise RuntimeError("Configuração incompleta no .env: " + ", ".join(ausentes))
    url = URL.create(
        "postgresql+psycopg2",
        username=os.environ["PGUSER"],
        password=os.environ["PGPASSWORD"],
        host=os.environ["PGHOST"],
        port=int(os.getenv("PGPORT", "5432")),
        database=os.environ["PGDATABASE"],
        query={"sslmode": os.getenv("PGSSLMODE", "require")},
    )
    return create_engine(url, pool_pre_ping=True, pool_recycle=1200, connect_args={"connect_timeout": 8})


class Repositorio:
    def __init__(self, engine: Engine, schema: str | None = SCHEMA_PADRAO):
        self.engine = engine
        self.schema = schema
        self._metadata = MetaData()
        self._tabelas: dict[str, Table] = {}

    def tabela(self, nome: str) -> Table:
        if nome not in TABELAS_CRUD:
            raise ValueError(f"Tabela não autorizada para CRUD: {nome}")
        if nome not in self._tabelas:
            self._tabelas[nome] = Table(nome, self._metadata, schema=self.schema, autoload_with=self.engine)
        return self._tabelas[nome]

    @staticmethod
    def _pk(tabela: Table) -> list[str]:
        return [col.name for col in tabela.primary_key.columns]

    def chaves(self, nome: str) -> list[str]:
        return self._pk(self.tabela(nome))

    def _filtro_pk(self, tabela: Table, chave: dict[str, Any]):
        nomes = self._pk(tabela)
        if set(chave) != set(nomes):
            raise ValueError("A identificação do registro deve conter exatamente as colunas da chave primária")
        return and_(*(tabela.c[n] == chave[n] for n in nomes))

    def listar(self, nome: str, busca: str = "", limite: int = 200, deslocamento: int = 0) -> list[dict]:
        tabela = self.tabela(nome)
        consulta = select(tabela)
        busca = busca.strip()
        if busca:
            campos = {
                "usuario": ("cpf", "nome", "login"),
                "professor": ("mat_professor", "cpf", "departamento"),
                "leciona": ("id_turma", "mat_professor"),
                "turma": ("id_turma", "cod_disc", "ano", "numero"),
            }[nome]
            termo = busca.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            consulta = consulta.where(or_(*(cast(tabela.c[col], String).ilike(f"%{termo}%", escape="\\") for col in campos if col in tabela.c)))
        consulta = consulta.order_by(*(tabela.c[n] for n in self._pk(tabela))).limit(limite).offset(deslocamento)
        with self.engine.connect() as conexao:
            return [dict(registro) for registro in conexao.execute(consulta).mappings().all()]

    def contar(self, nome: str) -> int:
        tabela = self.tabela(nome)
        with self.engine.connect() as conexao:
            return int(conexao.scalar(select(func.count()).select_from(tabela)) or 0)

    def inserir(self, nome: str, valores: dict[str, Any]) -> dict:
        tabela = self.tabela(nome)
        if not valores:
            raise ValueError("É necessário fornecer campos para o cadastro")
        if set(valores) - set(tabela.c.keys()):
            raise ValueError("O cadastro contém campos que não existem na tabela")
        comando = insert(tabela).values(**valores).returning(*tabela.primary_key.columns)
        with self.engine.begin() as conexao:
            return dict(conexao.execute(comando).mappings().one())

    def atualizar(self, nome: str, chave: dict[str, Any], valores: dict[str, Any]) -> int:
        tabela = self.tabela(nome)
        if not valores:
            raise ValueError("Não existem campos editáveis para atualizar")
        if nome != "leciona" and (set(valores) & set(self._pk(tabela))):
            raise ValueError("Alteração de chave primária está bloqueada por segurança")
        if set(valores) - set(tabela.c.keys()):
            raise ValueError("A atualização contém campos desconhecidos")
        comando = update(tabela).where(self._filtro_pk(tabela, chave)).values(**valores)
        with self.engine.begin() as conexao:
            return int(conexao.execute(comando).rowcount)

    def excluir(self, nome: str, chave: dict[str, Any]) -> int:
        tabela = self.tabela(nome)
        comando = delete(tabela).where(self._filtro_pk(tabela, chave))
        with self.engine.begin() as conexao:
            return int(conexao.execute(comando).rowcount)

    def opcoes(self, tabela_nome: str, campo_chave: str, campo_rotulo: str) -> list[tuple[Any, str]]:
        """Busca opções para FKs; somente tabelas e colunas fixas no código."""
        permitido = {
            ("usuario", "cpf", "nome"),
            ("departamento", "cod_depto", "nome"),
            ("professor", "mat_professor", "mat_professor"),
            ("disciplina", "cod_disc", "nome"),
            ("turma", "id_turma", "cod_disc"),
        }
        if (tabela_nome, campo_chave, campo_rotulo) not in permitido:
            raise ValueError("Consulta de referência não autorizada")
        ref = Table(tabela_nome, self._metadata, schema=self.schema, autoload_with=self.engine, extend_existing=True)
        stmt = select(ref.c[campo_chave], ref.c[campo_rotulo]).order_by(ref.c[campo_chave]).limit(5000)
        with self.engine.connect() as conexao:
            return [(linha[0], f"{linha[0]} — {linha[1]}") for linha in conexao.execute(stmt).all()]

    def semestres(self) -> list[tuple[int, int]]:
        ref = Table("semestre", self._metadata, schema=self.schema, autoload_with=self.engine, extend_existing=True)
        nome_periodo = "semestre" if "semestre" in ref.c else "periodo"
        stmt = select(ref.c.ano, ref.c[nome_periodo]).order_by(ref.c.ano.desc(), ref.c[nome_periodo].desc())
        with self.engine.connect() as conexao:
            return [(int(r[0]), int(r[1])) for r in conexao.execute(stmt).all()]

    def status_esquema(self) -> dict:
        inspetor = inspect(self.engine)
        existentes = inspetor.get_table_names(schema=self.schema)
        esperadas = tuple(n for n in TABELAS_CRUD if n in existentes)
        return {"tabelas_encontradas": existentes, "tabelas_crud": esperadas,
                "tabelas_faltantes": sorted(set(TABELAS_CRUD) - set(existentes))}

    def estado_sequencia_turma(self) -> dict:
        """Diagnóstico SEM modificar a sequência original do dump."""
        from sqlalchemy import text
        if self.schema != "universidade":
            return {"disponivel": False}
        with self.engine.connect() as c:
            try:
                res = c.execute(text("SELECT (SELECT COALESCE(MAX(id_turma), 0) FROM universidade.turma) AS maior_id, last_value, is_called FROM universidade.seq_turma")).mappings().one()
                retorno = dict(res)
                retorno["disponivel"] = True
                proximo = retorno["last_value"] + (1 if retorno["is_called"] else 0)
                retorno["precisa_ajuste"] = proximo <= retorno["maior_id"]
                return retorno
            except Exception:
                return {"disponivel": False}

    def sincronizar_sequencia_turma(self) -> None:
        """Ação de manutenção EXPLÍCITA: deve ser acionada por botão confirmado."""
        from sqlalchemy import text
        if self.schema != "universidade":
            raise RuntimeError("A manutenção só está disponível no esquema universidade")
        with self.engine.begin() as c:
            c.execute(text("""
                SELECT setval('universidade.seq_turma'::regclass,
                    GREATEST(
                        COALESCE((SELECT MAX(id_turma) FROM universidade.turma), 1),
                        (SELECT last_value FROM universidade.seq_turma), 1
                    ),
                    EXISTS (SELECT 1 FROM universidade.turma))
            """))


def mensagem_erro(exc: Exception) -> str:
    """Mensagens curtas, sem exibir a DSN ou a senha do banco."""
    original = getattr(exc, "orig", exc)
    codigo = getattr(original, "pgcode", None)
    mapa = {
        "23505": "Registro duplicado: já existe uma linha com essa chave ou valor único.",
        "23503": "Chave estrangeira inválida ou registro vinculado a outras tabelas.",
        "23502": "Um campo obrigatório ficou vazio (restrição NOT NULL).",
        "23514": "Valor rejeitado por uma restrição CHECK do banco.",
        "22P02": "Valor inválido para o tipo da coluna.",
        "22001": "Texto maior que o limite permitido na coluna.",
        "42501": "O usuário do banco não possui permissão para essa operação.",
    }
    if isinstance(exc, (ValueError, RuntimeError)):
        return str(exc)
    return mapa.get(codigo, "Operação não concluída; verifique conexão, dados e restrições do PostgreSQL (veja o terminal para detalhes).")

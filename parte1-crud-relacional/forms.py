"""Formulários específicos das quatro tabelas exigidas na Parte 1.

A interface lê opções de referências diretamente do PostgreSQL.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
import re
from typing import Any

import streamlit as st
from database import Repositorio


def _texto(value: Any) -> str:
    return "" if value is None else str(value)


def _data(value: Any) -> str:
    return value.isoformat() if isinstance(value, date) else _texto(value)


def _vetor(value: Any) -> str:
    return ", ".join(map(str, value)) if value else ""


def _separar(value: str) -> list[str] | None:
    retorno = [x.strip() for x in value.split(",") if x.strip()]
    return retorno or None


def _inteiro(value: str, campo: str, obrigatorio: bool = False) -> int | None:
    value = value.strip()
    if not value:
        if obrigatorio:
            raise ValueError(f"Informe {campo}.")
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{campo} deve ser um número inteiro.") from exc


def _decimal(value: str, campo: str, obrigatorio: bool = False) -> Decimal | None:
    value = value.strip()
    if not value:
        if obrigatorio:
            raise ValueError(f"Informe {campo}.")
        return None
    try:
        return Decimal(value.replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError(f"{campo} deve ser um número válido.") from exc


def _cpf(value: str, obrigatorio: bool = True) -> Decimal | None:
    value = value.strip()
    if not value and not obrigatorio:
        return None
    if not re.fullmatch(r"\d{1,13}", value):
        raise ValueError("CPF deve conter de 1 a 13 dígitos, conforme domínio NUMERIC(13) do roteiro.")
    return Decimal(value)


def _data_iso(value: str, campo: str) -> date | None:
    value = value.strip()
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{campo} deve estar em AAAA-MM-DD.") from exc


def _escolha(rotulo: str, opcoes: list[tuple[Any, str]], atual: Any, chave: str,
             aceitar_nulo: bool = True) -> Any:
    elementos = [(None, "Não informado / sem vínculo")] if aceitar_nulo else []
    elementos.extend(opcoes)
    if not elementos:
        st.warning(f"Não há registros de referência para {rotulo}. Cadastre primeiro os dados dependentes.")
        return None
    indice = next((i for i, (valor, _) in enumerate(elementos) if str(valor) == str(atual)), 0)
    selecionado = st.selectbox(rotulo, options=range(len(elementos)), index=indice,
                              format_func=lambda i: elementos[i][1], key=chave)
    return elementos[selecionado][0]


def usuario(dados: dict, modo: str, token: str) -> dict:
    st.caption("Atenção: a coluna senha do esquema de aula possui VARCHAR(32). Use apenas senhas fictícias nesta atividade.")
    cpf = st.text_input("CPF (somente dígitos) *", value=_texto(dados.get("cpf")),
                        disabled=modo == "editar", key=f"{token}-cpf")
    nome = st.text_input("Nome *", value=_texto(dados.get("nome")), key=f"{token}-nome")
    nascimento = st.text_input("Nascimento (AAAA-MM-DD)", value=_data(dados.get("data_nascimento")),
                                key=f"{token}-data")
    email = st.text_area("E-mails (separados por vírgula)", value=_vetor(dados.get("email")),
                         height=65, key=f"{token}-email")
    telefone = st.text_area("Telefones (separados por vírgula)", value=_vetor(dados.get("telefone")),
                            height=65, key=f"{token}-telefone")
    login = st.text_input("Login (único)", value=_texto(dados.get("login")), key=f"{token}-login")
    senha = st.text_input("Senha fictícia" + (" (em branco = manter)" if modo == "editar" else ""),
                          type="password", value="", max_chars=32, key=f"{token}-senha")
    if not nome.strip():
        st.info("O campo Nome é obrigatório.")
    saida = {
        "nome": nome.strip(), "data_nascimento": _data_iso(nascimento, "Nascimento"),
        "email": _separar(email), "telefone": _separar(telefone),
        "login": login.strip() or None,
    }
    if modo == "criar":
        saida["cpf"] = _cpf(cpf, obrigatorio=False)
    if senha.strip():
        saida["senha"] = senha
    elif modo == "criar":
        saida["senha"] = None
    return saida


def professor(repo: Repositorio, dados: dict, modo: str, token: str) -> dict:
    mat = st.text_input("Matrícula do professor *", value=_texto(dados.get("mat_professor")),
                        max_chars=7, disabled=modo == "editar", key=f"{token}-mat")
    cpf = _escolha("Usuário vinculado (CPF)", repo.opcoes("usuario", "cpf", "nome"),
                   dados.get("cpf"), f"{token}-cpf")
    depto = _escolha("Departamento", repo.opcoes("departamento", "cod_depto", "nome"),
                     dados.get("departamento"), f"{token}-depto")
    formacoes = [None, "Graduação", "Especialização", "Mestrado", "Doutorado"]
    jornada = [None, "20h", "40h", "DE"]
    formacao = st.selectbox("Formação", formacoes,
                            index=formacoes.index(dados.get("formacao")) if dados.get("formacao") in formacoes else 0,
                            format_func=lambda v: v or "Não informado", key=f"{token}-formacao")
    admissao = st.text_input("Data de admissão (AAAA-MM-DD)", value=_data(dados.get("data_admissao")),
                             key=f"{token}-admissao")
    tipo_jornada = st.selectbox("Jornada de trabalho", jornada,
                                index=jornada.index(dados.get("tipo_jornada_trabalho")) if dados.get("tipo_jornada_trabalho") in jornada else 0,
                                format_func=lambda v: v or "Não informado", key=f"{token}-jornada")
    salario = st.text_input("Salário (opcional, use ponto decimal)", value=_texto(dados.get("salario")),
                            key=f"{token}-salario")
    saida = {"cpf": cpf, "departamento": depto, "formacao": formacao,
             "data_admissao": _data_iso(admissao, "Data de admissão"),
             "tipo_jornada_trabalho": tipo_jornada,
             "salario": float(_decimal(salario, "Salário")) if salario.strip() else None}
    if modo == "criar":
        saida["mat_professor"] = mat.strip()
    return saida


def leciona(repo: Repositorio, dados: dict, modo: str, token: str) -> dict:
    st.info("Em 'leciona', a chave primária é composta por (id_turma, mat_professor). Editar troca a associação.")
    turma = _escolha("Turma *", repo.opcoes("turma", "id_turma", "cod_disc"),
                     dados.get("id_turma"), f"{token}-turma", aceitar_nulo=False)
    prof = _escolha("Professor *", repo.opcoes("professor", "mat_professor", "mat_professor"),
                    dados.get("mat_professor"), f"{token}-prof", aceitar_nulo=False)
    return {"id_turma": int(turma), "mat_professor": str(prof)}


def turma(repo: Repositorio, dados: dict, modo: str, token: str) -> dict:
    tab = repo.tabela("turma")
    periodo_col = "semestre" if "semestre" in tab.c else "periodo"
    if modo == "criar":
        st.caption("O ID da turma é gerado por universidade.seq_turma. Confira a sequência na aba Verificação antes do primeiro cadastro.")
    else:
        st.text_input("ID da turma (não editável)", value=_texto(dados.get("id_turma")), disabled=True, key=f"{token}-id")
    disciplina = _escolha("Disciplina *", repo.opcoes("disciplina", "cod_disc", "nome"),
                          dados.get("cod_disc"), f"{token}-disciplina", aceitar_nulo=False)
    numero = st.text_input("Número da turma", value=_texto(dados.get("numero")), key=f"{token}-numero")
    periodos = repo.semestres()
    periodo_atual = (dados.get("ano"), dados.get(periodo_col))
    opciones = [(None, "Não informado")] + [(p, f"{p[0]}.{p[1]}") for p in periodos]
    idx = next((i for i,(p,_) in enumerate(opciones) if p == periodo_atual), 0)
    sel = st.selectbox("Ano e semestre (par existente)", range(len(opciones)), index=idx,
                        format_func=lambda n: opciones[n][1], key=f"{token}-semestre")
    periodo = opciones[sel][0]
    saida = {"cod_disc": disciplina, "numero": _inteiro(numero,"Número da turma"),
             "ano": periodo[0] if periodo else None,
             periodo_col: periodo[1] if periodo else None}
    return saida


def formulario(repo: Repositorio, nome: str, modo: str, registro: dict | None = None, token: str = "") -> dict:
    registro = registro or {}
    if nome == "usuario":
        return usuario(registro, modo, token)
    if nome == "professor":
        return professor(repo, registro, modo, token)
    if nome == "leciona":
        return leciona(repo, registro, modo, token)
    if nome == "turma":
        return turma(repo, registro, modo, token)
    raise ValueError("Formulário não implementado para esta tabela")


def validar_registro(nome: str, valores: dict, modo: str) -> None:
    """Validação somente após clicar no botão de enviar."""
    if nome == "usuario":
        if modo == "criar" and valores.get("cpf") is None:
            raise ValueError("Informe o CPF do usuário.")
        if not valores.get("nome"):
            raise ValueError("O nome é obrigatório.")
    elif nome == "professor":
        if modo == "criar" and not valores.get("mat_professor"):
            raise ValueError("Informe a matrícula do professor.")
    elif nome == "leciona":
        if valores.get("id_turma") is None or not valores.get("mat_professor"):
            raise ValueError("Selecione turma e professor para esta associação.")
    elif nome == "turma":
        if not valores.get("cod_disc"):
            raise ValueError("Selecione uma disciplina existente.")

"""Interface Streamlit — Trabalho Prático de Engenharia de Dados, Parte 1.

Iniciar com: streamlit run app.py
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
import logging
import os

import streamlit as st

from database import Repositorio, TABELAS_CRUD, criar_engine, mensagem_erro
from forms import formulario, validar_registro

st.set_page_config(page_title="CRUD Universidade | Engenharia de Dados", page_icon="🎓", layout="wide")

ROTULOS = {
    "usuario": "Usuários",
    "professor": "Professores",
    "leciona": "Leciona (turma × professor)",
    "turma": "Turmas",
}

AVISOS_EXCLUSAO = {
    "usuario": "Ao excluir um usuário, os vínculos por CPF podem ficar nulos em professor/estudante, conforme as FKs do script. Não remove automaticamente todos esses registros.",
    "professor": "A exclusão de um professor pode excluir associações de leciona e alterar vínculos de chefia/orientação (conforme ON DELETE das FKs).",
    "leciona": "A exclusão apaga somente a associação selecionada entre turma e professor.",
    "turma": "ATENÇÃO: excluir uma turma pode remover automaticamente associações em leciona e cursa. Os relacionamentos não são apagados apenas desta tela.",
}

@st.cache_resource(show_spinner="Conectando ao PostgreSQL...")
def banco() -> Repositorio:
    return Repositorio(criar_engine())


def _visivel(valor):
    if valor is None:
        return ""
    if isinstance(valor, (date, datetime)):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return str(valor)
    if isinstance(valor, (list, tuple)):
        return ", ".join(map(str, valor))
    return valor


def _rotulo_linha(linha: dict, pk: list[str]) -> str:
    ident = " • ".join(f"{n}: {_visivel(linha[n])}" for n in pk)
    nome = linha.get("nome") or linha.get("cod_disc")
    return ident + (f" — {nome}" if nome else "")


def _flash(msg: str):
    st.session_state["mensagem_sucesso"] = msg
    st.rerun()


st.title("🎓 CRUD da Universidade")
st.caption("Engenharia de Dados · Parte 1 · PostgreSQL na AWS · Professor André Britto")
st.write("Aplicação demonstrativa para as tabelas `usuario`, `professor`, `leciona` e `turma`. O esquema completo deve existir previamente no PostgreSQL.")

try:
    repo = banco()
    info = repo.status_esquema()
    if info["tabelas_faltantes"]:
        st.error("Tabelas do CRUD não encontradas no esquema universidade: " + ", ".join(info["tabelas_faltantes"]))
        st.stop()
except Exception as exc:
    logging.exception("Falha ao conectar/identificar o esquema PostgreSQL")
    st.error("Não foi possível conectar ao PostgreSQL. " + mensagem_erro(exc))
    st.info("Confira as variáveis do arquivo .env, o estado da instância RDS, o security group e se o esquema `universidade` foi criado.")
    st.stop()

if st.session_state.get("mensagem_sucesso"):
    st.success(st.session_state.pop("mensagem_sucesso"))

with st.sidebar:
    st.header("Navegação")
    tabela_nome = st.radio("Tabela", options=TABELAS_CRUD, format_func=lambda t: ROTULOS[t])
    st.divider()
    st.caption("Conexão ativa com PostgreSQL (AWS RDS ou PostgreSQL compatível).")
    for nome in TABELAS_CRUD:
        try:
            st.metric(ROTULOS[nome], repo.contar(nome))
        except Exception:
            st.caption(f"{ROTULOS[nome]}: indisponível")
    st.caption("Os campos de senha não são exibidos em consultas. Use apenas dados fictícios no ambiente de aula.")

st.subheader(ROTULOS[tabela_nome])
abas = st.tabs(["Consultar", "Cadastrar", "Editar", "Excluir", "Verificação do banco"])

with abas[0]:
    pesquisa = st.text_input("Pesquisar por nome, código ou identificador", key=f"pesquisa-{tabela_nome}")
    limite = st.selectbox("Máximo de registros por página", [50, 100, 200, 500], index=2, key=f"limit-{tabela_nome}")
    try:
        linhas = repo.listar(tabela_nome, busca=pesquisa, limite=limite)
        mostradas = [{chave: ("••••••" if chave == "senha" and valor else _visivel(valor))
                       for chave, valor in r.items()} for r in linhas]
        st.dataframe(mostradas, use_container_width=True, hide_index=True)
        st.caption(f"{len(linhas)} registro(s) exibido(s). Para bases extensas, utilize o campo de busca.")
    except Exception as exc:
        logging.exception("Falha na consulta")
        st.error(mensagem_erro(exc))

with abas[1]:
    st.markdown("**Cadastrar novo registro**")
    try:
        with st.form(f"cadastro-{tabela_nome}", clear_on_submit=False):
            campos = formulario(repo, tabela_nome, "criar", token=f"novo-{tabela_nome}")
            enviar = st.form_submit_button("Salvar cadastro", type="primary")
        if enviar:
            validar_registro(tabela_nome, campos, "criar")
            chave_nova = repo.inserir(tabela_nome, campos)
            _flash(f"Cadastro criado com sucesso. Chave: {chave_nova}")
    except Exception as exc:
        logging.exception("Erro ao cadastrar")
        st.error(mensagem_erro(exc))

with abas[2]:
    st.markdown("**Atualizar um registro existente**")
    try:
        linhas_editar = repo.listar(tabela_nome, limite=1000)
        if not linhas_editar:
            st.info("Não existem registros para editar.")
        else:
            pk = repo.chaves(tabela_nome)
            indice = st.selectbox("Selecione o registro", range(len(linhas_editar)),
                                  format_func=lambda i: _rotulo_linha(linhas_editar[i], pk),
                                  key=f"editar-selecao-{tabela_nome}")
            atual = linhas_editar[indice]
            identificacao = {k: atual[k] for k in pk}
            token = f"editar-{tabela_nome}-" + "-".join(str(v) for v in identificacao.values())
            with st.form(f"form-editar-{token}"):
                valores_atualizados = formulario(repo, tabela_nome, "editar", atual, token=token)
                salvar_edicao = st.form_submit_button("Aplicar alterações", type="primary")
            if salvar_edicao:
                validar_registro(tabela_nome, valores_atualizados, "editar")
                afetadas = repo.atualizar(tabela_nome, identificacao, valores_atualizados)
                if afetadas:
                    _flash(f"Registro atualizado: {afetadas} linha(s) modificada(s).")
                else:
                    st.warning("Registro não encontrado no momento da edição.")
    except Exception as exc:
        logging.exception("Erro ao atualizar")
        st.error(mensagem_erro(exc))

with abas[3]:
    st.markdown("**Excluir um registro**")
    st.warning(AVISOS_EXCLUSAO[tabela_nome])
    try:
        linhas_excluir = repo.listar(tabela_nome, limite=1000)
        if not linhas_excluir:
            st.info("Não existem registros para excluir.")
        else:
            pk = repo.chaves(tabela_nome)
            indice = st.selectbox("Selecione o registro", range(len(linhas_excluir)),
                                  format_func=lambda i: _rotulo_linha(linhas_excluir[i], pk),
                                  key=f"excluir-selecao-{tabela_nome}")
            escolhido = linhas_excluir[indice]
            with st.form(f"form-excluir-{tabela_nome}-{indice}"):
                confirmar = st.checkbox("Estou ciente de que esta exclusão pode afetar outras tabelas.")
                apagar = st.form_submit_button("Excluir definitivamente")
            if apagar:
                if not confirmar:
                    st.error("Marque a confirmação antes de excluir.")
                else:
                    afetadas = repo.excluir(tabela_nome, {k: escolhido[k] for k in pk})
                    if afetadas:
                        _flash("Registro excluído do banco de dados.")
                    else:
                        st.warning("Registro não encontrado no momento da exclusão.")
    except Exception as exc:
        logging.exception("Erro ao excluir")
        st.error(mensagem_erro(exc))

with abas[4]:
    st.markdown("**Conferência do esquema e chaves**")
    st.success(f"Esquema detectado: `universidade` · {len(info['tabelas_encontradas'])} tabelas.")
    st.write("Tabelas presentes: " + ", ".join(f"`{nome}`" for nome in sorted(info["tabelas_encontradas"])))
    for nome in TABELAS_CRUD:
        st.write(f"**{nome}:** chave primária {', '.join(repo.chaves(nome))}")
    st.divider()
    st.markdown("**Verificação da sequência de IDs das turmas**")
    try:
        estado = repo.estado_sequencia_turma()
        if estado.get("disponivel"):
            st.write(f"Maior ID de turma: **{estado['maior_id']}** · Valor atual da sequência: **{estado['last_value']}**")
            if estado["precisa_ajuste"]:
                st.warning("A sequência está atrás dos IDs inseridos pelo script da disciplina. Um novo cadastro de turma pode gerar chave duplicada.")
            with st.form("form-sincroniza-sequencia"):
                ok = st.checkbox("Confirmo o ajuste da sequência universidade.seq_turma (sem apagar turmas).")
                sync = st.form_submit_button("Sincronizar sequência")
            if sync:
                if ok:
                    repo.sincronizar_sequencia_turma()
                    _flash("Sequência sincronizada com o maior ID cadastrado.")
                else:
                    st.error("Confirme a operação antes de continuar.")
        else:
            st.info("Não foi possível consultar a sequência. Confira permissões ou use o SQL em sql/ajustar_sequencia_turma.sql.")
    except Exception as exc:
        logging.exception("Falha ao conferir sequência")
        st.error(mensagem_erro(exc))
    st.divider()
    st.caption("O programa não cria tabelas automaticamente e não realiza nenhuma alteração sem ação explícita do usuário.")

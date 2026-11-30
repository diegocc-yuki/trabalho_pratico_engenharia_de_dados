# CRUD Relacional — Engenharia de Dados (Parte 1)

**Disciplina:** Engenharia de Dados — UFS 2026.2  
**Professor:** André Britto de Carvalho  
**Responsável pela Parte 1:** Diego Carvalho

## 1. Sobre o projeto

Aplicação web desenvolvida em Python com Streamlit e SQLAlchemy para realizar operações CRUD em um banco PostgreSQL hospedado no AWS RDS. O banco utilizado é `engenharia_dados`, com o esquema `universidade` da disciplina.

| Operação | `usuario` | `professor` | `leciona` | `turma` |
|---|---|---|---|---|
| Cadastrar (`INSERT`) | ✓ | ✓ | ✓ | ✓ |
| Consultar (`SELECT`) | ✓ | ✓ | ✓ | ✓ |
| Editar (`UPDATE`) | ✓ | ✓ | ✓ | ✓ |
| Excluir (`DELETE`) | ✓ | ✓ | ✓ | ✓ |

A aplicação inclui busca de registros, validação de campos, seleção de chaves estrangeiras, tratamento de erros e confirmação de exclusões. As operações respeitam a estrutura e as restrições do esquema original.

## 2. Como executar

O projeto foi desenvolvido e testado no Windows. É necessário ter Python 3.10 ou superior e acesso ao PostgreSQL na AWS.

Abra o terminal na pasta `parte1-crud-relacional` e execute:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edite o arquivo `.env` com os dados de conexão:

```ini
PGHOST=endpoint-da-sua-instancia.rds.amazonaws.com
PGPORT=5432
PGDATABASE=engenharia_dados
PGUSER=seu_usuario
PGPASSWORD=sua_senha
PGSSLMODE=require
```

Inicie a aplicação:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Acesse `http://localhost:8501` no navegador.

Se a conexão falhar, confira as credenciais, o status da instância RDS, as permissões do usuário e as regras de acesso à porta 5432 no Security Group. Restrinja o acesso de rede aos endereços autorizados.

## 3. Banco de dados

O esquema `universidade` contém as 16 tabelas previstas no script da disciplina. Caso seja necessário preparar um banco vazio, utilize `sql/universidade_original_referencia.sql` no pgAdmin, com um usuário autorizado a criar os objetos.

Não execute novamente o script de criação em um banco que já contém o esquema. A aplicação não recria nem altera automaticamente a sua estrutura.

O usuário da aplicação precisa de acesso ao esquema, leitura das tabelas necessárias às consultas e relacionamentos, permissões de inserção, atualização e exclusão nas quatro tabelas do CRUD e acesso à sequência `universidade.seq_turma`.

Como o script inicial insere IDs de turmas explicitamente, pode ser necessário sincronizar a sequência antes de cadastrar uma nova turma. Isso pode ser feito pela aba **Verificação do banco**, com confirmação, ou pelo arquivo `sql/ajustar_sequencia_turma.sql`. O ajuste exige permissão apropriada na sequência (`UPDATE` para `setval`) e não apaga registros.

## 4. Utilização

Selecione uma das quatro tabelas na barra lateral e escolha a operação desejada: consultar, cadastrar, editar ou excluir.

- `usuario`: identificado pelo CPF; e-mails e telefones múltiplos são separados por vírgula.
- `professor`: identificado pela matrícula, com referências ao usuário e ao departamento.
- `turma`: vinculada a uma disciplina e a um semestre existente, conforme os campos do formulário.
- `leciona`: associação entre professor e turma, identificada por uma chave primária composta.

O efeito das operações pode ser conferido diretamente no pgAdmin. Para consultas de verificação, utilize `sql/verificacao_e_evidencias.sql`.

Utilize registros fictícios nas demonstrações. Ao excluir registros relacionados, observe as restrições e os efeitos das cláusulas `ON DELETE`.

## 5. Estrutura do projeto

```text
parte1-crud-relacional/
├── sql/
│   ├── ajustar_sequencia_turma.sql
│   ├── universidade_original_referencia.sql
│   └── verificacao_e_evidencias.sql
├── tests/
│   └── test_repository.py
├── .env.example
├── .gitignore
├── app.py
├── database.py
├── forms.py
├── README.md
└── requirements.txt
```

- `app.py`: interface da aplicação.
- `database.py`: conexão com o banco e operações CRUD parametrizadas.
- `forms.py`: formulários e validação dos campos.

## 6. Testes

A lógica relacional foi validada por seis testes automatizados locais em SQLite. O SQLite é utilizado apenas nos testes; a aplicação utiliza PostgreSQL. Para executar os testes no Windows:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

A aplicação também foi testada com o banco `engenharia_dados` no PostgreSQL hospedado na AWS, conforme a validação realizada durante o desenvolvimento.

## 7. Segurança

Não publique o arquivo `.env`, senhas ou chaves de acesso à AWS. O arquivo `.env.example` serve apenas como modelo de configuração.

O campo `senha` do esquema original é destinado ao exercício acadêmico e não possui um mecanismo adequado de armazenamento seguro de senhas. Utilize apenas valores fictícios.

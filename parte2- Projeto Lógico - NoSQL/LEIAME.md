# Parte 2 - MongoDB

## Como rodar
1. `pip install -r requirements.txt`
2. Definir o endereço do banco (não coloque a senha no código nem no GitHub):
   - Windows (PowerShell): `$env:MONGO_URI="mongodb://USUARIO:SENHA@IP:27017/?authSource=admin"`
   - Linux/Mac: `export MONGO_URI="mongodb://USUARIO:SENHA@IP:27017/?authSource=admin"`
3. `python ver.py` (só consulta) e depois `python carregar.py`  (APAGA e recria as coleções do banco `engenharia_dados`; mostra o que existe e pede confirmação)
4. `python crud.py`

## Mapeamento
- Cada uma das 16 tabelas virou uma coleção, com os mesmos nomes de campo.
- Relacionamentos por **referência** (guarda o código, como a chave estrangeira): evita repetir dados e facilita o ETL.
- **Incorporados**: `email` e `telefone`, como listas dentro de `usuario` (no SQL já eram arrays).
- `sala`, `horario` e `alocacao` ficam vazias porque o script não traz dados para elas.

## Como as regras são garantidas
| Regra | No MongoDB |
|---|---|
| Chave primária e UNIQUE | índices únicos |
| NOT NULL | `required` no `$jsonSchema` |
| Domínio e CHECK | `bsonType`, `enum`, `maxLength`, `minimum`, `maximum` |
| Chave estrangeira | verificada pelo programa (`checar_referencias`) |
| ON DELETE | tratado na função `excluir` |

## Limitações e diferenças em relação ao SQL
- Alterar a chave pelo CRUD não é permitido (por isso não há ON UPDATE CASCADE).
- Referências só são verificadas pelo programa; edição direta no Compass não passa por elas.
- `MC` é `DECIMAL(2)` no SQL, que arredonda para inteiro; aqui o valor original foi mantido (ex.: 8.3).
- Excluir estudante com plano de trabalho é negado (`mat_estudante` faz parte da chave de `plano`).
- `idCurso` e `idVinculo` novos são o maior valor + 1.

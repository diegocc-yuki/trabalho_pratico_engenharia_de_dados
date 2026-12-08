# Parte 3 — Integração de dados (Diego e Vinícius)

Projeto integrado de Diego Carvalho e Vinícius Andrade, disciplina Engenharia de Dados (UFS, 2026.2).
Contém os 24 pipelines, scripts SQL, scripts de preparação dos CSVs da UFS, exportadores MongoDB e testes. O ZIP de entrega inclui os sete CSVs preparados da UFS. Não contém credenciais, configurações locais do Hop ou CSVs extraídos do MongoDB; estes devem ser gerados a partir do banco de origem.

## Execução no Windows
1. Preserve o projeto local e os CSVs brutos. Use o projeto Hop existente com as conexões PG_AWS (engenharia_dados) e DW_AWS (dw_universidade). Cadastre o projeto no Hop 2.20.0 usando esta pasta como Home folder. Configure a variável DIR_DADOS com caminho absoluto para dados/preparados. Use PostgreSQL na porta 5432; PG_AWS com usuário professor e DW_AWS com usuário dw_etl, usando as credenciais fornecidas separadamente. Teste e salve as duas conexões.
2. Execute sql/06_disciplina_fato.sql em dw_universidade como proprietário. Se ainda não existir a estrutura original, siga os scripts 00–03 nas respectivas bases antes disso; não recrie desnecessariamente um DW existente.
3. Em PowerShell, nesta pasta, execute `py -m pip install -r requirements-mongo.txt`, `py exportar_mongo.py` e `py exportar_mongo_disciplina_fato.py`. Informe a URI real de MongoDB em cada execução (não publique a URI). Os dois exportadores geram seis CSVs na pasta dados/preparados. A URI deve utilizar o IP público atual da instância EC2; não inclua credenciais no repositório.
4. Para teste integral do zero, após backup e confirmação de que o destino é exclusivamente dw_universidade, execute sql/05_limpar_dw_teste.sql como proprietário. Limpa somente DW e staging. Não execute nos bancos operacionais.
5. Execute no Hop: 01_1–01_3; 02_1–02_3; 03_1–03_3; 04_1, 04_2, 04_3; 05_01–05_10; novamente 04_2; 06_1 e 06_2. Aguarde cada pipeline terminar com zero erros. A segunda execução de 04_2 incorpora docentes adicionais.
6. Execute sql/04_validar.sql, sql/06_conferir_integracao.sql e sql/07_validar_disciplina_fato.sql. Execute cada consulta SELECT separadamente para guardar todos os resultados. Registre tempo, linhas e erros de cada pipeline.
7. Confirme os resultados da execução integral. O .gitignore exclui CSVs gerados, metadados locais e segredos. Se utilizar a versão do GitHub sem os CSVs preparados, gere-os conforme as instruções abaixo ou utilize o ZIP de entrega.

## Observações
- As chaves didáticas coincidentes de PG e MongoDB têm precedência PG. Verifique conflitos e se novos registros relevantes para o DW foram preservados.
- A tabela fato tem grão turma-professor: contagens de matriculados não devem ser somadas diretamente em casos de co-docência.
- As notas, aprovações e reprovações ausentes nos CSVs UFS permanecem NULL.
- Extração MongoDB por Python + carregamento por Hop; não é conector nativo. Confirme a aceitação com o professor se houver dúvida.
- Se precisar reconstruir os CSVs UFS, rode `py preparar_csv.py --baixar` e depois `py preparar_disciplina_fato.py`, usando todos os resultados juntos. Não misture snapshots de diferentes datas.
- O projeto não inclui configurações locais do Hop; crie as duas conexões ou reutilize as existentes.


## Situação dos testes em 08/12/2026

Foram concluídos 21 dos 24 pipelines sem erros, incluindo uma segunda execução de `04_2_dim_professor` (22 execuções concluídas). As três fontes foram acessadas. A execução dos pipelines `05_04_ufs_disciplina`, `05_05_ufs_turma` e `05_06_ufs_leciona` foi interrompida por tempo de processamento. As cargas finais de disciplina e fato foram testadas com dados parciais. Os números abaixo foram confirmados no PostgreSQL; não representam uma carga integral.

| Tabela | Registros |
|---|---:|
| dim_departamento | 238 |
| dim_professor | 3269 |
| dim_semestre | 37 |
| dim_disciplina | 1576 |
| fato_turma | 108 |

A tabela fato contém 94 turmas distintas (22 PG e 72 UFS). A ausência de uma fonte MongoDB separada deve ser conferida à luz da precedência PG prevista para chaves didáticas coincidentes. A validação também identificou turmas sem correspondência na dimensão disciplina e disciplinas sem departamento responsável. A carga integral, a consistência referencial dos resultados e a presença de registros novos relevantes inseridos pelos CRUDs ainda precisam ser verificadas. A otimização de cargas volumosas é uma pendência para a avaliação.

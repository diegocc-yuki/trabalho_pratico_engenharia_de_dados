-- Em engenharia_dados, conectado como proprietário/administrador.
-- O Hop pode usar o usuário professor já configurado para ler as fontes.
GRANT CONNECT ON DATABASE engenharia_dados TO professor;
GRANT USAGE ON SCHEMA universidade TO professor;
GRANT SELECT ON ALL TABLES IN SCHEMA universidade TO professor;

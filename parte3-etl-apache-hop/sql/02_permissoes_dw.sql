-- Executar em dw_universidade como administrador/proprietário.
-- Se o role já existir, o bloco não altera sua senha. Defina a senha localmente.
DO $$ BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='dw_etl') THEN
 CREATE ROLE dw_etl LOGIN;
 END IF;
END $$;
-- Descomente e substitua localmente antes da primeira conexão (não versionar senha):
-- ALTER ROLE dw_etl PASSWORD 'SUBSTITUA_POR_SENHA_FORTE';
GRANT CONNECT ON DATABASE dw_universidade TO dw_etl;
GRANT USAGE ON SCHEMA dw,stg TO dw_etl;
GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA dw,stg TO dw_etl;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA dw,stg TO dw_etl;

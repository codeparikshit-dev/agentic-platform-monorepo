"""Run once on the deployment host. Creates a private schema and least-privilege roles.
Never prints credentials. Existing environment files cause a safe stop.
"""
import os
import secrets
import subprocess
from pathlib import Path

root=Path(__file__).resolve().parents[1]
env=root/'.env'
if env.exists(): raise SystemExit('Environment already exists; no credentials changed.')
app=secrets.token_urlsafe(40)
migrator=secrets.token_urlsafe(40)
sql=f"""
BEGIN;
CREATE ROLE studio_migrator LOGIN PASSWORD '{migrator}' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE ROLE studio_app LOGIN PASSWORD '{app}' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE SCHEMA studio AUTHORIZATION studio_migrator;
REVOKE ALL ON SCHEMA studio FROM PUBLIC;
GRANT USAGE ON SCHEMA studio TO studio_app;
ALTER DEFAULT PRIVILEGES FOR ROLE studio_migrator IN SCHEMA studio GRANT SELECT,INSERT,UPDATE,DELETE ON TABLES TO studio_app;
ALTER DEFAULT PRIVILEGES FOR ROLE studio_migrator IN SCHEMA studio GRANT USAGE,SELECT ON SEQUENCES TO studio_app;
COMMIT;
"""
subprocess.run(['docker','exec','-i','portfolio-smoke-y2jmzv-postgres-1','psql','-v','ON_ERROR_STOP=1','-U','postgres','-d','platform'],input=sql.encode(),check=True,stdout=subprocess.DEVNULL)
os.umask(0o077)
env.write_text(f'PRODUCT_SECRET_KEY={secrets.token_urlsafe(64)}\nPRODUCT_DEBUG=0\nPRODUCT_HOSTS=parikshit-omni.duckdns.org,localhost,127.0.0.1\nPRODUCT_DB_HOST=portfolio-smoke-y2jmzv-postgres-1\nPRODUCT_DB_NAME=platform\nPRODUCT_DB_USER=studio_app\nPRODUCT_DB_PASSWORD={app}\n')
(root/'.migration.env').write_text(f'PRODUCT_DB_USER=studio_migrator\nPRODUCT_DB_PASSWORD={migrator}\n')
print('Provisioned private studio schema, separate migration/runtime roles and mode-0600 environment files.')

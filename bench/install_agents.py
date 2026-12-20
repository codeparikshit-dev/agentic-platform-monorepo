"""Install the additive agent checkpoint table on an existing ARM volume."""
from pathlib import Path
import subprocess

sql=Path('packages/02-revenue-ops-engine/agents.sql').read_bytes()
subprocess.run(['docker','exec','-i','portfolio-smoke-y2jmzv-postgres-1','psql','-v','ON_ERROR_STOP=1','-U','postgres','-d','platform'],input=sql,check=True)
print('Installed revenue agent checkpoints and runtime grants')

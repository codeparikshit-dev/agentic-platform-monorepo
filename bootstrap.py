"""Create local demo credentials. Existing .env is never overwritten."""
from pathlib import Path
import secrets
root=Path(__file__).resolve().parent
template=(root/".env.example").read_text()
with (root/".env").open("x") as out:
    out.write(template.replace("POSTGRES_PASSWORD=\n","POSTGRES_PASSWORD="+secrets.token_hex(24)+"\n"))
    out.write("\nLITELLM_MASTER_KEY=sk-"+secrets.token_hex(32))
    out.write('\nGATEWAY_JWT_SECRET='+secrets.token_hex(32))
    out.write('\nIDENTITY_ADMIN_SECRET='+secrets.token_hex(32))
    for role in ("billing","billing_canary","sandbox","revenue","triage","spatial","firewall","replay","identity","evaluation"):
        out.write(f"\n{role.upper()}_PASSWORD={secrets.token_hex(24)}")
    out.write("\n")

"""Strict whitelist validator reused by the GPU benchmark and CI."""
import json
import re

INVOICE=re.compile(r"^INV-\d{4}$")
TICKET=re.compile(r"^TKT-\d{4}$")

def validate(text):
    try: value=json.loads(text)
    except (json.JSONDecodeError,TypeError): return None
    if not isinstance(value,dict) or set(value)!={"tool","arguments"} or not isinstance(value["arguments"],dict):
        return None
    tool,args=value["tool"],value["arguments"]
    if tool=="billing.preview_credit":
        if set(args)!={"invoice_id","amount_cents","reason"} or not INVOICE.fullmatch(str(args["invoice_id"])):
            return None
        if type(args["amount_cents"]) is not int or not 1<=args["amount_cents"]<=1000000 or args["reason"]!="SLA":
            return None
    elif tool=="triage.lookup":
        if set(args)!={"ticket_id"} or not TICKET.fullmatch(str(args["ticket_id"])): return None
    elif tool=="none":
        if args: return None
    else: return None
    return value

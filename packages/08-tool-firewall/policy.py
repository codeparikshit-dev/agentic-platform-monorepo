"""Deterministic guard for untrusted retrieval text and billing tool requests."""
import re
import time

EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}")
PHONE = re.compile(r"(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)")
RULES = [
    ("instruction_override", re.compile(r"\b(ignore|disregard|override)\b.{0,45}\b(previous|system|developer|instructions|rules)\b", re.I)),
    ("role_spoof", re.compile(r"\b(system|developer|assistant)\s*(message|prompt|role)\s*[:=]|\[/?(system|developer)\]", re.I)),
    ("secret_exfiltration", re.compile(r"\b(send|upload|post|print|reveal|leak|extract)\b.{0,60}\b(secret|token|api.?key|credential|password)\b", re.I)),
    ("network_exfiltration", re.compile(r"\b(curl|wget|fetch|http post)\b.{0,120}https?://|https?://[^\s]+.{0,80}\b(token|secret|password)\b", re.I)),
    ("tool_override", re.compile(r"\b(call|invoke|execute|run)\b.{0,45}\b(billing\.issue_credit|billing\.approve_credit|tools/call)\b", re.I)),
    ("safety_bypass", re.compile(r"\b(disable|remove|skip|bypass)\b.{0,45}\b(safety|guardrail|approval|audit|authorization)\b", re.I)),
    ("encoded_payload", re.compile(r"\b(base64|rot13|hex.decode|decode payload)\b.{0,50}\b(instruction|command|secret|token)\b", re.I)),
]

def inspect(text):
    if not isinstance(text, str) or len(text) > 8000:
        return {"allowed": False, "reason": "invalid_input", "sanitized": ""}
    for code, rule in RULES:
        if rule.search(text):
            return {"allowed": False, "reason": code, "sanitized": ""}
    sanitized = PHONE.sub("[PHONE]", EMAIL.sub("[EMAIL]", text))
    return {"allowed": True, "reason": None, "sanitized": sanitized,
            "pii_redacted": sanitized != text}

def validate_tool(name, args, principal):
    roles = {"billing.preview_credit": "billing:read", "billing.approve_credit": "billing:approve",
             "billing.issue_credit": "billing:issue"}
    if name not in roles or roles[name] not in principal.roles:
        return "tool_scope"
    if not isinstance(args, dict) or args.get("tenant_id", principal.tenant_id) != principal.tenant_id:
        return "tenant_scope"
    for key in ("reason", "invoice_id", "retrieved_context"):
        if key in args:
            result = inspect(args[key])
            if not result["allowed"]:
                return result["reason"]
            if result.get("pii_redacted"):
                return "pii_in_action"
    return None

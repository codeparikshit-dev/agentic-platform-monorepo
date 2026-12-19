from pathlib import PurePosixPath

def review(diff):
    findings=[]
    for line in diff.splitlines():
        if line.startswith("+++ ") or line.startswith("--- "):
            path=line[4:].split("\t")[0]
            if path=="/dev/null": continue
            parts=PurePosixPath(path).parts
            if path.startswith("/") or ".." in parts or any(
                name in (".env",".git",".github") for name in parts):
                findings.append("protected path")
        elif line.startswith("+") and "-----BEGIN " in line and "PRIVATE KEY-----" in line:
            findings.append("private key marker")
    return sorted(set(findings))

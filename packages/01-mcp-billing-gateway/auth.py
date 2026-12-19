"""Use the shared verifier from both a source checkout and a container."""
import sys
from pathlib import Path

if not (Path(__file__).parent / "auth_shared.py").exists():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from auth_shared import Principal, authenticate, limit

__all__ = ["Principal", "authenticate", "limit"]

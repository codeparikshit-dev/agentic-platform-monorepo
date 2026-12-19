"""Synthetic speech through STT, CRM triage and Kokoro reply over WebSocket."""
import base64
import hashlib
import hmac
import json
import subprocess
import time
from pathlib import Path
from uuid import uuid4
from websockets.sync.client import connect

root = Path(__file__).resolve().parents[1]
values = dict(line.split("=", 1) for line in (root / ".env").read_text().splitlines()
              if "=" in line and not line.startswith("#"))
tenant = str(uuid4())


def encode(value):
    return base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).rstrip(b"=").decode()


data = encode({"alg": "HS256", "typ": "JWT"}) + "." + encode({"sub": "voice-demo",
    "tenant_id": tenant, "roles": ["triage:read"], "iss": "agentic-platform-local",
    "aud": "mcp-billing-gateway", "exp": int(time.time()) + 300})
signature = hmac.new(values["GATEWAY_JWT_SECRET"].encode(), data.encode(), hashlib.sha256).digest()
bearer = data + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode()

speech = 'I need a refund for an invoice.'
generate = """import requests,sys
r=requests.post('http://127.0.0.1:8880/v1/audio/speech',json={'model':'kokoro','input':sys.argv[1],
'voice':'af_heart','response_format':'wav'},timeout=90);r.raise_for_status();sys.stdout.buffer.write(r.content)
"""
source = subprocess.run(["docker", "exec", "omni-stack-kokoro-tts-1", "python", "-c", generate, speech],
                        capture_output=True, check=True, timeout=120).stdout
artifacts = root / "artifacts"
artifacts.mkdir(exist_ok=True)
(artifacts / "voice-input.wav").write_bytes(source)
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(artifacts / "voice-input.wav"),
    "-ar", "16000", "-ac", "1", str(artifacts / "voice-input-16k.wav")], check=True)
wav = (artifacts / "voice-input-16k.wav").read_bytes()
with connect("ws://127.0.0.1:8004/audio?contact=demo-contact",
             additional_headers={"Authorization": "Bearer " + bearer}, open_timeout=10) as ws:
    ws.send(wav)
    result = json.loads(ws.recv(timeout=120))
reply = base64.b64decode(result.pop("audio_wav_base64"))
(artifacts / "voice-reply.wav").write_bytes(reply)
assert result["route"] == "human_review" and result["crm_id"] == "crm-demo"
assert "refund" in result["transcript"].lower()
result.update({"input_audio_bytes": len(wav), "reply_audio_bytes": len(reply), "source": "synthetic Kokoro voice",
               "stt": "whisper.cpp tiny.en", "tts": "Kokoro"})
(artifacts / "voice-demo.json").write_text(json.dumps(result, indent=2) + "\n")
subprocess.run(["ffmpeg", "-loglevel", "error", "-y",
    "-i", str(artifacts / "voice-input.wav"), "-i", str(artifacts / "voice-reply.wav"),
    "-f", "lavfi", "-i", "color=c=0x133b3a:s=1280x720:r=24",
    "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[a]",
    "-map", "2:v", "-map", "[a]", "-vf", "drawtext=text='Voice triage | local STT + CRM + Kokoro':fontcolor=white:fontsize=36:x=70:y=80",
    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest",
    str(artifacts / "voice-demo.mp4")], check=True)
print(json.dumps(result, indent=2))

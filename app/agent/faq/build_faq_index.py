"""Reads faqs.json, asks Gemini for a 'meaning fingerprint' of each entry,
and saves everything to faq_index.json. Run it again after editing faqs.json."""
import json
from pathlib import Path
import re

from google import genai
from google.genai import types

HERE = Path(__file__).parent
ENV_FILE = HERE.parents[2] / "agentcore" / ".env.local"   # SLTAgent\agentcore\.env.local
KEY_NAME = "AGENTCORE_CREDENTIAL_AGENTGEMINIAPIKEY"
EMBED_MODEL = "gemini-embedding-001"


def read_key():
    """Reads your Gemini key from .env.local so you never have to type it or print it."""
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith(KEY_NAME + "="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit(f"{KEY_NAME} not found in {ENV_FILE}")


faqs = json.loads((HERE / "faqs.json").read_text(encoding="utf-8"))
client = genai.Client(api_key=read_key())

texts = [re.sub(r"\bSLT\b\s*", "", f["question"], flags=re.I) for f in faqs]
result = client.models.embed_content(
    model=EMBED_MODEL,
    contents=texts,
    config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
)

for faq, emb in zip(faqs, result.embeddings):
    faq["embedding"] = emb.values

(HERE / "faq_index.json").write_text(json.dumps(faqs, ensure_ascii=False), encoding="utf-8")
print("Indexed", len(faqs), "entries; fingerprint size", len(faqs[0]["embedding"]))
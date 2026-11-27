"""FAQ search: finds the closest FAQ to a customer's question."""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

from google import genai
from google.genai import types

from model.load import _get_api_key   # reuses the project's key logic (works locally and when deployed)

HERE = Path(__file__).parent
EMBED_MODEL = "gemini-embedding-001"
MIN_SIMILARITY = 0.66        
ALLOW_UNVERIFIED = False     # False: unverified answers are never shown


@lru_cache(maxsize=1)
def _client():
    return genai.Client(api_key=_get_api_key())


@lru_cache(maxsize=1)
def _load_index():
    return json.loads((HERE / "faq_index.json").read_text(encoding="utf-8"))


def _cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb)


def top_matches(question, n=3):
    """Returns the n closest FAQs as (score, faq), best first."""
    result = _client().models.embed_content(
        model=EMBED_MODEL,
        contents=re.sub(r"\bSLT\b\s*", "", question, flags=re.I),
        config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
    )
    q = result.embeddings[0].values
    scored = [(_cosine(q, f["embedding"]), f) for f in _load_index()]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored[:n]


def find_faq(question):
    """The text the agent will see: an answer, or a clear 'not found'."""
    try:
        score, faq = top_matches(question, 1)[0]
    except Exception:
        return "FAQ search is temporarily unavailable."
    print(f"[faq] best match {faq['id']} score={score:.3f}", flush=True)
        
    if score < MIN_SIMILARITY:
        return "I couldn't find that in our FAQs."
    if not faq["verified"] and not ALLOW_UNVERIFIED:
        return "I found a possible answer, but SLT hasn't verified it yet, so I can't share it."
    text = faq["answer"]
    if not faq["verified"]:
        text = "[UNVERIFIED DRAFT] " + text
    return f"{text} (Source: {faq['source']})"
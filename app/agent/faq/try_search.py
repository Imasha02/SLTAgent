"""Tries the FAQ search by itself and prints the similarity scores."""
import os
import sys
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parents[1]          # ...\app\agent
sys.path.insert(0, str(AGENT_DIR))

# load the key from .env.local, the way 'agentcore dev' does (never printed)
ENV_FILE = AGENT_DIR.parents[1] / "agentcore" / ".env.local"
KEY_NAME = "AGENTCORE_CREDENTIAL_AGENTGEMINIAPIKEY"
for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
    if line.strip().startswith(KEY_NAME + "="):
        os.environ[KEY_NAME] = line.split("=", 1)[1].strip().strip('"').strip("'")
os.environ["LOCAL_DEV"] = "1"

from faq.search import top_matches   # imported after the key is in place

QUESTIONS = [
    "how do I pay my bill?",
    "what are the ways to settle my account?",
    "where can I pay in person?",
    "how to check my data balance",
    "my internet is down, how do I report it?",
    "I want more GB",
    "how can I change my package?",
    "what is the hotline number?",
    "how to get my account number",
    "is there an outage in galle?",
    "what's the weather today?",
    "who is the CEO of SLT?",
    "how much is the 100Mbps fibre package?",
    "recommend a good restaurant",
    "when was SLT founded?",
    "how do I apply for a job at SLT?",
    "what is SLT share price",
    "data package recommendations?"
    "what packages do you have?",
    "how much does fibre cost?",
    "which package should I choose?",
]

for q in QUESTIONS:
    print("\nQ:", q)
    for score, faq in top_matches(q, 2):
        print(f"   {score:.3f} | {faq['id']} | {faq['question']}")
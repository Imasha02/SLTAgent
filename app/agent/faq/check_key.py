from pathlib import Path
from google import genai

HERE = Path(__file__).parent
ENV_FILE = HERE.parents[2] / "agentcore" / ".env.local"
KEY_NAME = "AGENTCORE_CREDENTIAL_AGENTGEMINIAPIKEY"

lines = [l for l in ENV_FILE.read_text(encoding="utf-8").splitlines()
         if l.strip().startswith(KEY_NAME)]
print("matching lines:", len(lines))

if lines:
    key = lines[0].split("=", 1)[1].strip().strip('"').strip("'")
    print("key length:", len(key))
    print("space inside:", " " in key,
          "| quote inside:", '"' in key or "'" in key,
          "| # inside:", "#" in key)
    try:
        client = genai.Client(api_key=key)
        r = client.models.generate_content(model="gemini-3.5-flash-lite",
                                           contents="Say ok")
        print("normal chat call works:", r.text.strip()[:20])
    except Exception as e:
        print("normal chat call failed:", type(e).__name__, str(e)[:150])
import os
from dotenv import load_dotenv
from groq import Groq
load_dotenv()
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

def make_ask(key):
    client = Groq(api_key=key, timeout=60)
    def ask(system, user, json_mode=True):
        extra = {"response_format": {"type": "json_object"}} if json_mode else {}
        if MODEL.startswith("openai/gpt-oss"): extra["reasoning_effort"] = "low"
        r = client.chat.completions.create(model=MODEL, temperature=0.2,
            messages=[{"role":"system","content":system},{"role":"user","content":user}], **extra)
        return r.choices[0].message.content
    return ask

"""
Thin provider-agnostic LLM wrapper. Default is Groq's free tier (fast,
cheap enough to run behind an always-on public demo). Swap via LLM_PROVIDER
env var without touching agent code -- keeps the always-on deployment from
racking up token cost while still letting a stronger model be dropped in
for a live interview demo if wanted.
"""

import os


def generate_text(system: str, user: str) -> str:
    provider = os.environ.get("LLM_PROVIDER", "groq")

    if provider == "groq":
        from groq import Groq
        client = Groq(api_key=os.environ["GROQ_API_KEY"])
        resp = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.2,
        )
        return resp.choices[0].message.content

    if provider == "openai":
        from openai import OpenAI
        client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0.2,
        )
        return resp.choices[0].message.content

    if provider == "anthropic":
        import anthropic
        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        resp = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=600,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return resp.content[0].text

    raise ValueError(f"unknown LLM_PROVIDER: {provider}")

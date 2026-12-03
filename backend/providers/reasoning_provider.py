import json
import asyncio
import httpx
from providers.config import ProviderConfig


class ReasoningError(RuntimeError):
    pass


class ReasoningProvider:
    """Structured text/JSON reasoning. Never used to generate room images."""

    @classmethod
    async def complete_json(cls, prompt: str, timeout: float = 45.0) -> dict:
        if ProviderConfig.reasoning_provider != "groq":
            raise ReasoningError(f"Unsupported REASONING_PROVIDER: {ProviderConfig.reasoning_provider}")
        if not ProviderConfig.groq_api_key:
            raise ReasoningError("GROQ_API_KEY is not configured.")

        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {ProviderConfig.groq_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": ProviderConfig.reasoning_model,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
            "temperature": 0.3,
        }

        # Retry up to 3 times on 429 (rate limit). The error message from Groq includes
        # "Please try again in Xs" — extract that and actually wait before retrying.
        # This prevents the PlanService from spamming the endpoint and eating its own quota.
        max_attempts = 3
        for attempt in range(max_attempts):
            async with httpx.AsyncClient() as client:
                response = await client.post(url, json=payload, headers=headers, timeout=timeout)

            if response.status_code == 429:
                body = response.text
                # Extract suggested wait time from Groq error message
                wait = 5.0  # default backoff
                match = __import__("re").search(r"try again in ([0-9]+(?:\.[0-9]+)?)s", body, __import__("re").I)
                if match:
                    wait = min(float(match.group(1)) + 1.0, 35.0)
                if attempt < max_attempts - 1:
                    print(f"ReasoningProvider: 429 rate limited, waiting {wait:.1f}s before retry {attempt + 2}/{max_attempts}...")
                    await asyncio.sleep(wait)
                    continue
                raise ReasoningError(f"Reasoning provider rate limited after {max_attempts} attempts: {body[:300]}")

            if response.status_code != 200:
                raise ReasoningError(f"Reasoning provider failed ({response.status_code}): {response.text[:400]}")

            content = response.json()["choices"][0]["message"]["content"]
            return json.loads(content)

        raise ReasoningError("Reasoning provider: exhausted retries.")

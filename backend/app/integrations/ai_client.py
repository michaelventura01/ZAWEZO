"""LLM API transport only; matching and drafting prompts live in services."""
import json

import httpx

from app.config import env


class AIProviderError(RuntimeError):
    def __init__(self, provider: str, status_code: int, code: str, message: str) -> None:
        self.provider = provider
        self.status_code = status_code
        self.code = code
        detail = f" ({code})" if code else ""
        super().__init__(f"{provider} returned HTTP {status_code}{detail}: {message[:240]}")


async def complete_json(system_prompt: str, payload: dict, temperature: float = 0.1) -> dict:
    provider = env("AI_PROVIDER", "openai").lower()
    if provider not in {"openai", "ollama"}:
        raise RuntimeError("AI_PROVIDER must be either 'openai' or 'ollama'.")
    is_local = provider == "ollama"
    api_key = env("OPENAI_API_KEY")
    if not is_local and not api_key:
        raise RuntimeError("Set OPENAI_API_KEY to use AI matching and email drafts.")
    base_url = env("OLLAMA_BASE_URL", "http://ollama:11434/v1") if is_local else env("OPENAI_BASE_URL", "https://api.openai.com/v1")
    model = env("OLLAMA_MODEL", "qwen3.5:2b") if is_local else env("OPENAI_MODEL", "gpt-4.1-mini")
    url = base_url.rstrip("/") + "/chat/completions"
    body = {"model": model, "temperature": temperature,
        "response_format": {"type": "json_object"}, "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ]}
    async with httpx.AsyncClient(timeout=45) as client:
        headers = {} if is_local else {"Authorization": f"Bearer {api_key}"}
        response = await client.post(url, headers=headers, json=body)
        if response.is_error:
            details = {}
            try:
                error = response.json().get("error", {})
                if isinstance(error, dict):
                    details = error
            except (ValueError, AttributeError):
                pass
            raise AIProviderError("Ollama" if is_local else "OpenAI", response.status_code,
                str(details.get("code") or details.get("type") or ""),
                str(details.get("message") or response.reason_phrase or "Request failed."))
        return json.loads(response.json()["choices"][0]["message"]["content"])

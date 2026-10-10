"""One function, call_llm, for every provider.

Only the settings that are switched on in the UI are sent. Everything that
was actually sent is returned in LLMResult.sent so a run can be reproduced.
"""
from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass, field

import httpx

from . import mock

TIMEOUT_SECONDS = 180
MAX_ATTEMPTS = 3
RETRY_STATUS = {408, 429, 500, 502, 503, 504}


class LLMError(Exception):
    """A model call failed in a way the user should read."""


@dataclass
class LLMResult:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency: float = 0.0
    truncated: bool = False
    retries: int = 0
    sent: dict = field(default_factory=dict)


def _extra(knobs: dict) -> dict:
    try:
        extra = json.loads(knobs.get("extra_params") or "{}")
    except json.JSONDecodeError:
        extra = {}
    return extra if isinstance(extra, dict) else {}


def call_llm(provider: dict, model: str, system: str, user_text: str, images: list[bytes],
             knobs: dict, context: dict | None = None) -> LLMResult:
    """Send one prompt. `context` is only used by the offline mock model."""
    started = time.perf_counter()
    kind = provider["type"]
    if kind == "mock":
        text = mock.generate(context or {}, knobs, system, user_text)
        result = LLMResult(
            text=text,
            input_tokens=(len(system) + len(user_text)) // 4 + 800 * len(images),
            output_tokens=len(text) // 4,
            sent={key: knobs[key] for key in ("temperature", "seed") if knobs.get(key) is not None},
        )
    elif kind == "anthropic":
        result = _call_anthropic(provider, model, system, user_text, images, knobs)
    elif kind == "openai":
        result = _call_openai(provider, model, system, user_text, images, knobs)
    else:
        raise LLMError(f"Provider type '{kind}' is not supported. Use openai, anthropic or mock.")
    result.latency = round(time.perf_counter() - started, 3)
    return result


# --------------------------------------------------- OpenAI compatible APIs
def _call_openai(provider: dict, model: str, system: str, user_text: str, images: list[bytes],
                 knobs: dict) -> LLMResult:
    if provider.get("missing"):
        raise LLMError(f"Provider '{provider['id']}' is not set up. Add {', '.join(provider['missing'])} "
                       "to the .env file, then press Reload providers.")
    content: object = user_text
    if images:
        content = [{"type": "text", "text": user_text}] + [
            {"type": "image_url",
             "image_url": {"url": "data:image/png;base64," + base64.b64encode(image).decode("ascii")}}
            for image in images
        ]
    params: dict = {provider.get("max_tokens_param") or "max_tokens": knobs["max_tokens"]}
    for key in ("temperature", "top_p", "top_k", "seed", "frequency_penalty", "presence_penalty"):
        if knobs.get(key) is not None:
            params[key] = knobs[key]
    if knobs.get("effort"):
        params["reasoning_effort"] = knobs["effort"]
    if knobs.get("json_mode") and knobs.get("output_mode") == "template" and knobs.get("slides_per_call") == 1:
        params["response_format"] = {"type": "json_object"}
    params.update(_extra(knobs))

    body = {"model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
            **params}
    headers = {"Content-Type": "application/json"}
    if provider.get("api_key"):
        headers["Authorization"] = f"Bearer {provider['api_key']}"
    url = provider["base_url"] + "/chat/completions"

    last_error = ""
    for attempt in range(MAX_ATTEMPTS):
        try:
            response = httpx.post(url, json=body, headers=headers, timeout=TIMEOUT_SECONDS)
        except httpx.TimeoutException:
            last_error = f"No answer after {TIMEOUT_SECONDS} seconds"
        except httpx.TransportError as error:
            last_error = f"Could not reach {provider['base_url']} ({type(error).__name__})"
        else:
            if response.status_code < 300:
                return _parse_openai(response, params, attempt)
            last_error = f"HTTP {response.status_code}: {response.text[:500]}"
            if response.status_code not in RETRY_STATUS:
                break
            wait = response.headers.get("retry-after", "")
            if wait.isdigit() and int(wait) <= 20:
                time.sleep(int(wait))
                continue
        if attempt < MAX_ATTEMPTS - 1:
            time.sleep(2 * (attempt + 1))
    raise LLMError(last_error)


def _parse_openai(response: httpx.Response, params: dict, attempt: int) -> LLMResult:
    try:
        data = response.json()
        choice = data["choices"][0]
        text = choice["message"].get("content") or ""
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise LLMError(f"The provider returned an unexpected reply: {response.text[:300]}") from error
    if isinstance(text, list):  # some providers return a list of parts
        text = "".join(part.get("text", "") for part in text if isinstance(part, dict))
    usage = data.get("usage") or {}
    return LLMResult(
        text=text,
        input_tokens=int(usage.get("prompt_tokens") or 0),
        output_tokens=int(usage.get("completion_tokens") or 0),
        truncated=choice.get("finish_reason") == "length",
        retries=attempt,
        sent=params,
    )


# ------------------------------------------------------------------ Claude
def _call_anthropic(provider: dict, model: str, system: str, user_text: str, images: list[bytes],
                    knobs: dict) -> LLMResult:
    import anthropic

    # With no key in .env the SDK still looks for other credentials on this machine.
    client = anthropic.Anthropic(api_key=provider["api_key"]) if provider.get("api_key") else anthropic.Anthropic()
    content: list[dict] = [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                     "data": base64.b64encode(image).decode("ascii")}}
        for image in images
    ]
    content.append({"type": "text", "text": user_text})

    params: dict = {"max_tokens": knobs["max_tokens"]}
    for key in ("temperature", "top_p", "top_k"):
        if knobs.get(key) is not None:
            params[key] = knobs[key]
    if knobs.get("effort"):
        params["output_config"] = {"effort": knobs["effort"]}
    extra = _extra(knobs)

    try:
        with client.messages.stream(
            model=model, system=system, messages=[{"role": "user", "content": content}],
            extra_body=extra or None, timeout=TIMEOUT_SECONDS, **params,
        ) as stream:
            message = stream.get_final_message()
    except anthropic.AuthenticationError as error:
        raise LLMError("Claude rejected the credentials. Check ANTHROPIC_API_KEY in the .env file.") from error
    except anthropic.BadRequestError as error:
        hint = ""
        if any(knobs.get(key) is not None for key in ("temperature", "top_p", "top_k")):
            hint = (" Newer Claude models do not accept temperature, top p or top k. "
                    "Switch those off and use Reasoning effort instead.")
        raise LLMError(f"Claude refused the request: {error.message}.{hint}") from error
    except anthropic.RateLimitError as error:
        raise LLMError("Claude rate limit reached. Wait a little and run again.") from error
    except anthropic.APIStatusError as error:
        raise LLMError(f"Claude returned an error ({error.status_code}): {error.message}") from error
    except anthropic.APIConnectionError as error:
        raise LLMError("Could not reach the Anthropic API. Check the internet connection.") from error

    if message.stop_reason == "refusal":
        raise LLMError("Claude declined to answer this request (stop reason: refusal).")
    text = "".join(block.text for block in message.content if block.type == "text")
    return LLMResult(
        text=text,
        input_tokens=message.usage.input_tokens,
        output_tokens=message.usage.output_tokens,
        truncated=message.stop_reason == "max_tokens",
        sent={**params, **extra},
    )


# ------------------------------------------------------------- model lists
def list_models(provider: dict) -> list[str]:
    """Ask the provider which models exist. Raises LLMError on failure."""
    kind = provider["type"]
    if kind == "mock":
        return [entry["id"] for entry in provider["models"]]
    if kind == "anthropic":
        import anthropic
        try:
            client = (anthropic.Anthropic(api_key=provider["api_key"])
                      if provider.get("api_key") else anthropic.Anthropic())
            return [entry.id for entry in client.models.list(limit=100)]
        except anthropic.APIError as error:
            raise LLMError(f"Could not list Claude models: {error}") from error
    if provider.get("missing"):
        raise LLMError(f"Add {', '.join(provider['missing'])} to the .env file first.")
    headers = {"Authorization": f"Bearer {provider['api_key']}"} if provider.get("api_key") else {}
    try:
        response = httpx.get(provider["base_url"] + "/models", headers=headers, timeout=30)
    except httpx.HTTPError as error:
        raise LLMError(f"Could not reach {provider['base_url']} ({type(error).__name__})") from error
    if response.status_code >= 300:
        raise LLMError(f"HTTP {response.status_code}: {response.text[:300]}")
    try:
        data = response.json()
        entries = data.get("data") or data.get("result") or data.get("models") or []
        return sorted({str(entry.get("id") or entry.get("name")) for entry in entries if isinstance(entry, dict)})
    except (ValueError, AttributeError) as error:
        raise LLMError("The provider returned a model list the lab could not read.") from error

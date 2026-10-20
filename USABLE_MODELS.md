# Usable models per provider

Which models each provider offers that can actually plan a SlideShift lesson.
A model is usable when it chats and returns text. Speech, safety and
classifier models are listed separately so nobody picks them by mistake.

Lists come from the lab's **Fetch model list** button. Providers add and
remove models often, so the date of each list is given.

## Groq

List fetched in the lab on 2026-10-20.

### Usable

| Model | Reads images | Notes |
|---|---|---|
| `openai/gpt-oss-120b` | No | The strongest of the four. Start here. Thinks before answering, so set reasoning effort to low if you hit the token limit |
| `qwen/qwen3.8-27b` | No | A good second model for a comparison |
| `openai/gpt-oss-20b` | No | Smaller and faster. Useful to see how much quality is lost |
| `allam-2-7b` | No | A small model made for Arabic. Likely too small to plan a full lesson, but worth a test on Arabic slides |

"Reads images" is our understanding, not yet tested in the lab.

### Not usable

| Model | Why |
|---|---|
| `canopylabs/orpheus-arabic-saudi` | Turns text into speech |
| `canopylabs/orpheus-v1-english` | Turns text into speech |
| `whisper-large-v3` | Turns speech into text |
| `whisper-large-v3-turbo` | Turns speech into text |
| `meta-llama/llama-prompt-guard-2-22m` | Only flags prompt injection attempts |
| `meta-llama/llama-prompt-guard-2-86m` | Only flags prompt injection attempts |
| `openai/gpt-oss-safeguard-20b` | Only classifies content as safe or unsafe |

### Settings for Groq

* Set **Slide input** to text, because none of the usable models reads images.
* Send about 10 slides at a time. The free tier limits tokens per minute, and a full 70 slide deck in one lesson call is likely to go over.

## Cloudflare Workers AI

List fetched in the lab on 2026-10-20 (39 text models). Prices are USD per
1 million tokens, from developers.cloudflare.com/workers-ai/platform/pricing
on the same day. Every usable model below now has its price in
`providers.json`, so the lab can estimate cost. `MODEL_OPTIONS.md` has more
detail on each.

"Free" means the daily allowance of 10,000 neurons covers it. Cloudflare's
pricing page says the models marked "Paid only" need the Workers Paid plan or
prepaid credits.

### Usable

| Model | Reads images | Input | Output | Free | Notes |
|---|---|---|---|---|---|
| `@cf/meta/llama-4-scout-17b-16e-instruct` | Yes | 0.27 | 0.85 | Yes | Our baseline, run for real. Plans plainly and often leaves out component names |
| `@cf/google/gemma-4-26b-a4b-it` | Yes | 0.10 | 0.30 | Yes | Very cheap with a long context. The best free candidate to try next |
| `@cf/openai/gpt-oss-120b` | No | 0.35 | 0.75 | Yes | Thinks before answering, so it writes more tokens |
| `@cf/openai/gpt-oss-20b` | No | 0.20 | 0.30 | Yes | Smaller and faster than the above |
| `@cf/mistralai/mistral-small-3.1-24b-instruct` | Yes | 0.351 | 0.555 | Yes | Solid all rounder |
| `@cf/qwen/qwen3.8-27b` | Yes | 0.45 | 3.20 | Yes | Good with documents and charts, but its output price is high |
| `@cf/qwen/qwen3-30b-a3b-fp8` | No | 0.051 | 0.335 | Yes | New on the list. Very cheap, but only a small part of it runs per word, so quality may be lower |
| `@cf/nvidia/nemotron-3-120b-a12b` | No | 0.50 | 1.50 | Yes | Large mixture of experts model |
| `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | No | 0.293 | 2.253 | Yes | Older but capable. Short context (24k), so long decks may not fit |
| `@cf/meta/llama-3.2-11b-vision-instruct` | Yes | 0.049 | 0.676 | Yes | Small and older. Fine for simple images only |
| `@cf/zai-org/glm-5.3-flash` | Yes | 0.15 | 0.50 | Paid only | Cheap with a very long context (1M) |
| `@cf/deepseek-ai/deepseek-v4.1-flash-1017` | No | 0.30 | 1.20 | Paid only | New on the list. Newer and cheaper than v4 flash |
| `@cf/deepseek-ai/deepseek-v4-flash-0731` | No | 0.44 | 1.32 | Paid only | Superseded by v4.1 flash |
| `@cf/deepseek-ai/deepseek-v4-pro-0813` | No | 1.32 | 3.96 | Paid only | DeepSeek's strongest reasoning model |
| `@cf/moonshotai/kimi-k2.6` | Yes | 0.95 | 4.00 | Paid only | The biggest open model on the list. Likely the best quality, and the most expensive |

### Unknown, avoid for now

| Model | Why |
|---|---|
| `@cf/cloudflare/clairic` | New on the list, with no price and no description we could check |
| `@cf/swiss-ai/apertus-v1.5-8b` | No price listed, and small |

### Not usable

| Model | Why |
|---|---|
| `@cf/google/gemma-2b-it-lora`, `@cf/google/gemma-7b-it-lora`, `@cf/meta-llama/llama-2-7b-chat-hf-lora`, `@cf/mistral/mistral-7b-instruct-v0.2-lora` | Base models for custom adapters, with very short context |
| `@cf/meta/llama-3.2-1b-instruct`, `@cf/meta/llama-3.2-3b-instruct`, `@cf/meta/llama-3.1-8b-instruct-fp8`, `@cf/ibm-granite/granite-4.0-h-micro` | Too small to plan a lesson well |
| `@cf/qwen/qwen2.5-coder-32b-instruct`, `@cf/moonshotai/kimi-k2.7-code`, `@cf/zai-org/glm-5.2`, `@cf/zai-org/glm-5.3` | Built for writing code. Use the general versions instead |
| `@cf/qwen/qwq-32b`, `@cf/deepseek-ai/deepseek-r1-distill-qwen-32b` | Older reasoning models: slow, short context, expensive output |
| `@cf/meta/llama-guard-3-8b` | A safety classifier, not a chat model |
| `@cf/cloudflare/clef`, `@cf/cloudflare/clef-flash`, `@cf/cloudflare/clef-omni` | Decision models that answer typed questions, not general writers |
| `@cf/daily-co/phonellm-mini-alpha-2` | A small model for phone voice agents |
| `@cf/aisingapore/gemma-sea-lion-v4-27b-it`, `@cf/utter-project/eurollm-9b-it` | Tuned for Southeast Asian or European languages |

### Settings for Cloudflare

* Input mode can stay on auto for models that read images. For the others, set **Slide input** to text.
* The free allowance resets every day at 00:00 UTC. Once it is used up, calls fail until the reset.

## Google Gemini

List fetched in the lab on 2026-10-20. The list is long and only part of it
was checked, so a model missing from both tables here is simply unknown.
Prices are USD per 1 million tokens, from `providers.json` (checked
2026-10-16).

### Usable

| Model | Reads images | Input | Output | Notes |
|---|---|---|---|---|
| `models/gemini-3.5-flash-lite` | Yes | 0.30 | 2.50 | Already run for real. Followed the format and planned a rich lesson. Start here |
| `models/gemini-3.8-flash` | Yes | 0.75 | 3.75 | The newest Flash, for the best quality on the free tier. Price doubles on 2027-01-01 |
| `models/gemini-3.6-flash` | Yes | 0.75 | 3.75 | Same price as 3.8 Flash, so only worth it for a comparison. Price doubles on 2027-01-01 |
| `models/gemini-3.1-flash-lite` | Yes | 0.25 | 1.50 | The cheapest. Useful to see how much quality is lost |
| `models/gemini-3.1-pro-preview` | Yes | 2.00 | 12.00 | The strongest, but it has no free tier. Use it only as a quality reference |

### Unknown, avoid for now

| Model | Why |
|---|---|
| `models/gemini-3.5-flash` | No price listed, and it answered 503 (busy) when tried |
| `models/gemini-3.7-flash` | Not in Google's price list when we checked |
| `models/gemini-4-argon` | A code name, probably an experimental model that may change or disappear |
| `models/gemini-3.1-pro-preview-customtools` | A version of Pro tuned for tool calling, which SlideShift does not use |

### Not usable

Any model whose name contains one of these words is built for another job.

| Word in the name | What the model does |
|---|---|
| `tts` | Turns text into speech |
| `transcribe` | Turns speech into text |
| `live` | Real time voice and video conversations |
| `translate` | Live speech translation |
| `embedding` | Turns text into numbers for search, it does not write text |

### Settings for Gemini

* Input mode can stay on auto, because the usable models read images.
* On the free tier, Google may use what you send to improve its models, so only upload decks you are allowed to share.

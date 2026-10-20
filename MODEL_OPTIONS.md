# Model Options for SlideShift

Which models we can use, their exact names, what they cost, and which ones to
compare first. Written on 15 October 2026.

The Cloudflare list below was read from our own Cloudflare account on that day,
with the prices Cloudflare reports. The Claude names and prices come from
`providers.json`. Model names change often, so press **Fetch model list** in
the lab to see what is available today.

## What we need a model for

* **Lesson planning (the main feature).** Text in, a JSON plan out. The model
  must follow the rules, choose components well and keep the slide wording.
  Every model below that reads text can do this job.
* **Reading slide images (the image input setting).** The model needs vision.
* **Reading charts and diagrams later (future work).** Vision, and good at
  small text and numbers. This is the hardest job.

## What the columns mean

* **Price**: USD per one million tokens, input then output.
* **One lesson**: the cost of planning our four slide test (`ch01_images.pdf`),
  using the tokens Llama 4 Scout used (about 1,600 in and 460 out). Other
  models count tokens a little differently, so take it as a rough guide. A
  full deck of about 70 slides costs roughly 17 times more.
* **Vision**: can read images.
* Cloudflare gives 10,000 Neurons free per day, which is about $0.11. That is
  enough for about 130 four slide lessons with Llama 4 Scout.

## Cloudflare Workers AI (we have a key)

### Good candidates for lesson planning

| Model id | Made by | Vision | Price (in / out) | One lesson | Notes |
|---|---|---|---|---|---|
| `@cf/meta/llama-4-scout-17b-16e-instruct` | Meta | yes | 0.27 / 0.85 | $0.0008 | Our baseline. The only model run for real so far. Plans plainly. |
| `@cf/google/gemma-4-26b-a4b-it` | Google | yes | 0.10 / 0.30 | $0.0003 | Newest Gemma, very cheap, long context (256k) |
| `@cf/zai-org/glm-5.3-flash` | Z.ai | yes | 0.15 / 0.50 | $0.0005 | Cheap, multimodal, very long context (1M) |
| `@cf/openai/gpt-oss-120b` | OpenAI | no | 0.35 / 0.75 | $0.0009 | Open weights reasoning model. It thinks before answering, so it writes more tokens and is slower |
| `@cf/openai/gpt-oss-20b` | OpenAI | no | 0.20 / 0.30 | $0.0005 | Smaller and faster version of the above |
| `@cf/mistralai/mistral-small-3.1-24b-instruct` | Mistral | yes | 0.351 / 0.555 | $0.0008 | Solid all rounder |
| `@cf/deepseek-ai/deepseek-v4-flash-0731` | DeepSeek | no | 0.44 / 1.32 | $0.0013 | Strong text model, long context (1M) |
| `@cf/qwen/qwen3.8-27b` | Alibaba | yes | 0.45 / 3.20 | $0.0022 | Qwen models are known to be good with documents and charts |
| `@cf/nvidia/nemotron-3-120b-a12b` | NVIDIA | no | 0.50 / 1.50 | $0.0015 | Large mixture of experts model |
| `@cf/moonshotai/kimi-k2.6` | Moonshot | yes | 0.95 / 4.00 | $0.0034 | The biggest open model on the list (1T). Likely the best quality, and the most expensive here |
| `@cf/deepseek-ai/deepseek-v4-pro-0813` | DeepSeek | no | 1.32 / 3.96 | $0.0039 | DeepSeek's strongest reasoning model |
| `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | Meta | no | 0.293 / 2.253 | $0.0015 | Older but capable. Short context (24k), so long decks may not fit |

### Vision models for reading charts and diagrams later

Every "yes" above, plus these. The strongest to try first are
`@cf/moonshotai/kimi-k2.6`, `@cf/qwen/qwen3.8-27b` and
`@cf/zai-org/glm-5.3-flash`.

| Model id | Price (in / out) | Notes |
|---|---|---|
| `@cf/meta/llama-3.2-11b-vision-instruct` | 0.0485 / 0.676 | Small and older. Fine for simple images only |
| `@cf/swiss-ai/apertus-v1.5-8b` | not listed | Small, fully open, multilingual |

### Not useful for us

| Model id | Why not |
|---|---|
| `@cf/google/gemma-2b-it-lora`, `@cf/google/gemma-7b-it-lora`, `@cf/meta-llama/llama-2-7b-chat-hf-lora`, `@cf/mistral/mistral-7b-instruct-v0.2-lora` | Base models for custom adapters, with very short context |
| `@cf/meta/llama-3.2-1b-instruct`, `@cf/meta/llama-3.2-3b-instruct`, `@cf/meta/llama-3.1-8b-instruct-fp8`, `@cf/ibm-granite/granite-4.0-h-micro` | Too small to plan a lesson well |
| `@cf/qwen/qwen2.5-coder-32b-instruct`, `@cf/moonshotai/kimi-k2.7-code`, `@cf/zai-org/glm-5.2`, `@cf/zai-org/glm-5.3` | Built for writing code. Use the general versions instead |
| `@cf/qwen/qwq-32b`, `@cf/deepseek-ai/deepseek-r1-distill-qwen-32b` | Older reasoning models: slow, short context, expensive output |
| `@cf/meta/llama-guard-3-8b` | A safety classifier, not a chat model |
| `@cf/cloudflare/clef`, `@cf/cloudflare/clef-omni`, `@cf/cloudflare/clef-flash` | Decision models that answer typed questions, not general writers |
| `@cf/aisingapore/gemma-sea-lion-v4-27b-it`, `@cf/utter-project/eurollm-9b-it` | Tuned for Southeast Asian or European languages |

## Anthropic Claude (no key yet)

Commercial models. Our slides would be sent to Anthropic.

| Model id | Vision | Price (in / out) | One lesson | Notes |
|---|---|---|---|---|
| `claude-haiku-5-5` | yes | 0.10 / 0.50 | $0.0004 | Fast and cheap |
| `claude-sonnet-5-5` | yes | 2.00 / 10.00 | $0.008 | Strong all rounder. A good reference for "how good can the plan be" |
| `claude-opus-5-5` | yes | 4.00 / 20.00 | $0.016 | The strongest and most expensive |

Check these prices on Anthropic's pricing page before quoting them.

## Other providers the lab supports (no keys yet)

The lab can already talk to these. We have no key for them, so their exact
model names are not listed here. Add the key to `.env`, restart the lab,
choose the provider and press **Fetch model list**.

| Provider | What it offers | Key in `.env` |
|---|---|---|
| OpenAI | GPT models (commercial) | `OPENAI_API_KEY` |
| Google Gemini | Gemini models (commercial), with a free tier | `GEMINI_API_KEY` |
| OpenRouter | One key for hundreds of models from many companies, open and commercial | `OPENROUTER_API_KEY` |
| Groq | Open models on very fast hardware | `GROQ_API_KEY` |
| Mistral | Mistral's own models, open and commercial | `MISTRAL_API_KEY` |
| GitHub Models | Models from several companies for anyone with a GitHub account. Its model list may not load, so type the model id | `GITHUB_MODELS_TOKEN` |
| Cerebras | Open models on very fast hardware | `CEREBRAS_API_KEY` |
| Hugging Face | Open models served by several hosting companies through one key | `HF_TOKEN` |
| NVIDIA | Open models hosted by NVIDIA | `NVIDIA_API_KEY` |
| Ollama | Open models running on this computer. Free and private, but slow without a strong GPU. Run `ollama list` to see what is installed | none |

## What to compare first

Item 1 in BEFORE_MAIN_PROJECT.md is to choose the model with evidence. A
first round of four models, all on Cloudflare with the key we already have:

1. `@cf/meta/llama-4-scout-17b-16e-instruct` as the baseline
2. `@cf/google/gemma-4-26b-a4b-it` as the cheapest serious option
3. `@cf/zai-org/glm-5.3-flash` as a cheap option with vision
4. `@cf/moonshotai/kimi-k2.6` as the strongest open model

If we get an Anthropic key, add `claude-sonnet-5-5` as the commercial
reference.

Run the same decks with the same settings, three repeats each, and compare
pass rate, cost per passed slide, time, and which components each model
chooses. The runs CSV already has these numbers.

## Before running a model that is not in the shortlist

The lab only knows the price of the models in `providers.json`. For any other
model the cost shows as empty and cost per passed slide can not be compared.
Add the model to `providers.json` with its price from the tables above first.

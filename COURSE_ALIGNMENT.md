# Course Alignment

How SlideShift compares with the practices taught in the course, and what is
still missing. Written on 20 October 2026.

Sources: the lecture notes for C3 (Introduction to Agents), C4 (Agent Personas
and Thinking Mechanisms), C5 (Agent Tools), C5.1 (Would You Trust This
Agent?), C6 (Agent Memory), and the project announcement (`503N_798S.pdf` in
`project announcement/`), which lists what the final project is graded on.

## What we already do well

| Course practice | Where it comes from | SlideShift |
|---|---|---|
| Keep deterministic what should be deterministic | Announcement, agentic justification | Our design rule: the model plans, code renders, checks and fixes. Only four places call the model |
| Evaluator optimizer pattern | C3, workflow patterns | Generate, check, repair, and keep the better version |
| Structured output and validated schemas | C3 (prompt engineering as policy), announcement | JSON plans validated with Pydantic, components with fixed shapes |
| Low temperature for faithful tasks | C4, configuration (tutor at 0.2 to 0.4) | Default temperature is 0.2 |
| Max steps and tool gating | C3, best practices | `repair_loops`, and the run stops after repeated failed calls |
| Retries, timeouts and rate limits | Announcement, reliability | Retries on 408, 429 and 5xx errors, a 180 second timeout, and the provider's retry after header is respected |
| Log everything and track cost per success | C3 challenges, announcement AgentOps | Every run is saved with each attempt, tokens, latency, cost, cost per pass and error types, and exported to the runs CSV |
| Prompt injection defenses | Announcement, security | Rule 7 in the system prompt, everything escaped, pages in a sandboxed iframe, speaker notes off by default |
| Failures become regression tests | Announcement, evaluation | 192 tests, starting with the instructor's three failures |
| Failure matrix, threat model, baselines, held out set | Announcement, deliverables | `FAILURE_MATRIX.md`, `THREAT_MODEL.md` and `EVALUATION_PLAN.md` (with baselines and a held out third) |
| Problem first, not chat | Announcement, UI and UX | The lab is built around decks and checks, not a chatbot |

## Gaps, most important first

### 1. Agentic justification

C3 separates a workflow (a fixed path) from an agent (the model decides its
own path). Today SlideShift is mostly a workflow: prompt chaining with an
evaluator optimizer loop. The announcement says more agents do not mean a
better system, so this is not a weakness by itself, but the poster and the
report must say clearly what the model decides (grouping, components,
structure) and what stays fixed.

Option: a planner that picks one action per slide (keep text, crop figure,
read chart, write LaTeX) and hands the work to workers. This is the routing
or orchestrator and workers pattern from C3. Keep the list of actions small
and with no overlap, as C5 recommends.

### 2. Fallback model

The announcement lists fallbacks under reliability. Our README lists a
fallback model as not built. We now have several free providers, so a second
model to try after repeated failures is cheap to add and easy to measure.

### 3. Human approval is labelled but never given

AI added text is marked and listed for approval, but the lecturer has no way
to approve it, so the check only fails. The announcement asks for human
approval for consequential actions, and C5.1 was about exactly this. A real
approve or reject step for each AI item closes the gap, and the share of
approved items becomes evidence.

### 4. Memory

The announcement says that where memory is needed, we must define its scope,
lifetime, retrieval strategy and privacy. We need it once decks are processed
in batches. Our plan already matches the C6 best practices: short,
structured memory built by code from the validated plan, not written by the
model. It should be written down in those four terms.

Why no RAG: one deck fits in the context window, so retrieval adds risk
without a benefit. Say this in the report.

### 5. Tools and components

C5 is about function calling and tool schemas, and our model does not call
tools. This can be defended, because our components play the role of action
schemas, but the report must explain the choice. The other option is to let
the planner call real tools (see gap 1).

Built on 29 October 2026: the Use tools knob. In template and lesson mode the
model may call four tools with function schemas: check_output (our checks on
its draft), find_text (exact wording from the slides), read_figure (the text
inside a figure, and with figure mode rebuild the model decides which figures
are drawn again, which is also an answer to gap 1) and get_slide. Each tool
has its own switch, and Max tool calls bounds the loop, as C3 recommends. The
tools only read or check, so the design rule holds. Tests in
`tests/test_tools.py`. Still to do: the real Gemini runs with and without
tools, and the comparison.

### 6. Positive instructions

C4 says to frame instructions positively, because "do not do X" makes the
model focus on X. Our system prompt has several "do not" rules. Rewrite them
as what to do instead, and measure whether format failures drop.

Built on 27 October 2026: the Instruction style knob keeps both wordings
(original and positive) for every prompt, so the same decks can be run both
ways. Positive is the default. Tests in `tests/test_instruction_style.py`. Still to do: the real runs
and the comparison.

### 7. Few shot examples

C4 recommends examples for complex tasks. Our prompt shows the JSON shape of
each component but not one complete small plan. Llama 4 Scout often leaving
out component names may be exactly what an example fixes.

### 8. Reasoning effort as a variable

C4 says more thinking gives better answers at a higher cost. We use
reasoning models such as gpt oss, so compare low and high reasoning effort
on the same decks and report quality against cost.

### 9. Main project items the lab does not need

The announcement requires these for application projects:

* Authentication and authorization
* Least privilege access
* Protecting personal data that may appear in decks
* An interface contract between the Angular frontend and the FastAPI backend, with schemas, validation and error behavior

## Suggested order

1. Gaps 6 and 7: quick experiments with measurable results.
2. Gap 2: a small piece of code.
3. Gap 3: a real feature that makes the human control story stronger.
4. Gaps 1 and 4: mostly how we explain the design on the poster and in the report, together with the batching and memory work already planned.
5. Gap 9: when the main project is built.

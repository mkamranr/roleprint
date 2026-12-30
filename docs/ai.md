# Optional AI assistance

Roleprint works fully without AI. Profiles, resumes, templates, job matching, quality checks, cover letters
and exports are all rule-based. AI only adds **wording suggestions** that the user reviews and approves.

## 1. How it is switched on

AI is controlled at three levels, and all three must allow it:

| Level | Where | Default |
| --- | --- | --- |
| Installation | `AI_ENABLED` in `.env` (restart required) | `false` — no AI request is ever made |
| Policy | Admin Console → AI configuration | Offer AI to users: on · users may add own providers: `AI_ALLOW_USER_PROVIDERS` |
| User | Settings → AI assistance | Off until the user turns it on and consents for the selected provider |

When AI cannot be used, `GET /api/v1/ai/status` returns a `reason` that says exactly what is missing:
`AI_ENABLED=false` on the installation, switched off by an administrator, not turned on by the user (Settings →
AI assistance), a shared provider saved but not enabled, or no provider at all ("you can also add your own" when
personal providers are allowed). The AI tab of the resume editor (summary, bullets, job tailoring, country
review) shows this reason instead of the AI controls. Where AI buttons are hidden because AI is off for the
installation (cover letter *Improve with AI*, Application Pack *Interview prep*), administrators see a short
note with the reason.

## 2. Providers

Two adapters cover almost every model:

- **OpenAI-compatible (Chat Completions)**: OpenAI, OpenRouter, Groq, Together AI, Mistral, DeepSeek, and
  self-hosted servers such as **Ollama, LM Studio, vLLM and llama.cpp**.
- **Anthropic Messages API**.

Providers can be added in three places:

1. **Environment (installation default).** Set `AI_PROVIDER`, `AI_BASE_URL`, `AI_MODEL` and `AI_API_KEY`
   (optionally `AI_TIMEOUT_SECONDS`, `AI_MAX_OUTPUT_TOKENS` and `AI_REASONING`).
2. **Admin Console → Shared providers.** These are offered to every user. Admins can use local or
   private-network addresses.
3. **Settings → Your own providers.** Available when the admin allows it. Each user can add up to 5, either a
   personal API key or a model on their own machine.

Every form starts from a preset (OpenRouter, OpenAI, Anthropic, Groq, Together, Mistral, DeepSeek, Ollama,
LM Studio, other self-hosted), and every field can be edited. For OpenRouter, the model is the id shown on
OpenRouter, `vendor/model-name` (for example `openai/gpt-4o-mini`), and the base URL is
`https://openrouter.ai/api/v1`.

### Connection test

The **Test** button sends one tiny request through the server with the saved settings (nothing from the
user's profile; not counted against quotas) and shows:

- whether the model answered in the expected JSON format, or the exact error and its code;
- the model the provider reported, the response time and a short excerpt of the reply;
- whether the model used reasoning / thinking, with the number of reasoning tokens when the provider reports it;
- token usage (in / out);
- every adjustment Roleprint had to make to get an answer (see below);
- a tip when the test took over 10 seconds or the model reasoned: real requests are 10–20× larger, so keep the
  timeout well above the test time or lower the Reasoning level;
- for a provider that is saved but not enabled, a note that it is not offered to users (or not used) yet.

### Reasoning / thinking

Each provider has a **Reasoning / thinking** setting for reasoning models (Claude with thinking, OpenAI
o-series and GPT-5, DeepSeek-R1, Qwen and similar). Plain models ignore it.

| Setting | What is sent | Extra output room |
| --- | --- | --- |
| Automatic (default) | A low level where the endpoint supports it: Anthropic `output_config.effort: low`, OpenAI reasoning models `reasoning_effort: low`, OpenRouter `reasoning: {effort: low}`; nothing elsewhere | +6000 tokens |
| Off | Anthropic `thinking: {type: disabled}` (with effort `low`); OpenRouter `reasoning: {enabled: false}`; nothing elsewhere (OpenAI reasoning models get `low`, their lowest level here) | +2000 |
| Low / Medium / High | That level (`output_config.effort`, `reasoning_effort`, or OpenRouter's `reasoning.effort`) | +4000 / +10000 / +20000 |

Thinking tokens count towards the output limit, so the limit sent is *Max output tokens* plus the room above.
Only tokens actually used are billed. If requests time out, choose **Off**, a faster model, or a longer timeout
(up to 300 s; reasoning models may need 90–180 s). `AI_REASONING` sets the level for the installation-default
provider.

### Compatibility adjustments

Endpoints differ in what they accept, so a request rejected with HTTP 400 is repeated with the parameter the
error names changed, and each change is reported by the connection test:

- **OpenAI-compatible** (up to six retries): OpenAI reasoning models (`o1`, `o3`, `o4-mini`, `gpt-5*`, also as
  `openai/…`) get `max_completion_tokens` and no temperature. On a 400, Roleprint drops `temperature`, drops
  the reasoning level, switches `max_tokens` ↔ `max_completion_tokens`, falls back to the plain answer limit if
  the model has a smaller output limit, then steps the output format down from a JSON schema
  (`response_format: json_schema`, non-strict) to JSON mode (`json_object`) to a JSON instruction in the prompt.
- **Anthropic:** on a 400, Roleprint drops what the error names (disabled thinking, which some models do not
  allow, so the lowest effort is used instead; the effort setting, for older models; or temperature, for newer
  ones) and tries again. JSON is requested in the prompt.

Replies are read tolerantly: `<think>`, `<thinking>` and `<reasoning>` blocks (including a dangling closing tag
when the opening one was cut off), Markdown code fences and text around the JSON are ignored, and the outermost
`{…}` is used. Reasoning is detected from `reasoning_content` / `reasoning` fields,
`usage.completion_tokens_details.reasoning_tokens`, `<think>` tags or Anthropic thinking blocks.

### Errors

| Code | Meaning |
| --- | --- |
| `ai_timeout` | The model did not finish within the timeout, often a reasoning model thinking for long. Set Reasoning to Off or Low, choose a faster model, or raise the timeout. |
| `ai_unreachable` | Network, DNS or connection failure. Check the base URL and that the server is running and reachable. |
| `ai_model_not_found` | HTTP 404. Check the base URL and model name. |
| `ai_auth_failed` | The API key was rejected. |
| `ai_truncated` | The reply was cut short (while thinking, when reasoning was detected). Lower the Reasoning level or raise *Max output tokens*. |
| `ai_refused` | The provider declined the request. |
| `ai_invalid_output` | The reply did not match the expected JSON shape; nothing was used. |

### Examples

| Setup | Type | Base URL | Model | Key |
| --- | --- | --- | --- | --- |
| OpenRouter | OpenAI-compatible | `https://openrouter.ai/api/v1` | `openai/gpt-4o-mini` (any OpenRouter id) | yes |
| OpenAI | OpenAI-compatible | `https://api.openai.com/v1` | `gpt-4o-mini` | yes |
| Anthropic | Anthropic | `https://api.anthropic.com` | model id from your provider console | yes |
| Ollama on the Docker host | OpenAI-compatible | `http://host.docker.internal:11434/v1` | `llama3.1:8b` | no |
| Ollama in local dev (no Docker) | OpenAI-compatible | `http://localhost:11434/v1` | `qwen2.5:7b` | no |
| LM Studio | OpenAI-compatible (JSON mode off) | `http://host.docker.internal:1234/v1` | model id shown in LM Studio | no |
| vLLM / llama.cpp server | OpenAI-compatible | `http://<host>:<port>/v1` | served model name | optional |

**Tips for local models**

- Instruction-tuned models of 7B parameters or more give the best structured output.
- On CPU-only machines, raise the timeout to 120–300 s.
- "JSON mode" is requested when enabled (a JSON schema first, then plain JSON mode). If a server rejects it,
  Roleprint falls back automatically, ending with the JSON instruction in the prompt.
- Inside Docker, `localhost` means the API container itself. Use `host.docker.internal`; the Compose file maps
  it on Linux too.

## 3. Security model

- **Keys never reach the browser.** They are encrypted at rest with a key derived from `APP_ENCRYPTION_KEY`.
  After saving, only a masked hint such as `••••1234` is shown. If `APP_ENCRYPTION_KEY` changes, stored keys
  can no longer be decrypted and must be entered again.
- **Endpoint checks (SSRF).**
  - Only `http(s)` URLs without credentials or query strings are accepted.
  - Link-local and metadata addresses (`169.254.0.0/16`, `fe80::/10`) are always refused.
  - Loopback and private addresses are refused for users' own providers unless
    `AI_ALLOW_PRIVATE_ENDPOINTS=true`. Admin providers may always use them.
  - Plain `http` is only allowed for private/loopback hosts.
  - Redirects are not followed.
  - The address is checked again on every request.
- **Consent.** Before the first request to a provider, the user sees which provider and model will receive
  data and what is sent, then explicitly agrees. Switching provider asks again. Consent can be withdrawn in
  Settings.
- **Minimal data and redaction.**
  - Each action sends only what it needs, such as one entry's bullets or the summary with headline facts.
  - Raw job descriptions are never sent: only extracted requirement lines and their match status.
  - With redaction on (the default), name, email, phone and location are replaced with tokens and restored in
    the reply.
  - "What will be sent?" shows the exact payload.
- **Prompt-injection resistance.**
  - All user and job-posting text is placed in a JSON `<data>` block.
  - The fixed system prompt tells the model to treat that block as untrusted material and to ignore
    instructions inside it.
  - Requirements the profile does not support are passed as `do_not_claim`.
- **Strict output.**
  - Replies must be one JSON object matching a Pydantic schema with `extra="forbid"`.
  - Anything else is rejected (`ai_invalid_output`) and nothing is used.
- **Factuality guard.** Every suggestion is compared with its source. New numbers, skill/tool names not in the
  source, expertise claims ("expert", "world-class"…) and removed `[placeholders]` are flagged. Flagged
  suggestions start unselected. On apply, the server re-checks the final text, including the user's own
  edits, and refuses to save anything flagged (`unconfirmed_facts`) unless the user ticks "every number, skill
  and claim is true". The UI asks for the same confirmation whenever a suggestion was edited.
- **Approval and history.** Suggestions change nothing until applied. Applying checks that the original text
  is unchanged, creates a new resume version (`source_type = ai`) and writes an audit event.
- **Failures never block manual work.** Timeouts, auth errors, unreachable servers, cut-short and invalid
  replies return a clear error (see *Errors* above) and leave documents untouched.
- **Logging.**
  - `ai_usage` stores provider type, model, action, status, token counts and duration.
  - Audit events store the same metadata.
  - Prompts, replies and keys are never stored or logged.

## 4. Actions

| Action | Where | Result |
| --- | --- | --- |
| Improve summary | Resume editor → AI tab | Rewritten summary (review, edit, apply) |
| Improve bullets | Resume editor → AI tab | Per-bullet rewordings |
| Tailor to a job | Resume editor → AI tab | Rewordings that surface requirements the profile already supports |
| Country review | Resume editor → AI tab | Advisory tips (nothing is applied) |
| Improve cover letter | Cover letter editor → *Improve with AI* | Per-paragraph rewordings; placeholders preserved |
| Interview prep | Application Pack → *Interview prep* | Likely questions, with honest preparation for gaps |

## 5. Quotas and monitoring

- **Quotas.** Limits per user per day and per installation per day are set in the Admin Console; the initial
  values come from `AI_USER_DAILY_LIMIT` and `AI_GLOBAL_DAILY_LIMIT`. There is also a burst limit of 10
  requests per minute per user.
- **Monitoring.** The Admin Console shows today's requests by action and status, plus token totals. All
  `ai.*` events appear in the audit log.

## 6. API (for integrators)

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/ai/status` | Availability, `reason` / `reason_code` (what is missing), providers, selected provider, consent, usage |
| PATCH | `/api/v1/ai/preferences` | `{provider_ref, enabled, redact_contact}` |
| POST/DELETE | `/api/v1/ai/consent` | Give / withdraw consent for the selected provider |
| GET/POST/PATCH/DELETE | `/api/v1/ai/providers[/{id}]` | The user's own providers (incl. `reasoning`: `auto`, `off`, `low`, `medium`, `high`); `POST …/{id}/test` returns `ok`, `message`, `details` |
| POST | `/api/v1/ai/preview/{action}` | Exact payload, no provider call |
| POST | `/api/v1/ai/actions/{action}` | Run `summary`, `bullets`, `tailor`, `country`, `cover_letter`, `interview` |
| POST | `/api/v1/ai/apply/resume/{id}` | Apply approved resume changes (`confirm_flagged` required for flagged text) |
| POST | `/api/v1/ai/apply/cover-letter/{id}` | Apply approved paragraph changes |
| GET/PATCH | `/api/v1/admin/ai/policy` | Admin policy and quotas |
| GET/POST/PATCH/DELETE | `/api/v1/admin/ai/providers[/{id}]` | Shared providers; `POST …/{id}/test` |
| GET | `/api/v1/admin/ai/usage` | Today's usage summary |

# TokenMeter Python SDK

Drop-in replacement for the OpenAI Python client with **automatic cost tracking, smart routing, and budget alerts**.

## Installation

```bash
pip install tokenmeter
```

## Quick Start

Change **one line** of code:

```python
# Before
from openai import OpenAI

# After
from tokenmeter import OpenAI

client = OpenAI()  # Uses TOKENMETER_API_KEY env var

response = client.chat.completions.create(
    model="gpt-4.1",
    messages=[{"role": "user", "content": "Hello!"}],
)

print(response.choices[0].message.content)
print(f"Cost: ${response.tm_cost_usd}")       # ← cost tracking
print(f"Latency: {response.tm_latency_ms}ms") # ← latency tracking
print(f"Provider: {response.tm_provider}")     # ← which provider was used
```

## Streaming

```python
from tokenmeter import OpenAI

client = OpenAI()

stream = client.chat.completions.create(
    model="gpt-4.1",
    messages=[{"role": "user", "content": "Write a poem"}],
    stream=True,
)

for chunk in stream:
    if chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)
```

## Cost Attribution

Tag requests with team and feature for cost breakdowns:

```python
response = client.chat.completions.create(
    model="gpt-4.1",
    messages=[{"role": "user", "content": "Summarize this document"}],
    tm_team="search",
    tm_feature="auto-summarize",
)
```

## Smart Routing

Override the routing mode per request:

```python
# Use the cheapest model that can handle this query
response = client.chat.completions.create(
    model="gpt-4.1",
    messages=[{"role": "user", "content": "What is 2+2?"}],
    tm_routing_mode="cost-optimized",  # Routes to gpt-4.1-nano
)
```

## Export dashboard requests

Set `TOKENMETER_API_KEY` for your dashboard and `TOKENMETER_BASE_URL` for your proxy. The export command requires a TokenMeter key even when `OPENAI_API_KEY` is set.

```sh
tokenmeter export --format csv --period 7d --team search > search.csv
tokenmeter export --format json --provider openai > requests.json
```

The default period is `24h`. Other choices are `1h`, `7d`, `30d` and `90d`. Filter by `--team`, `--feature`, `--provider` or `--model` (the routed model). The current dashboard keeps recent requests in memory and returns at most 100 rows. If the summary counts more requests than it returns, the CLI exits with an error before writing any rows. Narrow the period or filters and retry.

Each row includes the requested and routed model, token counts, estimated `cost_usd`, status and cache flag. API key IDs, error text and request metadata stay out of the export. CSV prefixes formula-like text with an apostrophe. JSON preserves the original values.

For an optional price comparison, use the model that served each request. This [jq](https://jqlang.org/) example selects successful, non-streaming OpenAI requests and drops proxy cache hits. Use it only for text traffic you know had **no provider prompt caching**. The dashboard's `cached` flag cannot tell you how many input tokens the provider discounted.

```sh
jq '{requests: [.[] | select(.provider == "openai" and .status == "success"
  and .cached == false and .stream == false and .total_tokens > 0)
  | {model: .routed_model, input: .prompt_tokens, output: .completion_tokens}]}' requests.json > usage.json
```

The sample omits TokenMeter's cost estimates so a pricing tool can apply its own rates. For example, [reduce-ai-costs](https://github.com/cheaper-inference/reduce-ai-costs) compares list prices with Cheaper Inference's rates. To work offline with a local catalog snapshot, run `reduce-ai-costs --usage usage.json --catalog prices.json` in a directory containing only those files. The CLI also scans the working directory.

## Configuration

| Environment Variable | Default | Description |
|---|---|---|
| `TOKENMETER_API_KEY` | — | Your TokenMeter API key (`tm_...`) |
| `TOKENMETER_BASE_URL` | `http://localhost:8000` | TokenMeter proxy URL |
| `OPENAI_API_KEY` | — | Fallback if TOKENMETER_API_KEY not set |

## License

MIT

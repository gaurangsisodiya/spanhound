# spanhound

**An AI agent that finds which service caused an outage.** Give it an alert and a time window. It queries OpenTelemetry traces in ClickHouse, names the service that broke, and backs the answer with quotes checked against real query output.

**Stack:** Python, OpenTelemetry, ClickHouse, SQL, LLM tool calling, pytest

**Also an agent skill:** [spanhound on Agensi](https://www.agensi.io/skills/spanhound-find-which-service-broke-from-otel-traces) is a free version for Claude Code and other coding agents. It needs no model API key, because your own agent does the reasoning. The results below come from the original agent in this repo.

![spanhound investigating a payment outage in the terminal](docs/demo.gif)

*Checkout fails because its call to payment gets no answer. Payment left no trace of the failure, and the agent still names payment. The model's wait of about 30 s is cut from the recording.*

## Results

| Evaluation | Faults found | False alarms | Correct, with every quote verified | Mean time |
|---|---:|---:|---:|---:|
| [Live fault injection](results/live_eval_20261112T192128Z.md), 24 runs | **18/18** | **0/6** | 22/24 | 61 s |
| [Replay of saved incidents](results/eval_20261110T210725Z.md), 27 runs | **21/21** | **0/6** | 26/27 | 42 s |

Tested on the [OpenTelemetry demo shop](https://github.com/open-telemetry/opentelemetry-demo) (about 15 microservices) with six kinds of injected fault, using gpt-oss-120b at temperature 0. "False alarms" counts healthy runs where the agent blamed a service.

**The first live run looked very different.** It raised [false alarms in 5 of 6 healthy runs](results/live_eval_20261112T161037Z.md), and the "payment unreachable" fault never took effect. The load generator's own errors looked like faults, and the cart service stayed slow for minutes after its fault was switched off. I excluded the load generator from the tools, made each run wait for a quiet system, and added a check that the payment fault can be switched on. The next full run had 0 false alarms in 6.

## How it works

```mermaid
flowchart LR
    shop["OTel demo shop<br/>+ load generator"] --> col["OTel Collector"]
    col --> ch[("ClickHouse<br/>traces and logs")]
    ch --> tools["Four read-only SQL tools"]
    tools <-->|"one tool call per reply"| agent["LLM agent loop"]
    agent --> check["Grounding check:<br/>every quote must match tool output"]
    check --> report["JSON report:<br/>service, cause, evidence, confidence"]
```

| Tool | Question it answers |
|---|---|
| `error_origins` | Where did the errors start? |
| `slow_operations` | Which operation is slow by itself, not just waiting on another service? |
| `error_logs` | What did the services log? |
| `get_trace` | What happened in one request? |

Each tool is a parameterised SQL file in [queries/](queries/), run as a read-only database user. Each investigation has a limit of 8 tool calls and 60,000 tokens. The live runs averaged 1.5 calls and 4,432 tokens.

## Quickstart

You need Docker, [uv](https://docs.astral.sh/uv/) and Python 3.12+.

**Without an API key:** run the tests, which check the SQL tools against saved incidents and the agent loop against a fake model.

```bash
git clone https://github.com/gaurangsisodiya/spanhound.git
cd spanhound
uv sync
infra/start_clickhouse.sh     # replaces any container named "clickhouse"
uv run pytest -q
```

**With a [Together](https://www.together.ai/) API key:** investigate a saved payment outage. This makes paid model calls.

```bash
echo "TOGETHER_API_KEY=..." > .env
export SPANHOUND_MODEL=zai-org/GLM-5.3-Flash
uv run python scripts/load_fixture.py paymentFailure
SPANHOUND_CH_DATABASE=otel_test uv run python scripts/investigate.py \
  --alert "Customers report that checkout fails" \
  --start "2026-11-10 15:52:00" --end "2026-11-10 15:54:00"
# expected: "suspected_service": "payment"
```

> **Model note:** every result above used `openai/gpt-oss-120b`, which Together retired from serverless on 2026-12-09. GLM-5.3-Flash is the suggested replacement, but the agent hasn't been evaluated on it yet, so its answers may differ.

The report covers [replaying all the incidents](docs/report.md#offline-path) and [injecting faults into the live shop](docs/report.md#live-path).

## What I learned

- **The model invents evidence.** gpt-oss-120b sometimes wrote tool calls and their results in one reply, and once blamed a service that doesn't exist. The agent now runs only the first call and checks every quote against real output.
- **The deepest error isn't always the cause.** When a service is unreachable, the last error sits in its caller. The tools flag calls that got no answer, so the agent blames the service that was called.
- **Rank by self time, not total time.** By total time, every caller looks as slow as the service it waits on.
- **Don't let the model decide what "slow" means.** With the same evidence it gave different answers, so a fixed 1,000 ms threshold now lives in the tool.

## Limitations

- It's a small sample: 3 live runs per fault type, on a demo shop, with one fault at a time.
- I knew the six fault types while writing the tools and the prompt, so the live test uses new traffic but no new kinds of failure.
- All results come from one model on one provider.

More in the [full list](docs/report.md#limitations) and the [decision log](DECISIONS.md).

## Project layout

| Path | What's there |
|---|---|
| [src/spanhound/](src/spanhound/) | Agent loop, tools and grounding check |
| [queries/](queries/) | One SQL file per tool |
| [eval/](eval/) | Incident replay and live fault injection |
| [fixtures/](fixtures/) | Saved incidents |
| [results/](results/) | Every committed evaluation |
| [docs/report.md](docs/report.md) | Full write-up |

MIT licensed. Built by [Gaurang Sisodiya](https://github.com/gaurangsisodiya).

# LLM eval and cost guard

## Can public routing happen accidentally?

The local model alias is the default. A public-free request requires explicit server opt-in. The FastAPI service redacts common email and phone patterns and caps the output request at 512 tokens before forwarding to LiteLLM.

**Path:** caller → POST /v1/chat/completions → policy checks → LiteLLM → model.

Run `python bench/run_all.py` from the root. The regression suite exercises public denial and local request forwarding with a fixture upstream. [Results](../../artifacts/portfolio-bench.json)

The [live local-model run](../../artifacts/live-inference-eval.json) completed ten prompts on Oracle ARM with zero paid API calls. Seven outputs matched the requested word exactly. The p95 latency was 2,279.8 ms. The result measures the current small local model's behavior and keeps the three mismatches visible.

The proxy now forwards an explicit JSON-object response format. A separate [ten-prompt structured-output regression](../../artifacts/json-schema-eval.json) required a single string-valued `label` key and the expected value. All ten responses passed both checks; the latest ARM replay measured 516.04 ms p95. This is a narrow, reproducible schema test, not evidence of general reasoning quality.

An [injected local outage](../../artifacts/local-fallback.json) routed an unreachable primary to local Ollama and returned a valid response in 202.47 ms on the latest replay. This checks the LiteLLM fallback mechanism without cloud credentials.

**Phase 2:** external free-provider failover, richer PII policies, broader quality evals and spend reservations. No cloud inference keys were configured for this run.

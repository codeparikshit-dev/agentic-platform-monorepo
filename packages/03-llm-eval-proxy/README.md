# LLM eval and cost guard

## Can public routing happen accidentally?

The local model alias is the default. A public-free request requires explicit server opt-in. The FastAPI service redacts common email and phone patterns and caps the output request at 512 tokens before forwarding to LiteLLM.

**Path:** caller → POST /v1/chat/completions → policy checks → LiteLLM → model.

Run `python bench/run_all.py` from the root. The regression suite exercises public denial and local request forwarding with a fixture upstream. [Results](../../artifacts/portfolio-bench.json)

**Phase 2:** live free-provider failover, richer PII policies, spend reservations and model-quality routing evals.

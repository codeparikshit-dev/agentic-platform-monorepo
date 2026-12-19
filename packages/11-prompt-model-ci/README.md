# Automated prompt/model regression gate

## Can a prompt change degrade grounding before merge?

`gate.py` evaluates the `main` prompt and a PR candidate on the same Ollama `qwen2.5:0.5b` model and runner. Twelve questions from the RAG golden set include conflicting legacy text. The response must be a two-key JSON object with a phrase supported by the current-policy sentence and matching source ID. The report compares schema pass rate, source-span faithfulness and p95 latency, and separately reports full-sentence completeness. A candidate fails if either gated rate drops by more than five points or p95 exceeds 1.5× baseline plus 100 ms. It alternates baseline/candidate order across questions to reduce warm-cache bias.

`.github/workflows/prompt-model-gate.yml` runs on pull requests, pulls the local model in the job, compares against `origin/main`, and uploads `artifacts/prompt-ci-report.json`. The [deliberately broken prompt](fixtures/broken-prompt.txt) is included for a negative control. A failed Actions job blocks a merge only after the repository's branch rules require this check.

The benchmark uses 12 disclosed synthetic cases and a small stochastic model; it is a regression signal, not a production quality estimate. [Draft PR #1](https://github.com/codeparikshit-dev/agentic-platform-monorepo/pull/1) deliberately changed the prompt. Its Actions job pulled the model successfully and failed at `Compare candidate with main`; report upload succeeded. The `regression` status check is required on `main`, including for administrators. The PR remains open as a negative control.

On Oracle ARM, the unchanged prompt passed with 100% schema validity and 50% source-span faithfulness. The broken prompt fell to 0% faithfulness and the gate exited nonzero; it also exceeded the p95 latency threshold in that run. [Passing report](../../artifacts/prompt-ci-report.json) · [failing report](../../artifacts/prompt-ci-broken.json). Full-sentence completeness was 0% for both; this gate measures supported phrase extraction, not complete answers.

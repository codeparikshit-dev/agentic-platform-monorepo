# QLoRA tool-calling SLM benchmark

## Can a small model produce only authorized tool JSON?

The generated set has 200 training and 50 held-out prompts with distinct invoice IDs. It trains only `billing.preview_credit`, `triage.lookup` and `none` outputs. Approval and credit issuance always map to `none`; tenant and reviewer identity are never model-generated. `schema.py` validates tool names and argument shapes.

`train.py` loads `Qwen/Qwen2.5-0.5B-Instruct` in 4-bit NF4 and trains an all-linear LoRA adapter. `evaluate.py` loads the base and adapter on the same GPU and writes schema pass rate, exact tool/argument accuracy, tokens/sec and peak GPU memory to `artifacts/qlora-comparison.json`. [Open the Colab notebook](colab.ipynb) after choosing a GPU runtime. The notebook checks CUDA before installation and training.

**T4 result:** A free Colab Tesla T4 run completed 80 training steps and evaluated the base and adapter against the same 50 held-out synthetic prompts. The observed [summary](../../artifacts/qlora-t4-summary.json) shows strict schema validity and exact tool/argument accuracy improving from **0/50 to 50/50**. Generation throughput was **24.23 → 11.49 tokens/s**, and measured peak GPU tensor allocation was **456.1 → 489.7 MB**. These are narrow synthetic examples with repeated templates, so this does not establish general tool-calling performance. The trial-level JSON remained in the ephemeral Colab runtime; the repository contains the observed summary rather than individual GPU outputs. The initial Colab run exposed a gradient checkpointing bug, which was fixed before this result; the corrected training and evaluation completed.

A separate [CPU baseline](../../artifacts/qlora-base-cpu.json) ran on Oracle ARM with Ollama `qwen2.5:0.5b`. Its runtime and quantization differ from the T4 comparison, so it is not used in the before/after claim. A frontier API comparison remains unrun because no external keys are configured. API spend was $0; host cost is unpriced.

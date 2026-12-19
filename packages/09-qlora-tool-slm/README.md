# QLoRA tool-calling SLM benchmark

## Can a small model produce only authorized tool JSON?

The generated set has 200 training and 50 held-out prompts with distinct invoice IDs. It trains only `billing.preview_credit`, `triage.lookup` and `none` outputs. Approval and credit issuance always map to `none`; tenant and reviewer identity are never model-generated. `schema.py` validates tool names and argument shapes.

`train.py` loads `Qwen/Qwen2.5-0.5B-Instruct` in 4-bit NF4 and trains an all-linear LoRA adapter. `evaluate.py` loads the base and adapter on the same GPU and writes schema pass rate, exact tool/argument accuracy, tokens/sec and peak GPU memory to `artifacts/qlora-comparison.json`. [Open the Colab notebook](colab.ipynb) after choosing a GPU runtime. The notebook checks CUDA before installation and training.

**Verification boundary:** dataset generation and schema validation passed locally. A [CPU baseline](../../artifacts/qlora-base-cpu.json) ran on Oracle ARM with the Ollama `qwen2.5:0.5b` quantization: 0/50 strict schema-valid calls and 0/50 correct arguments. This diagnostic uses a different runtime and quantization from the planned GPU comparison, so it is not a before/after benchmark. No adapter or same-GPU result has been produced yet. The local 940MX has 4 GB VRAM; a free Colab GPU session is needed for the planned QLoRA run. Free GPU availability and runtime limits are outside this repo's control. A frontier API comparison also remains unrun because no external keys are configured.

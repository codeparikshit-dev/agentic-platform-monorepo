# GPU Inference Capacity Lab

Which backend handles this small model faster on the same GPU? [The reproducible benchmark](benchmark.py) runs 32 synthetic prompts through Transformers and vLLM on a Tesla T4, with offline batch sizes 1, 4 and 8. Both use `Qwen/Qwen2.5-0.5B-Instruct`, float16 and a 32-token output cap.

## Observed T4 result

| Batch | Transformers p95 batch | vLLM p95 batch | Transformers output tok/s | vLLM output tok/s |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 344.18 ms | 986.05 ms | 21.17 | 16.71 |
| 4 | 365.85 ms | 1017.63 ms | 67.21 | 39.23 |
| 8 | 356.76 ms | 1061.03 ms | 77.67 | 53.82 |

See the [observed summary](../../artifacts/gpu-capacity-summary.json). Transformers won every tested throughput and p95 comparison for this small model and workload. That is the result of this measurement, not a general claim about vLLM. Colab executed the notebook and `benchmark.py` successfully on a free T4. The per-batch JSON was generated and visible in the Colab session, but it was not archived in the repo; the committed summary is labeled accordingly.

## Reproduce

Open [the Colab notebook](colab.ipynb), select a GPU runtime and run all cells. It installs vLLM from PyPI, clones this repo, runs the benchmark and downloads `gpu-capacity-trials.json`. Free Colab GPU availability varies. The script exits without writing a comparison when no GPU is available.

## Scope

Batch completion and aggregate output tokens per second were measured. The batches complete sequentially. The run does not measure HTTP request concurrency, time to first token, queue overload, answer quality or a service-level SLO. GPU infrastructure cost is unpriced; paid model API spend was $0.

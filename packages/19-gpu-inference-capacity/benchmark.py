"""Same-model, same-GPU batch capacity comparison; writes every trial."""
import argparse
import gc
import json
import platform
from pathlib import Path
import statistics
import subprocess
import time

MODEL="Qwen/Qwen2.5-0.5B-Instruct"
PROMPTS=[f"Return exactly the word {word}." for word in (
    "amber","violet","cobalt","cedar","maple","river","stone","cloud",
    "ocean","forest","copper","silver","winter","summer","spring","autumn",
    "orchid","falcon","tiger","eagle","planet","comet","galaxy","nebula",
    "harbor","island","desert","valley","meadow","canyon","summit","garden")]


def gpu_memory():
    raw=subprocess.check_output(["nvidia-smi","--query-gpu=memory.used","--format=csv,noheader,nounits"],text=True)
    return int(raw.splitlines()[0])


def summarize(trials):
    by={}
    for batch in (1,4,8):
        rows=[x for x in trials if x["batch_size"]==batch]
        lat=sorted(x["batch_completion_ms"] for x in rows)
        by[str(batch)]={"batches":len(rows),"requests":sum(x["requests"] for x in rows),
                       "p50_batch_completion_ms":round(statistics.median(lat),2),
                       "p95_batch_completion_ms":lat[int(.95*(len(lat)-1))],
                       "output_tokens_per_second":round(sum(x["output_tokens"] for x in rows)/
                         (sum(x["batch_completion_ms"] for x in rows)/1000),2)}
    return by


def transformers_trials():
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    tokenizer=AutoTokenizer.from_pretrained(MODEL)
    tokenizer.padding_side="left"
    if tokenizer.pad_token is None:tokenizer.pad_token=tokenizer.eos_token
    model=AutoModelForCausalLM.from_pretrained(MODEL,torch_dtype=torch.float16).to("cuda").eval()
    trials=[]
    for batch in (1,4,8):
        for start in range(0,len(PROMPTS),batch):
            prompts=PROMPTS[start:start+batch]
            formatted=[tokenizer.apply_chat_template([{"role":"user","content":p}],tokenize=False,add_generation_prompt=True)
                       for p in prompts]
            inputs=tokenizer(formatted,return_tensors="pt",padding=True).to("cuda")
            torch.cuda.synchronize()
            before=time.perf_counter()
            with torch.no_grad():
                output=model.generate(**inputs,max_new_tokens=32,do_sample=False,pad_token_id=tokenizer.pad_token_id)
            torch.cuda.synchronize()
            elapsed=round((time.perf_counter()-before)*1000,2)
            generated=output[:,inputs["input_ids"].shape[1]:]
            tokens=sum(int((row!=tokenizer.pad_token_id).sum()) for row in generated)
            trials.append({"batch_size":batch,"requests":len(prompts),"batch_completion_ms":elapsed,
                           "output_tokens":tokens,"prompt_offset":start})
    allocated=round(torch.cuda.max_memory_allocated()/1024**2,2)
    del model,tokenizer
    gc.collect();torch.cuda.empty_cache()
    return trials,allocated


def vllm_trials():
    from vllm import LLM,SamplingParams
    llm=LLM(model=MODEL,dtype="half",max_model_len=512,gpu_memory_utilization=.55,enforce_eager=True)
    params=SamplingParams(temperature=0,max_tokens=32)
    trials=[]
    for batch in (1,4,8):
        for start in range(0,len(PROMPTS),batch):
            prompts=PROMPTS[start:start+batch]
            messages=[[{"role":"user","content":p}] for p in prompts]
            before=time.perf_counter()
            output=llm.chat(messages,sampling_params=params,use_tqdm=False)
            elapsed=round((time.perf_counter()-before)*1000,2)
            tokens=sum(len(item.outputs[0].token_ids) for item in output)
            trials.append({"batch_size":batch,"requests":len(prompts),"batch_completion_ms":elapsed,
                           "output_tokens":tokens,"prompt_offset":start})
    memory=gpu_memory()
    del llm
    gc.collect()
    return trials,memory


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",default="/content/gpu-capacity-trials.json")
    args=p.parse_args()
    import torch,transformers
    if not torch.cuda.is_available():
        raise SystemExit("GPU unavailable; no GPU comparison is recorded")
    device=torch.cuda.get_device_name(0)
    baseline=gpu_memory()
    torch_trials,torch_allocated=transformers_trials()
    after_torch=gpu_memory()
    vllm_rows,vllm_memory=vllm_trials()
    import vllm
    result={"environment":{"gpu":device,"python":platform.python_version(),"torch":torch.__version__,
            "transformers":transformers.__version__,"vllm":vllm.__version__,"model":MODEL,
            "max_new_tokens":32,"precision":"float16","gpu_memory_baseline_mib":baseline},
            "method":"Offline batch execution of the same 32 synthetic prompts; batches 1/4/8. "
              "Each backend completes a batch before the next; this is not an HTTP-concurrency or TTFT measurement.",
            "transformers":{"summary":summarize(torch_trials),"raw_trials":torch_trials,
                "torch_peak_allocated_mib":torch_allocated,"nvidia_smi_after_run_mib":after_torch},
            "vllm":{"summary":summarize(vllm_rows),"raw_trials":vllm_rows,
                "nvidia_smi_during_model_loaded_mib":vllm_memory},
            "api_spend_usd":0,"infrastructure_cost_usd":None}
    Path(args.output).write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"gpu":device,"model":MODEL,"transformers":result["transformers"]["summary"],
                      "vllm":result["vllm"]["summary"]}))

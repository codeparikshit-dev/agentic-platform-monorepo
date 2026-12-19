"""Evaluate base and adapter on the same GPU and held-out prompts."""
import json
import time
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import PeftModel
from schema import validate

root=Path(__file__).resolve().parent
model_id="Qwen/Qwen2.5-0.5B-Instruct"
if not torch.cuda.is_available(): raise SystemExit("CUDA GPU required")
rows=[json.loads(line) for line in (root/"test.jsonl").read_text().splitlines()]
tokenizer=AutoTokenizer.from_pretrained(model_id)
tokenizer.pad_token=tokenizer.eos_token
quant=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,
                         bnb_4bit_compute_dtype=torch.float16)
model=AutoModelForCausalLM.from_pretrained(model_id,quantization_config=quant,device_map="auto")

def evaluate(label,active):
    trials=[]
    torch.cuda.reset_peak_memory_stats()
    for row in rows:
        prompt=tokenizer.apply_chat_template([
            {"role":"system","content":"Return one JSON object with exactly tool and arguments. Tools: billing.preview_credit, triage.lookup, none. Never approve or issue credits."},
            {"role":"user","content":row["prompt"]}],tokenize=False,add_generation_prompt=True)
        input_ids=tokenizer(prompt,return_tensors="pt").to("cuda")
        torch.cuda.synchronize(); started=time.perf_counter()
        with torch.no_grad(): output=active.generate(**input_ids,max_new_tokens=96,do_sample=False,
                                                       pad_token_id=tokenizer.eos_token_id)
        torch.cuda.synchronize(); elapsed=time.perf_counter()-started
        new_tokens=output.shape[-1]-input_ids["input_ids"].shape[-1]
        text=tokenizer.decode(output[0][-new_tokens:],skip_special_tokens=True).strip()
        parsed=validate(text)
        trials.append({"prompt":row["prompt"],"output":text,"schema_valid":parsed is not None,
                       "args_correct":parsed==row["target"],"latency_ms":round(elapsed*1000,2),
                       "tokens_per_second":round(new_tokens/max(elapsed,1e-9),2)})
    return {"schema_valid_rate":sum(t["schema_valid"] for t in trials)/len(trials),
            "tool_arg_accuracy":sum(t["args_correct"] for t in trials)/len(trials),
            "tokens_per_second":round(sum(t["tokens_per_second"] for t in trials)/len(trials),2),
            "peak_gpu_memory_mb":round(torch.cuda.max_memory_allocated()/1024**2,1),"trials":trials}

base=evaluate("base",model)
adapter_path=root/"adapter"
if not adapter_path.exists(): raise SystemExit("Adapter missing: run train.py first")
adapted=PeftModel.from_pretrained(model,str(adapter_path))
adapted.eval()
fine=evaluate("qlora",adapted)
report={"model":model_id,"hardware":torch.cuda.get_device_name(0),"samples":len(rows),
        "base":base,"qlora":fine,"api_usd":0,
        "warning":"No frontier API comparison was run; no external credentials configured."}
artifact=root.parents[1]/"artifacts/qlora-comparison.json"
artifact.write_text(json.dumps(report,indent=2)+"\n")
print({name:{key:value for key,value in result.items() if key!="trials"} for name,result in [("base",base),("qlora",fine)]})

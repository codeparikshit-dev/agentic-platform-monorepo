"""QLoRA on a CUDA GPU; produces adapter weights, never a merged base model."""
import json
from pathlib import Path
import torch
from torch.utils.data import Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, Trainer, TrainingArguments
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

root=Path(__file__).resolve().parent
model_id="Qwen/Qwen2.5-0.5B-Instruct"
if not torch.cuda.is_available(): raise SystemExit("CUDA GPU required for 4-bit QLoRA; run colab.ipynb")
rows=[json.loads(line) for line in (root/"train.jsonl").read_text().splitlines()]
tokenizer=AutoTokenizer.from_pretrained(model_id)
tokenizer.pad_token=tokenizer.eos_token

def prompt_text(prompt):
    return tokenizer.apply_chat_template([
        {"role":"system","content":"Return one JSON object with exactly tool and arguments. Tools: billing.preview_credit, triage.lookup, none. Never approve or issue credits."},
        {"role":"user","content":prompt}],tokenize=False,add_generation_prompt=True)

class ToolDataset(Dataset):
    def __len__(self): return len(rows)
    def __getitem__(self,index):
        row=rows[index]
        prefix=tokenizer(prompt_text(row["prompt"]),add_special_tokens=False)["input_ids"]
        completion=tokenizer(json.dumps(row["target"],separators=(",",":"))+tokenizer.eos_token,
                             add_special_tokens=False)["input_ids"]
        ids=(prefix+completion)[:256]
        return {"input_ids":ids,"labels":([-100]*len(prefix)+completion)[:len(ids)]}

def collate(batch):
    size=max(len(item["input_ids"]) for item in batch)
    return {"input_ids":torch.tensor([item["input_ids"]+[tokenizer.pad_token_id]*(size-len(item["input_ids"])) for item in batch]),
            "attention_mask":torch.tensor([[1]*len(item["input_ids"])+[0]*(size-len(item["input_ids"])) for item in batch]),
            "labels":torch.tensor([item["labels"]+[-100]*(size-len(item["labels"])) for item in batch])}

quant=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,
                         bnb_4bit_compute_dtype=torch.float16)
model=AutoModelForCausalLM.from_pretrained(model_id,quantization_config=quant,device_map="auto")
# This 0.5B model fits on a T4 without activation checkpointing. In the tested
# Colab stack, re-entrant checkpointing detached the first loss from LoRA grads.
model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=False)
model=get_peft_model(model,LoraConfig(r=16,lora_alpha=32,lora_dropout=0.05,target_modules="all-linear",
                                     bias="none",task_type="CAUSAL_LM"))
assert any(parameter.requires_grad for parameter in model.parameters()), "No trainable LoRA parameters"
args=TrainingArguments(output_dir=str(root/"adapter"),per_device_train_batch_size=1,
    gradient_accumulation_steps=8,max_steps=80,learning_rate=2e-4,fp16=True,
    logging_steps=10,save_strategy="no",report_to="none",remove_unused_columns=False)
trainer=Trainer(model=model,args=args,train_dataset=ToolDataset(),data_collator=collate)
trainer.train()
trainer.save_model(str(root/"adapter"))
tokenizer.save_pretrained(str(root/"adapter"))
print("Saved QLoRA adapter to",root/"adapter")

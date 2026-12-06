import argparse
import time
from pathlib import Path
import torch
from transformers import (
    AutoTokenizer, AutoModelForSeq2SeqLM,
    MarianTokenizer, MarianMTModel,
    M2M100Tokenizer, M2M100ForConditionalGeneration,
)

p = argparse.ArgumentParser()
p.add_argument('--profile', choices=['madlad', 'opus', 'm2m100'], required=True)
p.add_argument('--input', required=True)
p.add_argument('--output', required=True)
p.add_argument('--device', choices=['cpu', 'mps'], default='cpu')
a = p.parse_args()
if a.device == 'mps' and not torch.backends.mps.is_available():
    raise SystemExit('MPS requested but not available; no silent fallback')
text = Path(a.input).read_text(encoding='utf-8').strip()
if not text:
    raise SystemExit('Empty input')
t0 = time.perf_counter()
if a.profile == 'madlad':
    model_id = 'google/madlad400-3b-mt'
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForSeq2SeqLM.from_pretrained(model_id)
    text = '<2ru> ' + text
elif a.profile == 'opus':
    model_id = 'Helsinki-NLP/opus-mt-en-ru'
    tokenizer = MarianTokenizer.from_pretrained(model_id)
    model = MarianMTModel.from_pretrained(model_id)
else:
    model_id = 'facebook/m2m100_418M'
    tokenizer = M2M100Tokenizer.from_pretrained(model_id)
    tokenizer.src_lang = 'en'
    model = M2M100ForConditionalGeneration.from_pretrained(model_id)
inputs = tokenizer(text, return_tensors='pt', truncation=False)
if inputs['input_ids'].shape[-1] > 512:
    raise SystemExit('Smoke-test policy: input >512 tokens; split without truncation')
model = model.to(device=a.device, dtype=torch.float32).eval()
inputs = {key: value.to(a.device) for key, value in inputs.items()}
kwargs = {'max_new_tokens': 512, 'do_sample': False, 'num_beams': 1}
if a.profile == 'm2m100':
    kwargs['forced_bos_token_id'] = tokenizer.get_lang_id('ru')
with torch.inference_mode():
    output = model.generate(**inputs, **kwargs)
answer = tokenizer.decode(output[0], skip_special_tokens=True)
if not answer.strip():
    raise SystemExit('Empty generation')
Path(a.output).write_text(answer + '\n', encoding='utf-8')
if output.shape[-1] >= 512 and int(output[0, -1]) != tokenizer.eos_token_id:
    raise SystemExit('Potential output truncation; inspect saved output')
print({'model': model_id, 'device': a.device,
       'total_s_including_load': time.perf_counter()-t0})


import argparse
import json
import sys
import time
from pathlib import Path
from mlx_lm import load, generate
from mlx_lm.sample_utils import make_sampler

p = argparse.ArgumentParser()
p.add_argument('--model', required=True)
p.add_argument('--input', required=True)
p.add_argument('--output', required=True)
p.add_argument('--source', default='en')
p.add_argument('--target', default='ru')
p.add_argument('--max-tokens', type=int, default=768)
a = p.parse_args()
text = Path(a.input).read_text(encoding='utf-8').strip()
if not text or not 1 <= a.max_tokens <= 1024:
    raise SystemExit('Empty input or invalid output budget')
t0 = time.perf_counter()
model, tokenizer = load(a.model)
messages = [{'role': 'user', 'content': [{
    'type': 'text', 'source_lang_code': a.source,
    'target_lang_code': a.target, 'text': text,
}]}]
tokens = tokenizer.apply_chat_template(
    messages, tokenize=True, add_generation_prompt=True
)
if len(tokens) + a.max_tokens > 2048:
    raise SystemExit('Conservative 2048-token budget exceeded; split the input')
t1 = time.perf_counter()
answer = generate(model, tokenizer, prompt=tokens,
                  max_tokens=a.max_tokens, sampler=make_sampler(temp=0.0),
                  verbose=False)
if not answer.strip():
    raise SystemExit('Empty generation')
Path(a.output).write_text(answer + '\n', encoding='utf-8')
print(json.dumps({'model': a.model, 'prompt_tokens': len(tokens),
                  'load_and_prompt_s': t1-t0,
                  'generation_s': time.perf_counter()-t1,
                  'output_budget': a.max_tokens,
                  'note': 'Check output for truncation; this API returns text'},
                 ensure_ascii=False), file=sys.stderr)


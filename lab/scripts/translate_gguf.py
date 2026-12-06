import argparse
import json
import sys
import urllib.request
from pathlib import Path
from transformers import AutoTokenizer

PROFILES = {
    'index2': ('IndexTeam/Index-Translate-2B', 4096),
    'index9': ('IndexTeam/Index-Translate-9B', 4096),
    'hunyuan': ('tencent/Hunyuan-MT-7B', 4096),
    'chimera': ('tencent/Hunyuan-MT-Chimera-7B', 8192),
    'tower': ('Unbabel/TowerInstruct-7B-v0.2', 2048),
    'qwen2507': ('Qwen/Qwen3-30B-A3B-Instruct-2507', 4096),
}
p = argparse.ArgumentParser()
p.add_argument('--profile', choices=PROFILES, required=True)
p.add_argument('--input', required=True)
p.add_argument('--output', required=True)
p.add_argument('--candidates')
p.add_argument('--seed', type=int, default=42)
a = p.parse_args()
model_id, context = PROFILES[a.profile]
with urllib.request.urlopen('http://127.0.0.1:8080/v1/models', timeout=10) as response:
    model_list = json.load(response)
if a.profile not in {item.get('id') for item in model_list.get('data', [])}:
    raise SystemExit('Server alias does not match requested profile')
text = Path(a.input).read_text(encoding='utf-8').strip()
if not text:
    raise SystemExit('Empty source')
if a.profile.startswith('index'):
    content = '请将以下文本翻译为俄语，直接输出翻译结果，不要进行任何解释。\n\n' + text
elif a.profile == 'hunyuan':
    content = 'Translate the following segment into Russian, without additional explanation.\n\n' + text
elif a.profile == 'chimera':
    if not a.candidates:
        raise SystemExit('--candidates is required for Chimera')
    candidates = json.loads(Path(a.candidates).read_text(encoding='utf-8'))
    if not isinstance(candidates, list) or len(candidates) != 6 or not all(
        isinstance(x, str) and x.strip() for x in candidates
    ):
        raise SystemExit('Expected JSON array of six non-empty translations')
    content = (
        'Analyze the following multiple Russian translations of the English segment '
        'surrounded in triple backticks and generate a single refined Russian translation. '
        'Only output the refined translation, do not explain.\n\n'
        'The English segment:\n```' + text + '```\n\n'
        'The multiple Russian translations:\n' + '\n'.join(
            f'{i}. ```{candidate}```' for i, candidate in enumerate(candidates, 1)
        )
    )
elif a.profile == 'tower':
    content = 'Translate the following text from English into Russian.\nEnglish: ' + text + '\nRussian:'
else:
    content = ('Translate the following English technical text into Russian. '
               'Output only the translation. Preserve numbers, identifiers, references '
               'and placeholders exactly.\n\n' + text)
tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=False)
kwargs = {'enable_thinking': False} if a.profile.startswith('index') else {}
prompt = tokenizer.apply_chat_template(
    [{'role': 'user', 'content': content}],
    tokenize=True,
    add_generation_prompt=True,
    return_dict=False,
    return_tensors=None,
    **kwargs,
)
if not isinstance(prompt, list) or not all(isinstance(x, int) for x in prompt):
    raise SystemExit('Expected flat token ID list')
limit = 768
if len(prompt) + limit > context:
    raise SystemExit('Context budget exceeded; split source/candidates')
body = {'prompt': prompt, 'n_predict': limit, 'stream': False,
        'temperature': 0.0, 'seed': a.seed, 'cache_prompt': False}
if a.profile in ('hunyuan', 'chimera'):
    body.update(temperature=0.7, top_p=0.6, top_k=20, min_p=0.0, repeat_penalty=1.05)
request = urllib.request.Request(
    'http://127.0.0.1:8080/completion',
    data=json.dumps(body).encode('utf-8'),
    headers={'Content-Type': 'application/json'}, method='POST'
)
with urllib.request.urlopen(request, timeout=1800) as response:
    result = json.load(response)
Path(a.output + '.json').write_text(
    json.dumps({'source_model': model_id, 'profile': a.profile,
                'prompt_tokens': len(prompt), 'response': result},
               ensure_ascii=False, indent=2), encoding='utf-8'
)
answer = result.get('content', '')
if not answer.strip():
    raise SystemExit('Empty output; inspect response JSON')
Path(a.output).write_text(answer + '\n', encoding='utf-8')
if result.get('stopped_limit') or result.get('tokens_predicted', 0) >= limit:
    raise SystemExit('Potentially truncated output; result saved for inspection')
print(answer)


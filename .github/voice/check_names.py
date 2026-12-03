# Listens to every country-name clip with Whisper and lists the ones that don't sound like the country.
# Output: .github/voice/name_check.json  [{f, want, heard, score}] sorted worst first
import os, json, re, difflib, sys
from faster_whisper import WhisperModel
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
V = os.path.join(R, 'web', 'voice')
src = open(os.path.join(R, 'web', 'src.html'), encoding='utf8').read()
C = json.loads(src[src.find('const C=') + 8: src.find(';', src.find('const C='))])
NAME = {c[0]: c[1] for c in C}
man = json.load(open(os.path.join(V, 'voice.json'), encoding='utf8'))
ONLY = [x.strip() for x in os.environ.get('ONLY', '').split(',') if x.strip()]
files = []
for v, codes in man['n'].items():
    files += [('x_%s_%s' % (v, c), c) for c in codes]
for v in man.get('tv', {}).get('v', []):
    files += [('c_%s_%s' % (v, c), c) for c in NAME]
for v in man.get('tv', {}).get('v', []):
    files += [('tp_%s_%d' % (v, n), '#%d' % n) for n in range(man['tv']['max'] + 1)]
PRE = [x for x in os.environ.get('PRE', 'x_,c_,tp_').split(',') if x]
files = [x for x in files if any(x[0].startswith(p) for p in PRE)]
if ONLY: files = [x for x in files if x[1] in ONLY]
NS, SH = int(os.environ.get('NSHARD', '1')), int(os.environ.get('SHARD', '0'))
files = files[SH::NS]
files = [x for x in files if os.path.exists(os.path.join(V, x[0] + '.ogg'))]
print(len(files), 'clips'); sys.stdout.flush()
model = WhisperModel(os.environ.get('WM', 'small.en'), device='cpu', compute_type='int8')
norm = lambda s: re.sub(r'\s+', ' ', re.sub(r"[^a-z0-9 ]", ' ', s.lower().replace('&', ' and ').replace('saint', 'st').replace('st.', 'st'))).strip()
out = []
for i, (f, c) in enumerate(files):
    want = NAME[c] if not c.startswith('#') else ('zero points' if c == '#0' else 'one point' if c == '#1' else c[1:] + ' points')
    segs, _ = model.transcribe(os.path.join(V, f + '.ogg'), language='en', beam_size=5, vad_filter=False)
    heard = ' '.join(s.text for s in segs).strip()
    score = difflib.SequenceMatcher(None, norm(want), norm(heard)).ratio()
    out.append({'f': f, 'c': c, 'want': want, 'heard': heard, 'score': round(score, 3)})
    if i % 200 == 0: print(i, f, want, '->', heard, round(score, 2)); sys.stdout.flush()
out.sort(key=lambda x: x['score'])
json.dump(out, open(os.environ.get('OUTF', os.path.join(R, '.github', 'voice', 'name_check.json')), 'w', encoding='utf8'), ensure_ascii=False, indent=0)
print('below 0.6:', sum(1 for x in out if x['score'] < .6))

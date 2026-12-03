# Generates the spoken spokesperson clips with Piper (open-source neural TTS, voices from rhasspy/piper-voices).
# Output: web/voice/*.ogg + web/voice/voice.json (manifest read by tools/build.py)
import urllib.parse
import os, re, io, json, wave, hashlib, subprocess, urllib.request, tempfile, time, sys
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(R, 'web', 'voice'); os.makedirs(OUT, exist_ok=True)
MODELS = os.path.join(tempfile.gettempdir(), 'piper-models'); os.makedirs(MODELS, exist_ok=True)
HF = 'https://huggingface.co/rhasspy/piper-voices/resolve/main/'
ONLY = [x.strip() for x in os.environ.get('ONLY', '').split(',') if x.strip()]
REDO = os.environ.get('REDO', '0') == '1'

people = json.load(open(os.path.join(R, '.github', 'voice', 'people.json'), encoding='utf8'))
src = open(os.path.join(R, 'web', 'src.html'), encoding='utf8').read()
C = json.loads(src[src.find('const C=') + 8: src.find(';', src.find('const C='))])
NAME = {c[0]: c[1] for c in C}
EV = re.findall(r'"([A-Z]{2})"', src[src.find('const EV=new Set('): src.find(')', src.find('const EV=new Set('))])
def jsmap(name):
    i = src.find('const ' + name + '={'); j = src.find('};', i)
    return dict(re.findall(r"([A-Z]{2,3}):'([^']*)'", src[i:j]))
CITY, DEM = jsmap('CITY'), jsmap('DEM')
PLACE = {'EU': 'the European Union', 'XUN': 'the United Nations', 'XNT': 'NATO', 'AQ': 'Antarctica'}
LATAM = {'MX','CO','AR','CL','PE','VE','UY','PY','BO','EC','XGA','CR','PA','GT','HN','SV','NI','CU','DO','PR','XRN'}

# known single-speaker Piper voices and their gender (checked against voices.json at run time)
G = {
 'en_GB-alan':'m','en_GB-alba':'f','en_GB-cori':'f','en_GB-jenny_dioco':'f','en_GB-northern_english_male':'m','en_GB-southern_english_female':'f',
 'en_US-amy':'f','en_US-bryce':'m','en_US-danny':'m','en_US-hfc_female':'f','en_US-hfc_male':'m','en_US-joe':'m','en_US-john':'m','en_US-kathleen':'f',
 'en_US-kristin':'f','en_US-kusal':'m','en_US-lessac':'f','en_US-ljspeech':'f','en_US-norman':'m','en_US-ryan':'m',
 'cs_CZ-jirka':'m','sk_SK-lili':'f','pl_PL-darkman':'m','pl_PL-gosia':'f','pl_PL-mc_speech':'m',
 'de_DE-eva_k':'f','de_DE-karlsson':'m','de_DE-kerstin':'f','de_DE-pavoque':'m','de_DE-ramona':'f','de_DE-thorsten':'m',
 'fr_FR-gilles':'m','fr_FR-siwis':'f','fr_FR-tom':'m','it_IT-paola':'f','it_IT-riccardo':'m',
 'es_ES-carlfm':'m','es_ES-davefx':'m','es_MX-ald':'m','ca_ES-upc_ona':'f','ca_ES-upc_pau':'m',
 'pt_PT-tugão':'m','pt_BR-faber':'m','pt_BR-cadu':'m','pt_BR-jeff':'m','nl_NL-pim':'m','nl_NL-ronnie':'m','nl_BE-nathalie':'f','nl_BE-rdh':'m',
 'da_DK-talesyntese':'m','no_NO-talesyntese':'m','sv_SE-nst':'m','sv_SE-lisa':'f','fi_FI-harri':'m',
 'is_IS-bui':'m','is_IS-salka':'f','is_IS-steinn':'m','is_IS-ugla':'f','lv_LV-aivars':'m',
 'ru_RU-denis':'m','ru_RU-dmitri':'m','ru_RU-irina':'f','ru_RU-ruslan':'m','uk_UA-lada':'f','ro_RO-mihai':'m',
 'hu_HU-anna':'f','hu_HU-berta':'f','hu_HU-imre':'m','el_GR-rapunzelina':'f','tr_TR-dfki':'m','tr_TR-fahrettin':'m','tr_TR-fettah':'m',
 'ka_GE-natia':'f','kk_KZ-iseke':'m','kk_KZ-raya':'f','sl_SI-artur':'m','lb_LU-marylux':'f','ar_JO-kareem':'m','fa_IR-amir':'m',
 'zh_CN-huayan':'f','sw_CD-lanfrica':'m','hi_IN-pratham':'m','hi_IN-priyamvada':'f',
}
LOC = {'cs':['cs_CZ'],'sk':['sk_SK'],'pl':['pl_PL'],'de':['de_DE'],'fr':['fr_FR'],'it':['it_IT'],'es':['es_ES','es_MX'],'ca':['ca_ES'],
 'pt':['pt_PT','pt_BR'],'nl':['nl_NL','nl_BE'],'da':['da_DK'],'no':['no_NO'],'sv':['sv_SE'],'fi':['fi_FI'],'is':['is_IS'],'lv':['lv_LV'],
 'ru':['ru_RU'],'uk':['uk_UA'],'ro':['ro_RO'],'hu':['hu_HU'],'el':['el_GR'],'tr':['tr_TR'],'ka':['ka_GE'],'kk':['kk_KZ'],'sl':['sl_SI'],
 'lb':['lb_LU'],'ar':['ar_JO'],'fa':['fa_IR'],'zh':['zh_CN'],'sw':['sw_CD'],'hi':['hi_IN']}
BABEL = {'no':'nb'}
TWELVE = {
 'en':'And our twelve points go to…','cs':'A dvanáct bodů získává…','sk':'A dvanásť bodov získava…','pl':'A dwanaście punktów otrzymuje…',
 'de':'Und unsere zwölf Punkte gehen an…','fr':'Et nos douze points vont à…','it':'E i nostri dodici punti vanno a…',
 'es':'Y nuestros doce puntos son para…','ca':'I els nostres dotze punts són per a…','pt':'E os nossos doze pontos vão para…',
 'nl':'En onze twaalf punten gaan naar…','da':'Og vores tolv point går til…','no':'Og våre tolv poeng går til…','sv':'Och våra tolv poäng går till…',
 'fi':'Ja kaksitoista pistettä saa…','is':'Og tólf stig fær…','lv':'Un mūsu divpadsmit punkti aiziet…','ru':'И наши двенадцать баллов получает…',
 'uk':'І наші дванадцять балів отримує…','ro':'Și cele douăsprezece puncte ale noastre merg la…','hu':'És a tizenkét pontot kapja…',
 'el':'Και τους δώδεκα βαθμούς παίρνει…','tr':'Ve on iki puanımız gidiyor…','ka':'და ჩვენი თორმეტი ქულა მიდის…','kk':'Ал біздің он екі ұпайымыз…',
 'sl':'In naših dvanajst točk prejme…','lb':'An eis zwielef Punkte ginn un…','ar':'واثنتا عشرة نقطة تذهب إلى…','fa':'و دوازده امتیاز ما می‌رسد به…',
 'zh':'我们的十二分给……','sw':'Na alama zetu kumi na mbili zinakwenda kwa…','hi':'और हमारे बारह अंक जाते हैं…'}
HOST = ["Let's go to {place}! Here is {name} with the points from {jury}.",
        "Now we go to {place}, where {name} is waiting with the votes. Good evening, {name}!",
        "Next up is {country}. Please welcome {name}!",
        "And now, the points from {jury}. Over to you, {name}, in {place}!",
        "It's time for {country}! Hello, {name}!",
        "Let's hear from {country}. {name}, the stage is yours!"]
SPK = ["Hello Europe, this is {name}, and good evening from {place}! Here are the results of {jury}.",
       "Good evening Europe! This is {name}, greeting you from {place}. What a wonderful show tonight! Here are our points.",
       "Hello from {place}! This is {name}. Congratulations on an amazing night. Here come the points from {country}.",
       "Hi Europe, it's {name}! {country} is so proud to be part of tonight. Here are our votes.",
       "Good evening, this is {name}, with greetings from beautiful {place}! These are the points of {jury}.",
       "Hello everyone, this is {name}, and thank you for a fantastic show! Here are the results from {country}.",
       "Hello Europe! {name} here, in {place}. It has been a night to remember. Here are our points.",
       "Good evening from {place}, this is {name}! Here are the votes of {jury}."]

def h(s): return int(hashlib.md5(s.encode('utf8')).hexdigest(), 16)
def get(url, path=None, tries=4):
    for t in range(tries):
        try:
            data = urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(url, safe=':/?=&%'), headers={'User-Agent': 'douzepunkte-voice'}), timeout=120).read()
            if path: open(path, 'wb').write(data)
            return data
        except Exception as e:
            print('  retry', url, e); time.sleep(3 * (t + 1))
    raise RuntimeError('download failed ' + url)

VJ = json.loads(open(os.environ['VJ']).read()) if os.environ.get('VJ') else json.loads(get(HF + 'voices.json'))
QPREF = {'medium': 0, 'high': 1, 'low': 2, 'x_low': 3}
AVAIL = {}  # 'en_GB-alan' -> full key
for k, v in VJ.items():
    base = k.rsplit('-', 1)[0]
    if base in G and v.get('num_speakers', 1) == 1:
        if base not in AVAIL or QPREF.get(v['quality'], 9) < QPREF.get(VJ[AVAIL[base]]['quality'], 9): AVAIL[base] = k
print('voices available:', len(AVAIL), 'of', len(G))
def voices(locs, g): return [AVAIL[b] for b in sorted(AVAIL) if G[b] == g and any(b.startswith(l + '-') for l in locs)]
EN = {g: voices(['en_GB', 'en_US'], g) for g in 'fm'}
PICK = {'f': ['en_GB-alba', 'en_GB-cori', 'en_GB-jenny_dioco', 'en_US-ljspeech', 'en_US-amy', 'en_US-kristin', 'en_US-lessac', 'en_US-hfc_female'],
        'm': ['en_GB-alan', 'en_GB-northern_english_male', 'en_US-ryan', 'en_US-joe', 'en_US-john', 'en_US-hfc_male', 'en_US-bryce']}
SPKV = {g: [AVAIL[b] for b in PICK[g] if b in AVAIL] or EN[g][:2] for g in 'fm'}    # spokesperson voices (8 per gender)
HOSTV = [v for v in (AVAIL.get('en_GB-cori'), AVAIL.get('en_GB-alan')) if v] or EN['f'][:1]
print('host', HOSTV, 'spokes', SPKV)

LOADED = {}
def voice(key):
    if key in LOADED: return LOADED[key]
    files = VJ[key]['files']; onnx = [f for f in files if f.endswith('.onnx')][0]
    p = os.path.join(MODELS, key + '.onnx')
    if not os.path.exists(p):
        print('download', key); get(HF + onnx, p); get(HF + onnx + '.json', p + '.json')
    from piper import PiperVoice
    LOADED.clear(); LOADED[key] = PiperVoice.load(p); return LOADED[key]
ID = {}
def vid(key):  # short stable id for a voice
    ID[key] = 'v' + hashlib.md5(key.encode('utf8')).hexdigest()[:6]
    return ID[key]
DRY = os.environ.get('DRY', '0') == '1'
def synth(key, text, name, hype=False):
    out = os.path.join(OUT, name + '.ogg')
    if DRY or (os.path.exists(out) and not REDO): return name
    v = voice(key); wav = out[:-4] + '.wav'
    with wave.open(wav, 'wb') as wf:
        if hype:
            try:
                from piper import SynthesisConfig
                v.synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=0.93))
            except Exception:
                try: v.synthesize(text, wf, length_scale=0.93)
                except Exception: v.synthesize_wav(text, wf) if hasattr(v, 'synthesize_wav') else v.synthesize(text, wf)
        elif hasattr(v, 'synthesize_wav'): v.synthesize_wav(text, wf)
        else: v.synthesize(text, wf)
    pre = 'asetrate=22050*1.035,aresample=22050,' if hype else ''
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wav, '-af', pre + 'silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,loudnorm=I=-17:TP=-2:LRA=9' + (',volume=1.5dB' if hype else ''), '-ac', '1', '-ar', '24000', '-c:a', 'libopus', '-b:a', '20k', out], check=True)
    os.remove(wav); return name

from babel import Locale
def native_name(lang, code):
    try: return Locale.parse(BABEL.get(lang, lang)).territories.get(code) or NAME[code]
    except Exception: return NAME[code]

# plan the work grouped by voice so each model is loaded once
jobs = {}  # key -> [(text, filename)]
man = {'p': {}, 'n': {}, 'v': 1}
for code, d in people.items():
    if ONLY and code not in ONLY: continue
    lang = d['lang']; country = PLACE.get(code, NAME[code]); place = CITY.get(code) or PLACE.get(code) or NAME[code]
    jury = ('the %s jury' % DEM[code]) if code in DEM else ('the jury of %s' % country)
    plist = []
    for i, (name, g) in enumerate(d['p']):
        f = dict(place=place, country=country, jury=jury, name=name)
        L = SPKV[g]; a0 = h(name) % len(L); a1 = (a0 + 1 + h(name + 'b') % (len(L) - 1)) % len(L)
        alts = []
        for k, ai in enumerate((a0, a1)):
            en = L[ai]; ev = vid(en)
            sv = SPK[h(name + 'g' + str(k)) % len(SPK)]
            jobs.setdefault(en, []).append((sv.format(**f), 'q_%s_%d_%d' % (code, i, k)))
            jobs.setdefault(en, []).append((TWELVE['en'], 't_' + ev))
            alts.append({'s': 'q_%s_%d_%d' % (code, i, k), 'ne': ev})
            if ev not in man['n']:
                man['n'][ev] = {}
                for rc in NAME:
                    jobs.setdefault(en, []).append((NAME[rc] + '!', 'x_%s_%s' % (ev, rc), True)); man['n'][ev][rc] = 1
        plist.append({'n': name, 'g': g, 'a': alts})
    man['p'][code] = plist
# televote host: a few female voices; one of them reads the whole televote, a new one may come with the next show
TVV = [AVAIL[b] for b in ('en_GB-cori', 'en_GB-alba', 'en_US-amy', 'en_US-lessac') if b in AVAIL] or EN['f'][:2]
TV_INTRO = ["Here we go!", "Next up!", "The viewers have spoken!", "Let's see!", "And now!", "Europe has voted!",
            "Moving on!", "Here comes the televote!", "Okay, next!", "Let's find out!", "The public has decided!", "Who's next?"]
TV_REACT = ["Wow!", "What a result!", "Incredible!", "That's huge!", "Amazing!", "Unbelievable!"]
TV_BIG = ["Get ready for this…", "Brace yourselves…", "This is a big one…", "Hold on to your seats…", "Are you ready?"]
TV_ZERO = ["I'm so sorry… zero points.", "Unfortunately… zero points.", "Oh no… zero points from the public."]
# the last televote country: build-up, the points after the count, then the winner
TV_FINAL = ["And now, the final country of the night…", "And finally, the last televote of the evening…", "Only one country left…"]
TV_GET = ["You are getting…", "From the public, you receive…", "The televote gives you…"]
TV_WIN = ["You are the winner of this year's contest! Congratulations!", "And that makes you the winner of tonight's show! Congratulations!", "You've done it! You are the winner! Congratulations!"]
TV_LOSE = ["Oh… it's not enough!", "So close… but not enough!"]
TV_WINNER = ["That means the winner of this year's contest is…", "So the winner of tonight's show is…"]
TV_CONG = ["Congratulations!", "Congratulations to the winner!"]
TV_LEAD = ["You have received…", "The public gives you…", "From the viewers, you get…", "The world gave you…", "Your televote score is…",
           "The audience at home gave you…", "You get…", "The people have given you…", "Your points from the public…", "And you receive…",
           "The fans have given you…", "Tonight the public gives you…", "Your score from the viewers is…", "Coming in from the televote…",
           "The world has voted, and you get…", "The viewers decided to give you…"]
TV_MAX = 720
man['tv'] = {'v': [], 'i': len(TV_INTRO), 'r': len(TV_REACT), 'b': len(TV_BIG), 'z': len(TV_ZERO), 'f': len(TV_FINAL), 'g': len(TV_GET), 'w': len(TV_WIN), 'l': len(TV_LOSE), 'wn': len(TV_WINNER), 'c': len(TV_CONG), 'q': len(TV_LEAD), 'max': TV_MAX}
for key in TVV:
    k = vid(key); man['tv']['v'].append(k); J = jobs.setdefault(key, [])
    for i, t in enumerate(TV_INTRO): J.append((t, 'ti_%s_%d' % (k, i)))
    for i, t in enumerate(TV_REACT): J.append((t, 'tr_%s_%d' % (k, i), True))
    for i, t in enumerate(TV_BIG): J.append((t, 'tb_%s_%d' % (k, i)))
    for i, t in enumerate(TV_ZERO): J.append((t, 'tz_%s_%d' % (k, i)))
    for i, t in enumerate(TV_LEAD): J.append((t, 'tq2_%s_%d' % (k, i)))
    for pre, L, hy in (('tf', TV_FINAL, False), ('tg', TV_GET, False), ('tw', TV_WIN, True), ('tl', TV_LOSE, False), ('twn', TV_WINNER, False), ('tc', TV_CONG, True)):
        for i, t in enumerate(L): J.append((t, '%s_%s_%d' % (pre, k, i), True) if hy else (t, '%s_%s_%d' % (pre, k, i)))
    for n in range(TV_MAX + 1):
        J.append(('zero points.' if n == 0 else 'one point!' if n == 1 else '%d points!' % n, 'tp_%s_%d' % (k, n), True))
    for rc in NAME: J.append((NAME[rc] + '…', 'c_%s_%s' % (k, rc)))
    for n in range(TV_MAX + 1):
        J.append(('got zero points.' if n == 0 else 'got one point!' if n == 1 else 'got %d points!' % n, 'tn_%s_%d' % (k, n)))
FIXF = os.path.join(R, '.github', 'voice', 'fix.json'); FIX = json.load(open(FIXF, encoding='utf8')) if os.path.exists(FIXF) else {}
# clips that one voice garbles while most voices say the country fine (from name_check.json) get a calmer re-take
NCF = os.path.join(R, '.github', 'voice', 'name_check.json')
if os.path.exists(NCF):
    from collections import defaultdict
    byc = defaultdict(list)
    for x in json.load(open(NCF, encoding='utf8')): byc[x['c']].append(x)
    for c, L in byc.items():
        if sum(1 for x in L if x['score'] >= .9) >= 4:
            for x in L:
                if x['score'] < .6 and x['f'] not in FIX: FIX[x['f']] = x['want'] + '.'
    print('pronunciation re-takes:', len(FIX))
DONEF = os.path.join(OUT, 'fixed.json'); FIXED = json.load(open(DONEF, encoding='utf8')) if os.path.exists(DONEF) else {}
for key in jobs:
    jobs[key] = [((FIX[it[1]],) + tuple(it[1:])) if it[1] in FIX else it for it in jobs[key]]
    for it in jobs[key]:
        if it[1] in FIX and FIXED.get(it[1]) != FIX[it[1]] and not DRY:
            pth = os.path.join(OUT, it[1] + '.ogg')
            if os.path.exists(pth): os.remove(pth)
            FIXED[it[1]] = FIX[it[1]]
HYPEV = 'h2'
if FIXED.get('__hype') != HYPEV and not DRY:
    n = 0
    for key in jobs:
        for it in jobs[key]:
            if len(it) > 2 and it[2] and it[1] not in FIX:
                pth = os.path.join(OUT, it[1] + '.ogg')
                if os.path.exists(pth): os.remove(pth); n += 1
    FIXED['__hype'] = HYPEV; print('excited clips to redo:', n)
if not DRY: json.dump(FIXED, open(DONEF, 'w', encoding='utf8'), ensure_ascii=False, indent=0)
total = sum(len({it[1] for it in v}) for v in jobs.values()); done = 0; t0 = time.time()
for key, items in jobs.items():
    seen = set()
    for it in items:
        text, name = it[0], it[1]
        if name in seen: continue
        seen.add(name); synth(key, text, name, len(it) > 2); done += 1
        if done % 200 == 0: print('%d/%d clips, %.0fs' % (done, total, time.time() - t0)); sys.stdout.flush()
man['n'] = {k: sorted(v) for k, v in man['n'].items()}
old = os.path.join(OUT, 'voice.json')
if ONLY and os.path.exists(old):
    o = json.load(open(old, encoding='utf8')); o['p'].update(man['p'])
    for k, v in man['n'].items(): o['n'][k] = sorted(set(o['n'].get(k, [])) | set(v))
    o['tv'] = man['tv']
    man = o
json.dump(man, open(old, 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
if not ONLY and not DRY:
    keep = {it[1] for v in jobs.values() for it in v}
    gone = [f for f in os.listdir(OUT) if f.endswith('.ogg') and f[:-4] not in keep]
    for f in gone: os.remove(os.path.join(OUT, f))
    print('removed', len(gone), 'unused clips')
json.dump({k: v for k, v in ID.items()}, open(os.path.join(OUT, 'voices-used.json'), 'w'), indent=0)
size = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
print('done: %d clips, %.1f MB, %.0f s' % (done, size / 1e6, time.time() - t0))

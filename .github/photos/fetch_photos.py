# Downloads two freely licensed photos per country (from the lead images of the Wikipedia articles
# listed in .github/photos/photos.json), checks their licence on Wikimedia Commons and writes
# web/photos/<CODE>_<n>.webp plus web/photos/credits.json. Run by .github/workflows/photos.yml.
import json, os, re, sys, time, io, urllib.parse, urllib.request
from PIL import Image
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(R, 'web', 'photos'); os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'DouzePunkteSimulator/1.0 (https://github.com/Alihorak/votenight; build script)'}
def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r: return r.read()
        except Exception as e:
            time.sleep(2 + i * 3); err = e
    raise err
def api(host, **p):
    p.update(format='json', formatversion='2')
    return json.loads(get(f'https://{host}/w/api.php?' + urllib.parse.urlencode(p)))
def clean(h): return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', h or '')).strip()
want = json.load(open(os.path.join(R, '.github', 'photos', 'photos.json'), encoding='utf8'))
only = set(sys.argv[1:])
credits = {}
cpath = os.path.join(OUT, 'credits.json')
if os.path.exists(cpath): credits = json.load(open(cpath, encoding='utf8'))
for code, titles in want.items():
    if only and code not in only: continue
    if not only and len(credits.get(code, [])) >= 2: continue
    got = []
    for t in titles:
        if len(got) >= 2: break
        try:
            pg = api('en.wikipedia.org', action='query', prop='pageimages', piprop='name', titles=t, redirects=1)['query']['pages'][0]
            name = pg.get('pageimage')
            if not name: print('  no image', code, t); continue
            ii = api('commons.wikimedia.org', action='query', titles='File:' + name, prop='imageinfo', iiprop='url|extmetadata|mime|size', iiurlwidth=1100)['query']['pages'][0]
            if ii.get('missing') or not ii.get('imageinfo'): print('  not on commons', code, t); continue
            info = ii['imageinfo'][0]; md = info.get('extmetadata', {})
            lic = clean(md.get('LicenseShortName', {}).get('value'))
            if info.get('mime') not in ('image/jpeg', 'image/png', 'image/webp') or md.get('NonFree', {}).get('value') or not lic or 'fair use' in lic.lower():
                print('  skipped', code, t, info.get('mime'), lic); continue
            if info.get('width', 0) < 700: print('  too small', code, t); continue
            im = Image.open(io.BytesIO(get(info['thumburl']))).convert('RGB')
            if im.width > 960: im = im.resize((960, round(im.height * 960 / im.width)), Image.LANCZOS)
            if im.height > 900: top = (im.height - 900) // 3; im = im.crop((0, top, im.width, top + 900))
            n = len(got) + 1; f = f'{code}_{n}.webp'
            im.save(os.path.join(OUT, f), 'WEBP', quality=68, method=6)
            got.append({'f': f, 't': re.sub(r'\s*\([^)]*\)', '', pg.get('title', t)), 'a': clean(md.get('Artist', {}).get('value'))[:80] or 'Unknown', 'l': lic, 'u': info.get('descriptionurl', '')})
            print('ok', code, t, '→', name, lic)
            time.sleep(0.2)
        except Exception as e:
            print('  error', code, t, e)
    if got: credits[code] = got
json.dump(credits, open(cpath, 'w', encoding='utf8'), ensure_ascii=False, indent=0)
print('countries with photos:', len(credits), 'files:', sum(len(v) for v in credits.values()))

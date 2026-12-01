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
BAD = re.compile(r'map|karte|carte|mapa|locator|location|satellite|nasa|iss0|iss\d|\bsts|landsat|sentinel|modis|astronaut|collage|montage|topograph|relief|from_space|aerial_view_of_atoll', re.I)
W, Q = 800, 62
credits = {}
cpath = os.path.join(OUT, 'credits.json')
if os.path.exists(cpath): credits = json.load(open(cpath, encoding='utf8'))
# DROP="AL_1,DZ_1" removes those photos so they get replaced (and never picked again)
spath = os.path.join(OUT, 'skip.json'); skip = set(json.load(open(spath)) if os.path.exists(spath) else [])
for f in [x.strip() for x in os.environ.get('DROP', '').split(',') if x.strip()]:
    code = f.rsplit('_', 1)[0]
    skip |= {e['u'] for e in credits.get(code, []) if e['f'] == f + '.webp'}
    credits[code] = [e for e in credits.get(code, []) if e['f'] != f + '.webp']
    if os.path.exists(os.path.join(OUT, f + '.webp')): os.remove(os.path.join(OUT, f + '.webp'))
# RECOMPRESS=1 shrinks the photos already there
if os.environ.get('RECOMPRESS') == '1':
    for v in credits.values():
        for e in v:
            fp = os.path.join(OUT, e['f']); im = Image.open(fp).convert('RGB')
            if im.width > W: im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
            im.save(fp, 'WEBP', quality=Q, method=6)
for code, titles in want.items():
    if only and code not in only: continue
    if len([e for e in credits.get(code, []) if not e.get('c')]) >= 2: continue
    got = [e for e in credits.get(code, []) if not e.get('c')]; city_e = [e for e in credits.get(code, []) if e.get('c')]
    used = {e['t'] for e in got} | {e['u'] for e in got}
    for t in titles:
        if len(got) >= 2: break
        if re.sub(r'\s*\([^)]*\)', '', t) in used: continue
        try:
            pg = api('en.wikipedia.org', action='query', prop='pageimages', piprop='name', titles=t, redirects=1)['query']['pages'][0]
            name = pg.get('pageimage')
            if not name: print('  no image', code, t); continue
            if BAD.search(name): print('  map/satellite', code, t, name); continue
            ii = api('commons.wikimedia.org', action='query', titles='File:' + name, prop='imageinfo', iiprop='url|extmetadata|mime|size', iiurlwidth=1100)['query']['pages'][0]
            if ii.get('missing') or not ii.get('imageinfo'): print('  not on commons', code, t); continue
            info = ii['imageinfo'][0]; md = info.get('extmetadata', {})
            lic = clean(md.get('LicenseShortName', {}).get('value'))
            if info.get('mime') not in ('image/jpeg', 'image/png', 'image/webp') or md.get('NonFree', {}).get('value') or not lic or 'fair use' in lic.lower():
                print('  skipped', code, t, info.get('mime'), lic); continue
            if info.get('width', 0) < 700: print('  too small', code, t); continue
            im = Image.open(io.BytesIO(get(info['thumburl']))).convert('RGB')
            if im.width > W: im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
            if im.height > 800: top = (im.height - 800) // 3; im = im.crop((0, top, im.width, top + 800))
            if info.get('descriptionurl', '') in skip or any(e['u'] == info.get('descriptionurl', '') for e in got): print('  skipped (dropped/duplicate)', code, t); continue
            n = 1
            while any(e['f'] == f'{code}_{n}.webp' for e in got): n += 1
            f = f'{code}_{n}.webp'
            im.save(os.path.join(OUT, f), 'WEBP', quality=Q, method=6)
            got.append({'f': f, 't': re.sub(r'\s*\([^)]*\)', '', pg.get('title', t)), 'a': clean(md.get('Artist', {}).get('value'))[:80] or 'Unknown', 'l': lic, 'u': info.get('descriptionurl', '')})
            print('ok', code, t, '→', name, lic)
            time.sleep(0.2)
        except Exception as e:
            print('  error', code, t, e)
    if got: credits[code] = sorted(got + city_e, key=lambda e: e['f'])
# one city photo per country (marked "c": 1) for the televote split screen
cities = json.load(open(os.path.join(R, '.github', 'photos', 'cities.json'), encoding='utf8'))
for code, titles in cities.items():
    if only and code not in only: continue
    got = list(credits.get(code, []))
    if any(e.get('c') for e in got): continue
    used = {e['u'] for e in got}
    for t in titles:
        try:
            pg = api('en.wikipedia.org', action='query', prop='pageimages', piprop='name', titles=t, redirects=1)['query']['pages'][0]
            name = pg.get('pageimage')
            if not name or BAD.search(name): print('  city: no usable image', code, t, name); continue
            ii = api('commons.wikimedia.org', action='query', titles='File:' + name, prop='imageinfo', iiprop='url|extmetadata|mime|size', iiurlwidth=1100)['query']['pages'][0]
            if ii.get('missing') or not ii.get('imageinfo'): continue
            info = ii['imageinfo'][0]; md = info.get('extmetadata', {})
            lic = clean(md.get('LicenseShortName', {}).get('value'))
            if info.get('mime') not in ('image/jpeg', 'image/png', 'image/webp') or md.get('NonFree', {}).get('value') or not lic or 'fair use' in lic.lower(): continue
            # city articles often lead with a tall photo collage - only take real landscape photos
            if info.get('width', 0) < 700 or info.get('height', 1) > info.get('width', 0) * 1.05: print('  city: collage/portrait', code, t, name); continue
            if info.get('descriptionurl', '') in skip or info.get('descriptionurl', '') in used: continue
            im = Image.open(io.BytesIO(get(info['thumburl']))).convert('RGB')
            if im.width > W: im = im.resize((W, round(im.height * W / im.width)), Image.LANCZOS)
            f = f'{code}_c.webp'; im.save(os.path.join(OUT, f), 'WEBP', quality=Q, method=6)
            got.append({'f': f, 't': re.sub(r'\s*\([^)]*\)', '', pg.get('title', t)), 'a': clean(md.get('Artist', {}).get('value'))[:80] or 'Unknown', 'l': lic, 'u': info.get('descriptionurl', ''), 'c': 1})
            credits[code] = sorted(got, key=lambda e: e['f']); print('ok city', code, t, '→', name, lic); time.sleep(0.2); break
        except Exception as e:
            print('  city error', code, t, e)
json.dump(credits, open(cpath, 'w', encoding='utf8'), ensure_ascii=False, indent=0)
json.dump(sorted(skip), open(spath, 'w'), indent=0)
print('countries with photos:', len(credits), 'files:', sum(len(v) for v in credits.values()))

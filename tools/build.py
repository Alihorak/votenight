# Builds app/index.html (desktop, local fonts) and dist-web/index.html (web) from web/src.html + web/flags.js
import os, re, shutil, json
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rd = lambda p: open(os.path.join(R, p), encoding='utf8').read()
src = rd('web/src.html')
os.makedirs(os.path.join(R, 'dist-web'), exist_ok=True)
open(os.path.join(R, 'dist-web/index.html'), 'w', encoding='utf8').write(src)
for d in ('dist-web/flags', 'app/flags'):
    os.makedirs(os.path.join(R, d), exist_ok=True)
    for f in os.listdir(os.path.join(R, 'web/flags')):
        shutil.copy(os.path.join(R, 'web/flags', f), os.path.join(R, d, f))
d = re.sub(r'<link rel="preconnect"[^>]*>\n', '', src)
d = re.sub(r'<link href="https://fonts.googleapis.com[^>]*>', '<link rel="stylesheet" href="fonts.css">', d)
d = d.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="default-src \'self\' data: blob:; script-src \'self\' \'unsafe-inline\'; style-src \'self\' \'unsafe-inline\'; font-src \'self\' data:; img-src \'self\' data: blob:; media-src \'self\' blob:; connect-src \'self\' data: blob: https://*.googleapis.com">', 1)
assert 'fonts.googleapis' not in d
app = os.path.join(R, 'app'); os.makedirs(os.path.join(app, 'fonts'), exist_ok=True)
ph_dir = os.path.join(R, 'web', 'photos'); ph_cred = os.path.join(ph_dir, 'credits.json')
if os.path.exists(ph_cred):
    d = d.replace('const PHOTOS=/*PHOTOS*/{};', 'const PHOTOS=' + json.dumps(json.load(open(ph_cred, encoding='utf8')), ensure_ascii=False, separators=(',', ':')) + ';', 1)
    shutil.rmtree(os.path.join(app, 'photos'), ignore_errors=True)
    shutil.copytree(ph_dir, os.path.join(app, 'photos'), ignore=shutil.ignore_patterns('*.json'))
vo_dir = os.path.join(R, 'web', 'voice'); vo_man = os.path.join(vo_dir, 'voice.json')
shutil.rmtree(os.path.join(app, 'voice'), ignore_errors=True)
if os.path.exists(vo_man):
    d = d.replace('const VOICE=/*VOICE*/null;', 'const VOICE=' + json.dumps(json.load(open(vo_man, encoding='utf8')), ensure_ascii=False, separators=(',', ':')) + ';', 1)
    shutil.copytree(vo_dir, os.path.join(app, 'voice'), ignore=shutil.ignore_patterns('*.json'))
# world map for the "Map" country-name screen (made from Natural Earth data by tools/mkmap.mjs)
import subprocess
mp = os.path.join(R, 'web', 'map.json')
try:
    subprocess.run(['node', os.path.join(R, 'tools', 'mkmap.mjs')], check=True)
except Exception as e:
    print('map not rebuilt:', e)
if os.path.exists(mp):
    d = d.replace('const MAPD=/*MAPD*/null;', 'const MAPD=' + open(mp, encoding='utf8').read() + ';', 1)
open(os.path.join(app, 'index.html'), 'w', encoding='utf8').write(d)
out = []
for pkg, ws in {'montserrat': [500, 600, 700, 800], 'outfit': [400, 500, 600, 700, 800], 'syne': [700, 800], 'exo-2': [600, 700]}.items():
    base = os.path.join(R, 'node_modules', '@fontsource', pkg)
    for w in ws:
        css = open(os.path.join(base, f'{w}.css'), encoding='utf8').read()
        for b in re.findall(r'/\*[^*]*\*/\s*@font-face\s*\{[^}]*\}', css):
            if 'latin' not in b.split('*/')[0]: continue
            b = re.sub(r",\s*url\([^)]*\.woff\)\s*format\('woff'\)", '', b)
            for f in re.findall(r'\./files/([^)]+\.woff2)', b):
                shutil.copy(os.path.join(base, 'files', f), os.path.join(app, 'fonts', f))
            out.append(b.replace('./files/', 'fonts/'))
open(os.path.join(app, 'fonts.css'), 'w', encoding='utf8').write('\n'.join(out))
shutil.copy(os.path.join(R, 'build', 'icon.png'), os.path.join(app, 'icon.png'))
print('built app/ and dist-web/ –', len(out), 'font faces')

# site/ = the public web version (GitHub Pages): the desktop build + install-to-home-screen bits
site = os.path.join(R, 'site')
shutil.rmtree(site, ignore_errors=True)
shutil.copytree(app, site)
for f in os.listdir(os.path.join(R, 'web/pwa')):
    shutil.copy(os.path.join(R, 'web/pwa', f), os.path.join(site, f))
head = ('<link rel="manifest" href="manifest.webmanifest">\n'
        '<link rel="apple-touch-icon" href="icon-180.png">\n'
        '<meta name="apple-mobile-web-app-capable" content="yes">\n'
        '<meta name="mobile-web-app-capable" content="yes">\n'
        '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">\n'
        '<meta name="apple-mobile-web-app-title" content="Douze Punkte">\n'
        '<meta name="theme-color" content="#12103a">\n'
        '<link rel="icon" href="icon-192.png">\n'
        "<script>if('serviceWorker' in navigator&&location.protocol==='https:')addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}))</script>\n")
s = d.replace('</head>', head + '</head>', 1)
assert s != d
open(os.path.join(site, 'index.html'), 'w', encoding='utf8').write(s)
print('built site/')

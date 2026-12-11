#!/usr/bin/env python3
"""Build both versions of the training app from src/.

  python3 build.py          # index.html, sw.js, manifest, icons (installable app, repository root)
                            # and build/artifact.html (Claude version)

config.js in the repository root is only created when missing (it holds the OneDrive registration).
"""
import datetime
import pathlib
import shutil
from zoneinfo import ZoneInfo

root = pathlib.Path(__file__).resolve().parent
src = (root / 'src' / 'app.html').read_text(encoding='utf-8')
sync = (root / 'src' / 'sync.js').read_text(encoding='utf-8') + (root / 'src' / 'azure.js').read_text(encoding='utf-8')
version = datetime.datetime.now(ZoneInfo('Europe/Berlin')).strftime('%Y-%m-%d %H:%M')

marker = '/* ---------- Start ---------- */'
assert src.count(marker) == 1, 'start marker missing'
app = src.replace(marker, sync + marker).replace('__VERSION__', version)
assert app.count('<!--PWA-HEAD-->') == 1, 'head marker missing'

pwa_head = '''<meta name="theme-color" content="#0c5048">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="icons/icon-192.png">
<link rel="apple-touch-icon" href="icons/icon-192.png">
<script>window.BF_MODE='pwa'</script>
<script src="config.js"></script>'''

(root / 'build').mkdir(exist_ok=True)
(root / 'build' / 'artifact.html').write_text(app.replace('<!--PWA-HEAD-->\n', ''), encoding='utf-8')
(root / 'index.html').write_text(app.replace('<!--PWA-HEAD-->', pwa_head), encoding='utf-8')

static = root / 'static'
build_id = version.replace(' ', '-').replace(':', '')
(root / 'sw.js').write_text((static / 'sw.js').read_text(encoding='utf-8').replace('__BUILD__', build_id), encoding='utf-8')
shutil.copy2(static / 'manifest.webmanifest', root / 'manifest.webmanifest')
(root / 'icons').mkdir(exist_ok=True)
for p in (static / 'icons').glob('*.png'):
    shutil.copy2(p, root / 'icons' / p.name)
if not (root / 'config.js').exists():
    shutil.copy2(static / 'config.js', root / 'config.js')
print('gebaut:', version)

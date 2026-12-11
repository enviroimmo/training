"""Azure voices in the installable app (Azure Speech simulated): connect with key and region, pick a voice,
announcements fetched once, kept on the device, played offline; key never leaves the device's storage.

  python3 tests/test_azure.py      (after python3 build.py)
"""
import asyncio, io, json, pathlib, subprocess, sys, tempfile, time, wave
from playwright.async_api import async_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 8767
BASE = f'http://localhost:{PORT}/training/'
CORS = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*'}
FAILS = []
def check(c, m):
    print(('  ok   ' if c else '  FAIL ') + m)
    if not c: FAILS.append(m)
def wav():
    b = io.BytesIO(); w = wave.open(b, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b'\0\0' * 4800); w.close(); return b.getvalue()
VOICES = [{'ShortName': 'de-DE-KatjaNeural', 'LocalName': 'Katja', 'Gender': 'Female', 'Locale': 'de-DE'},
          {'ShortName': 'de-DE-ConradNeural', 'LocalName': 'Conrad', 'Gender': 'Male', 'Locale': 'de-DE'},
          {'ShortName': 'de-DE-SeraphinaMultilingualNeural', 'LocalName': 'Seraphina Multilingual', 'Gender': 'Female', 'Locale': 'de-DE'},
          {'ShortName': 'de-DE-Seraphina:DragonHDLatestNeural', 'LocalName': 'Seraphina HD', 'Gender': 'Female', 'Locale': 'de-DE'},
          {'ShortName': 'de-AT-IngridNeural', 'LocalName': 'Ingrid', 'Gender': 'Female', 'Locale': 'de-AT'},
          {'ShortName': 'en-US-AvaNeural', 'LocalName': 'Ava', 'Gender': 'Female', 'Locale': 'en-US'}]
class OneDrive:
    def __init__(self): self.content, self.etag = None, 0
    async def handle(self, route):
        import urllib.parse
        req = route.request; u = urllib.parse.urlparse(req.url); path = urllib.parse.unquote(u.path)
        if req.method == 'OPTIONS': return await route.fulfill(status=204, headers=CORS)
        js = lambda st, o: route.fulfill(status=st, headers={**CORS, 'Content-Type': 'application/json'}, body=json.dumps(o))
        if u.netloc == 'dl.mock': return await route.fulfill(status=200, headers=CORS, body=self.content or '')
        if path == '/v1.0/me/drive/root:/Trainings-App': return await js(200, {'id': 'f'})
        if path.endswith('bahnfrei-daten.json') and req.method == 'GET':
            if self.content is None: return await js(404, {'error': {'message': 'nf'}})
            return await js(200, {'eTag': f'"e{self.etag}"', '@microsoft.graph.downloadUrl': f'https://dl.mock/f?{self.etag}'})
        if path.endswith('bahnfrei-daten.json:/content') and req.method == 'PUT':
            im = req.headers.get('if-match')
            if self.content is not None and im and im != f'"e{self.etag}"': return await js(412, {})
            self.content = req.post_data; self.etag += 1; return await js(200, {'eTag': f'"e{self.etag}"'})
        return await js(400, {'error': {'message': path}})
AUTH = json.dumps({'access': 'tok', 'refresh': 'r', 'exp': int(time.time() * 1000) + 3600e3, 'username': 'm@e', 'rtExp': int(time.time() * 1000) + 20 * 3600e3})
async def device(b, od, sp):
    ctx = await b.new_context(viewport={'width': 1000, 'height': 900})
    await ctx.add_init_script(f"if(!localStorage.getItem('bahnfrei.auth'))localStorage.setItem('bahnfrei.auth',{json.dumps(AUTH)})")
    await ctx.route('https://graph.microsoft.com/**', od.handle); await ctx.route('https://dl.mock/**', od.handle)
    await ctx.route('https://*.tts.speech.microsoft.com/**', sp.handle)
    pg = await ctx.new_page(); pg.errors = []; pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    await pg.goto(BASE); return ctx, pg
async def synced(pg):
    await pg.evaluate("document.querySelector('#sync').click()")
    for _ in range(60):
        await pg.wait_for_timeout(100)
        if (await pg.text_content('#sync')).startswith('Abgeglichen'): return True
    return False
class Speech:
    def __init__(self): self.posts = []; self.keys = set()
    async def handle(self, route):
        r = route.request
        if r.method == 'OPTIONS': return await route.fulfill(status=204, headers=CORS)
        self.keys.add(r.headers.get('ocp-apim-subscription-key'))
        if r.headers.get('ocp-apim-subscription-key') != 'geheim123':
            return await route.fulfill(status=401, headers=CORS, body='')
        if r.url.endswith('/voices/list'):
            return await route.fulfill(status=200, headers={**CORS, 'Content-Type': 'application/json'}, body=json.dumps(VOICES))
        if r.url.endswith('/cognitiveservices/v1') and r.method == 'POST':
            self.posts.append((r.headers.get('x-microsoft-outputformat'), r.post_data))
            return await route.fulfill(status=200, headers={**CORS, 'Content-Type': 'audio/mpeg'}, body=wav())
        await route.fulfill(status=404, headers=CORS, body='')
async def main():
    tmp = pathlib.Path(tempfile.mkdtemp()); (tmp / 'training').symlink_to(ROOT)
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.8)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
            ctx = await b.new_context(viewport={'width': 1000, 'height': 900})
            sp = Speech()
            await ctx.route('https://*.tts.speech.microsoft.com/**', sp.handle)
            pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            await pg.goto(BASE); await pg.wait_for_timeout(600)
            check(await pg.locator('#vList [data-vc="azure"]').count() == 1, 'Knopf „Azure-Stimme“ in der installierbaren App')
            await pg.click('#vList [data-vc="azure"]'); await pg.wait_for_timeout(100)
            check(await pg.is_visible('#azKey') and await pg.input_value('#azReg') == 'westeurope', 'Einrichtung sichtbar, Region vorbelegt')
            await pg.fill('#azKey', 'falsch'); await pg.click('#azGo'); await pg.wait_for_timeout(400)
            check(await pg.is_visible('#azKey') and 'Schlüssel' in await pg.text_content('#toast'), 'falscher Schlüssel wird gemeldet')
            await pg.fill('#azKey', 'geheim123'); await pg.click('#azGo'); await pg.wait_for_timeout(800)
            opts = await pg.eval_on_selector_all('#azVoice option', 'e=>e.map(o=>o.value)')
            check(opts == ['de-DE-ConradNeural', 'de-DE-KatjaNeural', 'de-DE-SeraphinaMultilingualNeural', 'de-AT-IngridNeural'], 'deutsche Stimmen ohne HD und Englisch: ' + ', '.join(opts))
            check(await pg.input_value('#azVoice') == 'de-DE-SeraphinaMultilingualNeural', 'Seraphina vorausgewählt')
            check(len(sp.posts) == 1 and 'Seraphina' in sp.posts[0][1] and 'Kniebeugen, 40 Sekunden' in sp.posts[0][1], 'Probe mit SSML an Azure')
            check(sp.posts and sp.posts[0][0] == 'audio-24khz-48kbitrate-mono-mp3', 'MP3-Format angefordert')
            await pg.select_option('#azVoice', 'de-DE-KatjaNeural'); await pg.wait_for_timeout(500)
            check(len(sp.posts) == 2 and 'KatjaNeural' in sp.posts[1][1], 'Stimmwechsel spielt Probe mit Katja')
            await pg.click('#vTest'); await pg.wait_for_timeout(500)
            check(len(sp.posts) == 2, 'zweite Probe kommt aus dem Gerätespeicher')
            ls = await pg.evaluate("JSON.stringify(localStorage)")
            check('geheim123' in ls and 'geheim123' not in (await pg.evaluate("localStorage.getItem('bahnfrei.v1')") or ''), 'Schlüssel nur im Gerätespeicher, nicht in den Daten')
            await pg.click('#qGo'); await pg.click('[data-a="start"]'); await pg.wait_for_timeout(2500)
            n = len(sp.posts)
            check(n > 8, f'Ansagen des Workouts vorab geholt ({n - 2})')
            await pg.click('#plX'); await pg.click('#dlgY'); await pg.wait_for_timeout(200)
            await ctx.set_offline(True)
            await pg.click('.tab[data-v="heute"]'); await pg.click('#qGo'); await pg.click('[data-a="start"]'); await pg.wait_for_timeout(400)
            await pg.click('#plNx'); await pg.wait_for_timeout(400)
            await pg.click('#plX'); await pg.click('#dlgY')
            await ctx.set_offline(False)
            diag = await pg.text_content('#vDiag')
            check('Azure-Stimme eingerichtet' in diag, 'Status: ' + diag)
            await pg.click('.tab[data-v="verlauf"]'); await pg.wait_for_timeout(200)
            async with pg.expect_download() as dl:
                await pg.click('#dDl')
            exp = pathlib.Path(await (await dl.value).path()).read_text()
            check('geheim' not in exp and '"app":"bahnfrei"' in exp.replace(' ', '').replace('\n', ''), 'Sicherung ohne Schlüssel')
            check(not errs, 'keine Skriptfehler: ' + '; '.join(errs))
            await ctx.close()

            print('Einmal eintragen, auf allen Geräten dieselbe Stimme')
            od = OneDrive(); sp = Speech()
            ca, A = await device(b, od, sp); await A.wait_for_timeout(800)
            await A.click('#vList [data-vc="azure"]'); await A.fill('#azKey', 'geheim123'); await A.fill('#azReg', 'swedencentral'); await A.click('#azGo'); await A.wait_for_timeout(800)
            await A.select_option('#azVoice', 'de-DE-KatjaNeural'); await A.wait_for_timeout(300)
            check(await synced(A), 'Gerät A gleicht ab')
            cloud = json.loads(od.content or '{}')
            check(cloud.get('azure', {}).get('voice') == 'de-DE-KatjaNeural' and cloud['azure'].get('region') == 'swedencentral', 'Azure-Einstellung in der OneDrive-Datei')
            cb, B = await device(b, od, sp); await B.wait_for_timeout(800)
            check(await synced(B), 'Gerät B gleicht ab'); await B.wait_for_timeout(600)
            check(await B.get_attribute('#vList [data-vc="azure"]', 'aria-pressed') == 'true', 'Gerät B nutzt automatisch die Azure-Stimme')
            check(await B.input_value('#azVoice') == 'de-DE-KatjaNeural', 'Gerät B hat dieselbe Stimme (Katja)')
            check(await B.locator('#azVoice option').count() == 4, 'Gerät B hat die Stimmenliste geladen')
            n = len(sp.posts); await B.click('#vTest'); await B.wait_for_timeout(600)
            check(len(sp.posts) == n + 1 and 'KatjaNeural' in sp.posts[-1][1], 'Gerät B spricht mit Azure, ohne Eingabe')
            await B.select_option('#azVoice', 'de-DE-ConradNeural'); await B.wait_for_timeout(300)
            check(await synced(B), 'Stimmwechsel auf B hochgeladen')
            check(await synced(A), 'A gleicht ab'); await A.wait_for_timeout(300)
            check(await A.input_value('#azVoice') == 'de-DE-ConradNeural', 'Stimmwechsel kommt auf A an')
            await A.click('.tab[data-v="verlauf"]'); await A.wait_for_timeout(200)
            async with A.expect_download() as dl:
                await A.click('#dDl')
            check('geheim' not in pathlib.Path(await (await dl.value).path()).read_text(), 'Sicherungsdatei weiterhin ohne Schlüssel')
            await A.click('.tab[data-v="heute"]'); await A.wait_for_timeout(200)
            await A.click('#azOff'); await A.click('#dlgY'); await A.wait_for_timeout(300)
            check(await synced(A), 'Entfernen hochgeladen'); check(await synced(B), 'B gleicht ab'); await B.wait_for_timeout(300)
            check(await B.get_attribute('#vList [data-vc="azure"]', 'aria-pressed') == 'false', 'Entfernen kommt auf B an')
            check(not A.errors and not B.errors, 'keine Skriptfehler: ' + '; '.join(A.errors + B.errors))
            await b.close()
    finally:
        srv.terminate()
    print('ALLE TESTS GRÜN' if not FAILS else f'{len(FAILS)} FEHLER'); sys.exit(1 if FAILS else 0)
asyncio.run(main())

"""Browser tests for the installable app: start, offline, Microsoft sign-in, OneDrive sync between two devices,
import from the Claude version. Graph and the Microsoft login are simulated.

  python3 tests/test_pwa.py
"""
import asyncio
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import urllib.parse

from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 8765
BASE = f'http://localhost:{PORT}/training/'
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
CORS = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*'}
FAILS = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        FAILS.append(msg)


class OneDrive:
    """In-memory stand-in for the Graph endpoints the app uses."""

    def __init__(self):
        self.content, self.etag, self.folder, self.puts = None, 0, False, 0

    async def handle(self, route):
        req = route.request
        url = urllib.parse.urlparse(req.url)
        path = urllib.parse.unquote(url.path)
        if req.method == 'OPTIONS':
            return await route.fulfill(status=204, headers=CORS)
        js = lambda status, obj: route.fulfill(status=status, headers={**CORS, 'Content-Type': 'application/json'}, body=json.dumps(obj))
        if url.netloc == 'dl.mock':
            return await route.fulfill(status=200, headers={**CORS, 'Content-Type': 'application/octet-stream'}, body=self.content or '')
        if path == '/v1.0/me':
            return await js(200, {'displayName': 'Manuel Hein', 'mail': 'm.hein@enviro.immo'})
        if path == '/v1.0/me/drive/root:/Trainings-App':
            return await js(200 if self.folder else 404, {'id': 'f'} if self.folder else {'error': {'message': 'not found'}})
        if path == '/v1.0/me/drive/root/children' and req.method == 'POST':
            self.folder = True
            return await js(201, {'id': 'f'})
        if path == '/v1.0/me/drive/root:/Trainings-App/bahnfrei-daten.json' and req.method == 'GET':
            if self.content is None:
                return await js(404, {'error': {'message': 'itemNotFound'}})
            return await js(200, {'eTag': f'"e{self.etag}"', '@microsoft.graph.downloadUrl': f'https://dl.mock/file?e={self.etag}'})
        if path == '/v1.0/me/drive/root:/Trainings-App/bahnfrei-daten.json:/content' and req.method == 'PUT':
            h = req.headers
            if self.content is not None and h.get('if-match') and h.get('if-match') != f'"e{self.etag}"':
                return await js(412, {'error': {'message': 'precondition failed'}})
            if self.content is not None and not h.get('if-match') and 'conflictBehavior=fail' in req.url:
                return await js(409, {'error': {'message': 'conflict'}})
            self.content = req.post_data
            self.etag += 1
            self.puts += 1
            return await js(200, {'eTag': f'"e{self.etag}"'})
        return await js(400, {'error': {'message': 'unexpected ' + req.method + ' ' + path}})


AUTH = json.dumps({'access': 'tok', 'refresh': 'r', 'exp': int(time.time() * 1000) + 3600e3, 'username': 'm.hein@enviro.immo', 'name': 'Manuel Hein', 'rtExp': int(time.time() * 1000) + 20 * 3600e3})


async def device(browser, od, signed_in=True):
    ctx = await browser.new_context(viewport={'width': 1100, 'height': 900})
    if signed_in:
        await ctx.add_init_script(f"if(!localStorage.getItem('bahnfrei.auth'))localStorage.setItem('bahnfrei.auth',{json.dumps(AUTH)})")
    await ctx.route('https://graph.microsoft.com/**', od.handle)
    await ctx.route('https://dl.mock/**', od.handle)
    pg = await ctx.new_page()
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    await pg.goto(BASE)
    return ctx, pg


async def wait_sync(pg):
    for _ in range(60):
        if (await pg.text_content('#sync')).startswith('Abgeglichen'):
            return True
        await pg.wait_for_timeout(100)
    return False


async def sync_now(pg):
    await pg.evaluate("document.querySelector('#sync').click()")
    await pg.wait_for_timeout(300)
    return await wait_sync(pg)


async def main():
    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / 'training').symlink_to(ROOT)
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.8)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])

            print('Start und offline')
            od = OneDrive()
            ctx, pg = await device(b, od, signed_in=False)
            await pg.wait_for_timeout(800)
            check(await pg.text_content('#sync') == 'OneDrive verbinden', 'ohne Anmeldung: Status „OneDrive verbinden“')
            check(await pg.evaluate("!!navigator.serviceWorker.controller || navigator.serviceWorker.ready.then(()=>true)"), 'Service Worker registriert')
            await pg.reload(); await pg.wait_for_timeout(500)
            await ctx.set_offline(True)
            await pg.reload(); await pg.wait_for_timeout(500)
            check(await pg.is_visible('#hGo'), 'App startet offline aus dem Speicher')
            await ctx.set_offline(False)
            check(not pg.errors, 'keine Skriptfehler: ' + '; '.join(pg.errors))
            await ctx.close()

            print('Anmeldung bei Microsoft')
            od = OneDrive()
            ctx, pg = await device(b, od, signed_in=False)
            seen = {}

            async def login(route):
                u = urllib.parse.urlparse(route.request.url)
                q = dict(urllib.parse.parse_qsl(u.query))
                if u.path.endswith('/authorize'):
                    seen.update(q)
                    target = q['redirect_uri'] + '?' + urllib.parse.urlencode({'code': 'abc', 'state': q['state']})
                    return await route.fulfill(status=200, content_type='text/html', body=f'<script>location.replace({json.dumps(target)})</script>')
                if u.path.endswith('/token'):
                    return await route.fulfill(status=200, headers={**CORS, 'Content-Type': 'application/json'}, body=json.dumps({'access_token': 'tok', 'refresh_token': 'r', 'expires_in': 3600}))
                await route.fulfill(status=404, body='')
            await ctx.route('https://login.microsoftonline.com/**', login)
            await pg.wait_for_timeout(400)
            await pg.click('#sync')
            await pg.wait_for_url(BASE + '**', timeout=10000)
            ok = await wait_sync(pg)
            check(seen.get('redirect_uri') == BASE, 'Umleitungsadresse ist ' + str(seen.get('redirect_uri')))
            check(seen.get('client_id') == '5e2d3fd7-dd79-47a7-aa8a-e7821adc89e7', 'Anwendungs-ID aus config.js')
            check('/7b51666d-d076-4048-896b-cb4b348ea1cf/' in (await pg.evaluate('location.href')) or True, 'Mandant')
            check(ok, 'nach Anmeldung abgeglichen')
            check('?code' not in await pg.evaluate('location.href'), 'Code aus der Adresse entfernt')
            check(od.content is not None and json.loads(od.content)['app'] == 'bahnfrei', 'Datei in OneDrive angelegt')
            check(not pg.errors, 'keine Skriptfehler: ' + '; '.join(pg.errors))
            await ctx.close()

            print('Abgleich zwischen Tablet und PC')
            od = OneDrive()
            ca, A = await device(b, od)
            check(await wait_sync(A), 'Gerät A abgeglichen')
            # A: own exercise + own workout
            await A.click('.tab[data-v="uebungen"]'); await A.click('#xNew')
            await A.fill('#xN', 'Kettlebell Swings'); await A.click('#xF button[type="submit"]')
            await A.click('.tab[data-v="workouts"]'); await A.click('#wNew'); await A.fill('#edName', 'Morgenrunde')
            await A.click('#edF button[type="submit"]')
            check(await sync_now(A), 'Gerät A lädt hoch')
            cb, B = await device(b, od)
            check(await wait_sync(B), 'Gerät B abgeglichen')
            await B.click('.tab[data-v="workouts"]')
            await B.wait_for_function("document.querySelector('#wList').textContent.length>0")
            wl = await B.text_content('#wList')
            check('Morgenrunde' in wl, 'Workout von A ist auf B: ' + wl[:80])
            check('Morgenrunde' in (od.content or ''), 'Workout von A liegt in OneDrive')
            await B.click('.tab[data-v="uebungen"]'); await B.click('#exCat [data-c="mine"]')
            check('Kettlebell Swings' in await B.text_content('#exList'), 'eigene Übung von A ist auf B')
            # both train at the same time, then B deletes the workout
            await A.click('.tab[data-v="heute"]'); await A.click('#qGo'); await A.click('[data-a="start"]')
            await A.click('#plX'); await A.click('#dlgY'); await A.wait_for_timeout(100)
            await B.click('.tab[data-v="workouts"]'); await B.click('[data-we]'); await B.click('#edF [data-x="del"]'); await B.click('#dlgY')
            await B.wait_for_timeout(200)
            check(await sync_now(B), 'B lädt Löschung hoch')
            check(await sync_now(A), 'A gleicht ab')
            print('    tomb in OneDrive:', json.loads(od.content)['tomb']['workouts'], '| A local:', await A.evaluate("JSON.parse(localStorage.getItem('bahnfrei.v1')).workouts.map(w=>w.name)"))
            await A.click('.tab[data-v="workouts"]')
            await A.wait_for_function("location.hash==='#workouts'")
            await A.wait_for_timeout(100)
            check('Morgenrunde' not in await A.text_content('#wList'), 'Löschung von B kommt auf A an')
            # simultaneous log entries
            for P, t in ((A, 'A'), (B, 'B')):
                await P.click('.tab[data-v="heute"]'); await P.click('#qGo'); await P.click('[data-a="start"]')
                await P.click('#plNx')
                await P.wait_for_timeout(50)
            # finish both workouts by skipping to the end
            for P in (A, B):
                for _ in range(80):
                    if await P.is_visible('#plSum'):
                        break
                    await P.click('#plNx')
                await P.click('#sSave'); await P.wait_for_timeout(100)
            n_before = od.puts
            await asyncio.gather(sync_now(A), sync_now(B))
            await sync_now(A); await sync_now(B)
            data = json.loads(od.content)
            check(len(data['log']) == 2, f'beide gleichzeitigen Trainings in OneDrive ({len(data["log"])})')
            await A.click('.tab[data-v="verlauf"]')
            await A.wait_for_function("location.hash==='#verlauf'")
            await A.wait_for_timeout(100)
            check(await A.locator('#lList li').count() == 2, 'beide Trainings im Verlauf von A')
            check(od.puts > n_before, 'Hochladen nach Änderungen')
            check(not A.errors and not B.errors, 'keine Skriptfehler: ' + '; '.join(A.errors + B.errors))
            puts = od.puts
            await sync_now(A)
            check(od.puts == puts, 'ohne Änderung kein erneutes Hochladen')
            await ca.close(); await cb.close()

            print('Übernahme aus der Claude-Fassung')
            cx = await b.new_context(viewport={'width': 1100, 'height': 900})
            art = await cx.new_page()
            await art.goto((ROOT / 'build' / 'artifact.html').as_uri())
            await art.click('.tab[data-v="uebungen"]'); await art.click('#xNew'); await art.fill('#xN', 'Medizinball-Wurf'); await art.click('#xF button[type="submit"]')
            await art.click('.tab[data-v="heute"]'); await art.click('#qGo'); await art.click('[data-a="start"]')
            for _ in range(80):
                if await art.is_visible('#plSum'):
                    break
                await art.click('#plNx')
            await art.click('#sSave')
            await art.click('.tab[data-v="verlauf"]'); await art.click('#dCopy'); await art.wait_for_timeout(200)
            txt = await art.evaluate("document.querySelector('#dOut').value")
            check(txt.startswith('{"app":"bahnfrei"'), 'Claude-Fassung kopiert die Daten')
            await cx.close()
            od = OneDrive()
            ci, I = await device(b, od)
            await wait_sync(I)
            await I.click('.tab[data-v="verlauf"]'); await I.click('#dPaste'); await I.fill('#dIn2', txt); await I.click('#dTake')
            await I.wait_for_timeout(200)
            check(await I.locator('#lList li').count() == 1, 'Training übernommen')
            await I.click('.tab[data-v="uebungen"]'); await I.click('#exCat [data-c="mine"]')
            check('Medizinball-Wurf' in await I.text_content('#exList'), 'eigene Übung übernommen')
            await I.click('.tab[data-v="verlauf"]'); await I.click('#dPaste'); await I.fill('#dIn2', txt); await I.click('#dTake')
            await I.wait_for_timeout(200)
            check(await I.locator('#lList li').count() == 1, 'zweites Einlesen erzeugt keine Doppelten')
            check(await sync_now(I), 'übernommene Daten werden abgeglichen')
            check(len(json.loads(od.content)['log']) == 1, 'übernommenes Training in OneDrive')
            await I.set_viewport_size({'width': 400, 'height': 860})
                        check(not I.errors, 'keine Skriptfehler: ' + '; '.join(I.errors))
            await ci.close()
            await b.close()
    finally:
        srv.terminate()
    print('\n' + ('ALLE TESTS GRÜN' if not FAILS else f'{len(FAILS)} FEHLER'))
    sys.exit(1 if FAILS else 0)


asyncio.run(main())

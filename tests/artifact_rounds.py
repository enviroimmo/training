"""Custom workout with a different exercise time per round (e.g. 40/30/20 s), up to 5 rounds.

  python3 tests/artifact_rounds.py      (after python3 build.py)
"""
import asyncio, pathlib, sys
from playwright.async_api import async_playwright
URL = (pathlib.Path(__file__).resolve().parent.parent / 'build' / 'artifact.html').as_uri()
FAILS = []
def check(c, m):
    print(('  ok   ' if c else '  FAIL ') + m)
    if not c: FAILS.append(m)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await (await b.new_context(viewport={'width': 1000, 'height': 900})).new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_timeout(300)
        await pg.click('.tab[data-v="workouts"]'); await pg.click('#wNew'); await pg.wait_for_timeout(100)
        check(not await pg.is_visible('#edRWbox'), 'Rundenzeiten zunächst aus')
        await pg.fill('#edName', 'Pyramide'); await pg.fill('#edR', '15'); await pg.fill('#edRR', '60')
        await pg.click('#edRV + span'); await pg.wait_for_timeout(50)
        check(await pg.is_visible('#edRWbox') and not await pg.is_visible('#edW'), 'Rundenzeiten an, Übungszeit-Feld ausgeblendet')
        check(await pg.locator('#edRW input').count() == 3, 'drei Felder für drei Runden')
        await pg.fill('#edRo', '7'); await pg.wait_for_timeout(50)
        check(await pg.input_value('#edRo') == '5' and await pg.locator('#edRW input').count() == 5, 'höchstens 5 Runden')
        await pg.fill('#edRo', '3'); await pg.wait_for_timeout(50)
        for i, v in enumerate(['40', '30', '20']):
            await pg.fill(f'#edRW{i}', v)
        await pg.wait_for_timeout(50)
        check('40 / 30 / 20 s' in await pg.text_content('#edL'), 'Liste zeigt 40 / 30 / 20 s')
        await pg.screenshot(path='/tmp/rounds_editor.png')
        await pg.click('#edF button[type="submit"]'); await pg.wait_for_timeout(150)
        check('40/30/20 s, Pause 15 s' in await pg.text_content('#wList'), 'Karte zeigt Rundenzeiten')
        await pg.click('[data-wv]'); await pg.wait_for_timeout(100)
        check('40 / 30 / 20 s' in await pg.text_content('#shBody'), 'Vorschau zeigt Rundenzeiten')
        await pg.click('[data-a="start"]'); await pg.wait_for_timeout(100)
        seen = []
        for _ in range(60):
            if await pg.is_visible('#plSum'): break
            k = await pg.get_attribute('#pl', 'data-k'); cnt = await pg.text_content('#plCount'); t = await pg.text_content('#plTime')
            if k == 'work': seen.append((cnt.split('· ')[-1], t))
            if k == 'rest' and 'Rundenpause' in await pg.text_content('#plPh'): seen.append(('RP', t))
            await pg.click('#plNx')
        print('   ', seen)
        r1 = {t for c, t in seen if c == 'Runde 1/3'}; r2 = {t for c, t in seen if c == 'Runde 2/3'}; r3 = {t for c, t in seen if c == 'Runde 3/3'}
        check(r1 == {'40'} and r2 == {'30'} and r3 == {'20'}, f'Timer: Runde 1 {r1}, Runde 2 {r2}, Runde 3 {r3}')
        check([t for c, t in seen if c == 'RP'] == ['1:00', '1:00'], 'Pause nach jeder Runde 60 s, zweimal')
        await pg.click('#sDrop'); await pg.click('#dlgY')
        await pg.click('[data-we]'); await pg.wait_for_timeout(100)
        check(await pg.input_value('#edRW1') == '30' and await pg.is_checked('#edRV'), 'Bearbeiten zeigt gespeicherte Rundenzeiten')
        await pg.click('#edRV + span'); await pg.wait_for_timeout(50)
        check(await pg.is_visible('#edW') and await pg.locator('#edL .step').count() == 3, 'ausgeschaltet: wieder eine Zeit je Übung')
        check(not errs, 'keine Skriptfehler: ' + '; '.join(errs))
        await b.close()
    print('ALLE TESTS GRÜN' if not FAILS else f'{len(FAILS)} FEHLER'); sys.exit(1 if FAILS else 0)
asyncio.run(main())

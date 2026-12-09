import pathlib
import sys, asyncio
from playwright.async_api import async_playwright

import tempfile
URL=(pathlib.Path(__file__).resolve().parent.parent/"build"/"artifact.html").as_uri()
SHOTS=tempfile.mkdtemp()+"/"
OUT = SHOTS

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        errs = []
        for w, h, tag in [(390, 844, "m"), (1280, 860, "d")]:
            ctx = await b.new_context(viewport={"width": w, "height": h})
            pg = await ctx.new_page()
            pg.on("console", lambda m: errs.append(f"{tag} console {m.type}: {m.text}") if m.type in ("error", "warning") else None)
            pg.on("pageerror", lambda e: errs.append(f"{tag} pageerror: {e}"))
            await pg.clock.install()
            await pg.goto(URL)
            await pg.wait_for_timeout(300)
            for v in ["heute", "plan", "workouts", "uebungen", "verlauf"]:
                await pg.click(f'.tab[data-v="{v}"]')
                await pg.wait_for_timeout(150)
                await pg.screenshot(path=f"{OUT}{tag}_{v}.png", full_page=(v == "heute"))
                sw = await pg.evaluate("document.documentElement.scrollWidth")
                if sw > w:
                    errs.append(f"{tag} {v}: horizontal overflow {sw}>{w}")
            if tag == "m":
                # preview + player
                await pg.click('.tab[data-v="heute"]')
                await pg.click("#hPrev")
                await pg.wait_for_timeout(100)
                await pg.screenshot(path=f"{OUT}{tag}_preview.png")
                await pg.click('[data-a="start"]')
                await pg.wait_for_timeout(100)
                await pg.screenshot(path=f"{OUT}{tag}_player_prep.png")
                await pg.clock.run_for(12000)
                await pg.screenshot(path=f"{OUT}{tag}_player_warm.png")
                # skip to main
                for _ in range(7):
                    await pg.click("#plNx")
                await pg.clock.run_for(1500)
                await pg.screenshot(path=f"{OUT}{tag}_player_work.png")
                info = await pg.evaluate("[document.querySelector('#plCount').textContent, document.querySelector('#plTime').textContent, document.querySelector('#pl').dataset.k]")
                print("work state:", info)
                await pg.clock.run_for(45000)
                info = await pg.evaluate("[document.querySelector('#plCount').textContent, document.querySelector('#plTime').textContent, document.querySelector('#pl').dataset.k, document.querySelector('#plPh').textContent]")
                print("later state:", info)
                await pg.screenshot(path=f"{OUT}{tag}_player_rest.png")
                # pause
                await pg.click("#plPP")
                t1 = await pg.text_content("#plTime")
                await pg.clock.run_for(5000)
                t2 = await pg.text_content("#plTime")
                print("paused stays:", t1, t2)
                await pg.click("#plPP")
                # run to end (5 min steps)
                for _ in range(40):
                    await pg.clock.run_for(5000 * 12)
                    if await pg.is_visible("#plSum"):
                        break
                print("summary visible:", await pg.is_visible("#plSum"))
                await pg.screenshot(path=f"{OUT}{tag}_summary.png")
                await pg.click('#sRpe [data-r="3"]')
                await pg.click("#sSave")
                await pg.wait_for_timeout(100)
                await pg.screenshot(path=f"{OUT}{tag}_heute_after.png", full_page=True)
                await pg.click('.tab[data-v="verlauf"]')
                await pg.wait_for_timeout(100)
                await pg.screenshot(path=f"{OUT}{tag}_verlauf_after.png", full_page=True)
                await pg.click('.tab[data-v="plan"]')
                await pg.screenshot(path=f"{OUT}{tag}_plan_after.png", full_page=True)
                # editor
                await pg.click('.tab[data-v="workouts"]')
                await pg.click("#wNew")
                await pg.wait_for_timeout(100)
                await pg.screenshot(path=f"{OUT}{tag}_editor.png")
                await pg.click("#edAddB")
                await pg.click('#edF button[type="submit"]')
                await pg.wait_for_timeout(100)
                await pg.screenshot(path=f"{OUT}{tag}_workouts_after.png")
                ls = await pg.evaluate("localStorage.getItem('bahnfrei.v1')")
                print("localStorage len:", len(ls or ""))
                # quick workout
                await pg.click('.tab[data-v="heute"]')
                await pg.click('#qCat [data-q="cardio"]')
                await pg.click("#qGo")
                await pg.wait_for_timeout(100)
                await pg.screenshot(path=f"{OUT}{tag}_quick.png")
            await ctx.close()
        await b.close()
        print("\n".join(errs) or "no errors")

asyncio.run(main())

import asyncio
from playwright.async_api import async_playwright
import pathlib, tempfile
URL=(pathlib.Path(__file__).resolve().parent.parent/"build"/"artifact.html").as_uri()
SHOTS=tempfile.mkdtemp()+"/"
MOCK="""
window.__spoken=[];
const st=new Set();
window.claude={use:async n=>{ if(n!=='tts') return null; return {
  speak:(t,o)=>{window.__spoken.push([t,o&&o.voice,o&&o.language]);return new Promise(r=>setTimeout(()=>r({playedMs:500}),500))},
  setRate:async()=>{}, onState:()=>()=>{}, active:()=>false, stop:async()=>{} } }};
"""
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
    errs=[]
    for mock in (False,True):
      ctx=await b.new_context(viewport={"width":390,"height":844})
      pg=await ctx.new_page()
      pg.on("pageerror",lambda e:errs.append(f"pageerror {e}"))
      pg.on("console",lambda m:errs.append(f"console {m.text}") if m.type=="error" else None)
      if mock: await pg.add_init_script(MOCK)
      await pg.goto(URL); await pg.wait_for_timeout(800)
      el=await pg.query_selector(".vpanel"); await el.scroll_into_view_if_needed()
      await el.screenshot(path=SHOTS+f"voice_{'mock' if mock else 'plain'}.png")
      print("note:",await pg.text_content("#vNote"))
      print("chips:",await pg.eval_on_selector_all("#vList .chip","els=>els.map(e=>e.textContent+':'+e.getAttribute('aria-pressed'))"))
      if mock:
        await pg.click('#vList [data-vc="claude:rounded"]')
        await pg.click("#hGo"); await pg.wait_for_timeout(300)
        await pg.click("#plNx"); await pg.wait_for_timeout(300)
        print("spoken:",await pg.evaluate("window.__spoken"))
        await pg.click("#plX"); await pg.click("#dlgY"); await pg.wait_for_timeout(200)
      # Quadraplex search
      await pg.click('.tab[data-v="uebungen"]'); await pg.fill("#exQ","bird dog"); await pg.wait_for_timeout(100)
      print("search bird dog ->",await pg.eval_on_selector_all("#exList h3","els=>els.map(e=>e.textContent)"))
      await pg.fill("#exQ","quadra"); await pg.wait_for_timeout(100)
      print("search quadra ->",await pg.eval_on_selector_all("#exList h3","els=>els.map(e=>e.textContent)"))
      await ctx.close()
    await b.close(); print("\n".join(errs) or "no errors")
asyncio.run(main())

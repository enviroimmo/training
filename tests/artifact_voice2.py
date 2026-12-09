import asyncio
from playwright.async_api import async_playwright
import pathlib, tempfile
URL=(pathlib.Path(__file__).resolve().parent.parent/"build"/"artifact.html").as_uri()
SHOTS=tempfile.mkdtemp()+"/"
MOCK_PB="""
window.__spoken=[];let on=false,cb=null;
window.claude={use:async n=>{ if(n!=='tts') return null; return {
  speak:(t,o)=>{window.__spoken.push(t); return on?Promise.resolve({playedMs:1}):Promise.reject({code:'stopped',message:'sound off'})},
  setRate:async()=>{}, onState:()=>()=>{}, active:()=>false, stop:async()=>{},
  soundButton:async(el)=>{window.__slot=el&&el.id;return true}, onSound:(h)=>{cb=h;setTimeout(()=>h({drawn:true,on:false}),0);return()=>{}},
  __turnOn:()=>{on=true;cb&&cb({drawn:true,on:true})} } }};
window.__on=async()=>{(await window.claude.use('tts')).__turnOn()};
"""
MOCK_NONE="""window.claude={use:async n=>null}; try{delete window.speechSynthesis; Object.defineProperty(window,'speechSynthesis',{value:undefined})}catch(e){}"""
async def run(b,name,init):
  ctx=await b.new_context(viewport={"width":390,"height":844}); pg=await ctx.new_page(); errs=[]
  pg.on("pageerror",lambda e:errs.append(str(e)))
  if init: await pg.add_init_script(init)
  await pg.goto(URL); await pg.wait_for_timeout(700)
  print(f"[{name}] note:",await pg.text_content("#vNote"))
  print(f"[{name}] diag:",await pg.text_content("#vDiag"))
  print(f"[{name}] head slot visible:",await pg.is_visible("#sbHead"))
  await pg.click("#hGo"); await pg.wait_for_timeout(300)
  print(f"[{name}] player hint:",await pg.is_visible("#plHint"),await pg.text_content("#plHint"))
  print(f"[{name}] own sound btn visible:",await pg.is_visible("#plSnd"),"slot:",await pg.evaluate("window.__slot||''"))
  await pg.screenshot(path=SHOTS+f"v2_{name}.png")
  if name=="pb":
    await pg.evaluate("window.__on()"); await pg.wait_for_timeout(100)
    print("[pb] hint after on:",await pg.is_visible("#plHint"))
    await pg.click("#plNx"); await pg.wait_for_timeout(100)
    print("[pb] diag after on:",await pg.text_content("#vDiag"))
  await pg.click("#plX"); await pg.click("#dlgY"); await pg.wait_for_timeout(200)
  print(f"[{name}] slot after close:",await pg.evaluate("window.__slot||''"))
  print(f"[{name}] errors:",errs or "none"); await ctx.close()
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
    await run(b,"pb",MOCK_PB); await run(b,"none",MOCK_NONE); await b.close()
asyncio.run(main())

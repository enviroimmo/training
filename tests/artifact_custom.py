import asyncio
from playwright.async_api import async_playwright
import pathlib, tempfile
URL=(pathlib.Path(__file__).resolve().parent.parent/"build"/"artifact.html").as_uri()
SHOTS=tempfile.mkdtemp()+"/"
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
    ctx=await b.new_context(viewport={"width":390,"height":844}); pg=await ctx.new_page(); errs=[]
    pg.on("pageerror",lambda e:errs.append(str(e)))
    await pg.goto(URL); await pg.wait_for_timeout(300)
    await pg.click('.tab[data-v="uebungen"]'); await pg.click('#exCat [data-c="mine"]')
    await pg.screenshot(path=SHOTS+"x_empty.png")
    await pg.click("#xNew"); await pg.wait_for_timeout(100)
    await pg.screenshot(path=SHOTS+"x_editor.png")
    await pg.click('#xF button[type="submit"]'); await pg.wait_for_timeout(100)
    print("empty name blocked, sheet open:",await pg.is_visible("#xF"))
    await pg.fill("#xN","Kettlebell Swings <b>x</b>")
    await pg.click('#xF input[name="xc"][value="unten"] + span')
    await pg.select_option("#xEq","own")
    await pg.fill("#xM","Po, Rücken"); await pg.fill("#xCue","Hüfte kräftig nach vorn schieben, Arme bleiben locker.")
    await pg.click('#xF button[type="submit"]'); await pg.wait_for_timeout(150)
    await pg.screenshot(path=SHOTS+"x_list.png")
    print("cards in Eigene:",await pg.eval_on_selector_all("#exList h3","e=>e.map(x=>x.textContent)"))
    # appears in generator? run many quick workouts with Kraft
    found=await pg.evaluate("""()=>{return 0}""")
    await pg.click('.tab[data-v="heute"]'); await pg.click('#qCat [data-q="kraft"]')
    hits=0
    for i in range(12):
      await pg.click("#qGo"); await pg.wait_for_timeout(50)
      t=await pg.text_content("#shBody"); hits+= ("Kettlebell" in t)
      await pg.click('#shBody [data-a="close"]')
    print("quick kraft workouts containing custom:",hits,"/12")
    # workout editor select contains it
    await pg.click('.tab[data-v="workouts"]'); await pg.click("#wNew"); await pg.wait_for_timeout(100)
    opts=await pg.eval_on_selector_all("#edAdd option","e=>e.filter(o=>o.textContent.includes('Kettlebell')).map(o=>o.value+':'+o.textContent)")
    print("editor option:",opts)
    await pg.select_option("#edAdd",opts[0].split(':')[0]); await pg.click("#edAddB")
    await pg.click('#edF button[type="submit"]'); await pg.wait_for_timeout(100)
    print("workout card:",await pg.text_content("#wList .wcard p"))
    # delete exercise -> removed from workout
    await pg.click('.tab[data-v="uebungen"]'); await pg.click('#exCat [data-c="mine"]'); await pg.click("[data-xe]")
    await pg.click("#xDel"); print("confirm:",await pg.text_content("#dlgT")); await pg.click("#dlgY"); await pg.wait_for_timeout(100)
    await pg.click('.tab[data-v="workouts"]'); print("workout after delete:",await pg.text_content("#wList .wcard p"))
    print("ls exercises:",await pg.evaluate("JSON.parse(localStorage.getItem('bahnfrei.v1')).exercises.length"))
    print(errs or "no errors"); await b.close()
asyncio.run(main())

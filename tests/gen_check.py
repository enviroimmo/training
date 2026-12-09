"""Plan generator over all profiles: every session close to the wanted length, no jumps when joint-friendly, no exercise above the level.

  python3 tests/gen_check.py      (after python3 build.py)
"""
import pathlib, subprocess, sys, tempfile
root = pathlib.Path(__file__).resolve().parent.parent
s = (root / 'build' / 'artifact.html').read_text(encoding='utf-8')
code = 'const S={exercises:[]};' + s[s.index('const clamp='):s.index('/* ---------- Daten')] + 'rebuildEx();' + "\nlet bad=0,cnt=0,maxDev=0;\nfor(const goal of ['kraft','fit','allround','mobil'])for(const lvl of [1,2,3])for(const min of [10,15,25,40,60])for(const low of [false,true])for(const eq of [[],['kh','band','stuhl']])for(const focus of ['bal','oben','unten','core']){\n const p={goal,lvl,days:6,min,eq,low,warm:true,focus};\n for(let w=0;w<4;w++)for(let s=0;s<6;s++){const ses=makeSession(p,CYC[goal][s],{week:w,seed:goal+lvl+min+w+s});const st=steps(ses);cnt++;\n  const T=total(st),dev=Math.abs(T-min*60)/60; if(dev>maxDev)maxDev=dev;\n  if(!ses.items.length||dev>4){bad++; if(bad<6)console.log('BAD',goal,lvl,min,low,eq.length,focus,w,s,ses.items.length,(T/60).toFixed(1))}\n  if(low&&st.some(x=>EXI[x.ex].j)){console.log('JUMP in low',goal);bad++}\n  if(st.some(x=>EXI[x.ex].lv>lvl)){console.log('LEVEL');bad++}\n }}\nconsole.log('sessions',cnt,'bad',bad,'maxDev min',maxDev.toFixed(1));\n"
f = pathlib.Path(tempfile.mkdtemp()) / 'gen.js'
f.write_text(code, encoding='utf-8')
r = subprocess.run(['node', str(f)], capture_output=True, text=True)
print(r.stdout, r.stderr)
sys.exit(0 if ' bad 0 ' in r.stdout else 1)

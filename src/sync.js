/* ---------- Austausch: Export, Import, Abgleich ---------- */
const KINDS={workouts:normW,log:normL,exercises:normX};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const withTimeout=(p,ms,msg)=>Promise.race([p,new Promise((_,rej)=>setTimeout(()=>rej(Object.assign(new Error(msg),{network:true})),ms))]);
const lsGet=k=>{try{return localStorage.getItem(k)}catch(e){return null}};
const lsSet=(k,v)=>{try{if(v==null)localStorage.removeItem(k);else localStorage.setItem(k,v)}catch(e){}};
// everything the app keeps, as one JSON object (export file and the OneDrive file share this format)
// cloud: the OneDrive file also carries the Azure voice setup (key included), the downloadable backup never does
function exportData(o={}){
 const pc=S.plan?(S.plan.created||1):0;
 return{app:'bahnfrei',v:1,...(o.cloud?{azure:Azure.share()}:{}),saved:Date.now(),version:APP_VERSION,profile:clean(S.profile),plan:S.plan?clean(S.plan):null,
  meta:{profile:S.meta.profile||pc,plan:S.meta.plan||pc},
  workouts:S.workouts.map(clean),log:S.log.map(clean),exercises:S.exercises.map(clean),tomb:clean(S.tomb)};
}
// merge another copy into the local data: per item the newer change wins, deletions are kept as tombstones
function mergeData(R){
 if(!R||typeof R!=='object'||R.app!=='bahnfrei')throw new Error('Das ist keine Datei der Trainings-App.');
 let changed=false,push=false;const rt=R.tomb&&typeof R.tomb==='object'?R.tomb:{};
 for(const k in KINDS){
  const lt=S.tomb[k],r=rt[k]&&typeof rt[k]==='object'?rt[k]:{};
  for(const id in r){const v=+r[id]||0;if(!(lt[id]>=v)){lt[id]=v;changed=true}}
  for(const id in lt)if(!(+r[id]>=lt[id]))push=true;
 }
 for(const k in KINDS){
  const norm=KINDS[k],had=new Set(S[k].map(x=>x.id)),map=new Map(S[k].map(x=>[x.id,x])),rem=new Map();
  for(const raw of Array.isArray(R[k])?R[k]:[]){if(!raw||typeof raw.id!=='string')continue;const x=norm(raw);x._local=false;rem.set(x.id,x);const c=map.get(x.id);if(!c||(x.upd||0)>(c.upd||0)){map.set(x.id,x);changed=true}}
  for(const[id,x]of[...map]){const t=S.tomb[k][id];if(t&&t>=(x.upd||0)){map.delete(id);if(had.has(id))changed=true;continue}const r=rem.get(id);if(!r||(x.upd||0)>(r.upd||0))push=true}
  S[k]=[...map.values()];
 }
 const rm=R.meta&&typeof R.meta==='object'?R.meta:{};
 if(R.profile&&(+rm.profile||0)>(S.meta.profile||0)){S.profile=normP(R.profile);S.meta.profile=+rm.profile;changed=true}else if((S.meta.profile||0)>(+rm.profile||0))push=true;
 if((+rm.plan||0)>(S.meta.plan||0)){S.plan=normPlan(R.plan);S.meta.plan=+rm.plan;changed=true}else if((S.meta.plan||0)>(+rm.plan||0))push=true;
 const az=Azure.take(R.azure);if(az==='push')push=true;else if(az)changed=true;
 return{changed,push};
}
function importText(txt){
 let R;try{R=JSON.parse(String(txt||'').trim())}catch(e){toast('Das ist kein gültiger Datensatz');return false}
 const before={w:S.workouts.length,l:S.log.length,x:S.exercises.length};
 try{mergeData(R)}catch(e){toast(e.message);return false}
 rebuildEx();saveLocal();if(PLAT==='pwa')Cloud.dirty();render();
 const d=(a,b)=>Math.max(0,a-b);
 toast(`Übernommen: ${d(S.log.length,before.l)} Trainings, ${d(S.workouts.length,before.w)} Workouts, ${d(S.exercises.length,before.x)} Übungen`);
 return true;
}

/* ---------- OneDrive (nur installierbare App): Anmeldung mit PKCE, Microsoft Graph ---------- */
function CFG(){const c=window.BAHNFREI_CONFIG||{};return{clientId:String(c.clientId||'').trim(),tenantId:String(c.tenantId||'').trim()||'organizations',folder:String(c.oneDriveFolder||'Trainings-App').trim(),file:'bahnfrei-daten.json'}}
const SCOPES='openid profile offline_access User.Read Files.ReadWrite';
const b64url=b=>btoa(String.fromCharCode(...b)).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
const encPath=p=>p.split('/').map(encodeURIComponent).join('/');
const Auth={
 t:null,
 load(){try{this.t=JSON.parse(lsGet('bahnfrei.auth')||'null')}catch(e){this.t=null}},
 save(){lsSet('bahnfrei.auth',this.t?JSON.stringify(this.t):null)},
 redirectUri(){return location.origin+location.pathname.replace(/index\.html$/,'')},
 authority(){return`https://login.microsoftonline.com/${encodeURIComponent(CFG().tenantId)}/oauth2/v2.0`},
 async login(mode){
  if(!CFG().clientId){toast('OneDrive ist in config.js noch nicht eingerichtet');return}
  if(!navigator.onLine){toast('Für die Anmeldung braucht es Internet');return}
  if(!mode)mode=this.t?.username?'renew':'interactive';
  const silent=mode!=='interactive'&&!!this.t?.username;
  const verifier=b64url(crypto.getRandomValues(new Uint8Array(48)));
  const challenge=b64url(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(verifier))));
  const state=b64url(crypto.getRandomValues(new Uint8Array(16)));
  lsSet('bahnfrei.pkce',JSON.stringify({verifier,state,silent,fallback:mode==='renew',hash:location.hash}));
  const q=new URLSearchParams({client_id:CFG().clientId,response_type:'code',redirect_uri:this.redirectUri(),response_mode:'query',scope:SCOPES,state,code_challenge:challenge,code_challenge_method:'S256',prompt:silent?'none':'select_account'});
  if(this.t?.username)q.set('login_hint',this.t.username);
  if(silent)lsSet('bahnfrei.silentAt',String(Date.now()));
  location.assign(this.authority()+'/authorize?'+q.toString());
 },
 // Microsoft limits the sign-in of single-page apps to 24 hours; renew it silently while nothing is going on
 needsRenew(){if(!this.t?.username||!CFG().clientId)return false;if(this.t.needsLogin)return true;return!!this.t.rtExp&&this.t.rtExp-Date.now()<8*3600e3},
 safeToLeave(){
  if(!navigator.onLine||document.visibilityState!=='visible')return false;
  if(Date.now()-(+lsGet('bahnfrei.silentAt')||0)<10*60e3)return false;
  if(Date.now()-(+lsGet('bahnfrei.silentFail')||0)<6*3600e3)return false;
  if(!$('#pl').hidden||!$('#sheet').hidden||!$('#dlg').hidden)return false;
  const a=document.activeElement;if(a&&/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName))return false;
  return true;
 },
 autoRenew(){if(!this.needsRenew()||!this.safeToLeave())return false;this.login('silent');return true},
 async handleRedirect(){
  const q=new URLSearchParams(location.search);if(!q.has('code')&&!q.has('error'))return;
  let saved=null;try{saved=JSON.parse(lsGet('bahnfrei.pkce')||'null')}catch(e){}
  lsSet('bahnfrei.pkce',null);
  history.replaceState(null,'',this.redirectUri()+(saved?.hash||''));
  if(q.has('error')){
   if(saved?.silent&&saved.state===q.get('state')){
    if(saved.fallback){await this.login('interactive');return}
    lsSet('bahnfrei.silentFail',String(Date.now()));if(this.t){this.t.needsLogin=true;this.save()}return;
   }
   setTimeout(()=>toast('Anmeldung fehlgeschlagen: '+(q.get('error_description')||q.get('error')).slice(0,120)),400);return;
  }
  if(!saved||saved.state!==q.get('state')){setTimeout(()=>toast('Anmeldung abgebrochen, bitte erneut versuchen'),400);return}
  try{
   await this.token({grant_type:'authorization_code',code:q.get('code'),redirect_uri:this.redirectUri(),code_verifier:saved.verifier});
   const me=await G.req('GET','/me?$select=displayName,mail,userPrincipalName');
   Object.assign(this.t,{name:me.displayName||'',username:me.mail||me.userPrincipalName||'',needsLogin:false,rtExp:Date.now()+24*3600e3-15*60e3});
   this.save();lsSet('bahnfrei.silentFail',null);
   Cloud.justIn=saved.silent?'renewed':'new';
  }catch(e){setTimeout(()=>toast('Anmeldung fehlgeschlagen: '+(e.message||e)),400)}
 },
 async token(params){
  const body=new URLSearchParams({client_id:CFG().clientId,scope:SCOPES,...params});
  const r=await withTimeout(fetch(this.authority()+'/token',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body}),30000,'Anmeldedienst antwortet nicht');
  let j={};try{j=await r.json()}catch(e){}
  if(!r.ok){const e=new Error(j.error_description||j.error||'Anmeldung fehlgeschlagen');e.code=j.error;throw e}
  this.t={...(this.t||{}),access:j.access_token,refresh:j.refresh_token||this.t?.refresh,exp:Date.now()+((j.expires_in||3600)-120)*1000,needsLogin:false};this.save();
 },
 async accessToken(force){
  if(!this.t||this.t.needsLogin)throw{code:'login_required',message:'Nicht angemeldet'};
  if(!force&&this.t.access&&Date.now()<this.t.exp)return this.t.access;
  if(!this.t.refresh){this.t.needsLogin=true;this.save();throw{code:'login_required',message:'Anmeldung abgelaufen'}}
  try{await this.token({grant_type:'refresh_token',refresh_token:this.t.refresh})}
  catch(e){if(e.code&&e.code!=='temporarily_unavailable'){this.t.needsLogin=true;this.save();throw{code:'login_required',message:'Anmeldung abgelaufen'}}throw e}
  return this.t.access;
 },
 logout(){this.t=null;this.save()}
};
const G={
 base:'https://graph.microsoft.com/v1.0',
 async req(method,url,{body,headers={},ok=[]}={},attempt=0){
  const tok=await Auth.accessToken(attempt===1&&this._401);let r;
  try{r=await withTimeout(fetch(url.startsWith('http')?url:this.base+url,{method,headers:{Authorization:'Bearer '+tok,...headers},body}),60000,'OneDrive antwortet nicht')}
  catch(e){const err=new Error(e.message||'Keine Verbindung zu OneDrive');err.network=true;throw err}
  if(r.status===401&&attempt===0){this._401=true;return this.req(method,url,{body,headers,ok},1)}
  this._401=false;
  if((r.status===429||r.status===503||r.status===504)&&attempt<3){await sleep(Math.min(30,+(r.headers.get('Retry-After')||3))*1000);return this.req(method,url,{body,headers,ok},attempt+1)}
  if(!r.ok&&!ok.includes(r.status)){let j=null;try{j=await r.json()}catch(e){}const e=new Error(j?.error?.message||'OneDrive-Fehler '+r.status);e.status=r.status;throw e}
  if(r.status===204||ok.includes(r.status))return{_status:r.status};
  return(r.headers.get('content-type')||'').includes('json')?r.json():r;
 }
};
const Cloud={
 busy:false,again:false,timer:0,state:'idle',err:'',ver:0,justIn:false,folderOk:false,
 last:+lsGet('bahnfrei.lastSync')||0,
 configured(){return!!CFG().clientId},
 signedIn(){return!!Auth.t&&!Auth.t.needsLogin},
 isDirty(){return lsGet('bahnfrei.dirty')==='1'},
 dirty(){this.ver++;lsSet('bahnfrei.dirty','1');this.ui();this.schedule(3000)},
 schedule(ms){clearTimeout(this.timer);this.timer=setTimeout(()=>this.sync(),ms)},
 path(){const c=CFG();return`/me/drive/root:/${encPath(c.folder+'/'+c.file)}`},
 async ensureFolder(){
  if(this.folderOk)return;const f=CFG().folder;
  const g=await G.req('GET',`/me/drive/root:/${encPath(f)}`,{ok:[404]});
  if(g._status===404){await G.req('POST','/me/drive/root/children',{body:JSON.stringify({name:f,folder:{},'@microsoft.graph.conflictBehavior':'fail'}),headers:{'Content-Type':'application/json'},ok:[409]})}
  this.folderOk=true;
 },
 async sync(){
  if(PLAT!=='pwa')return;
  if(this.busy){this.again=true;return}
  if(!this.configured()||!this.signedIn()||!navigator.onLine){this.state=navigator.onLine?'idle':'offline';this.ui();return}
  this.busy=true;const v0=this.ver;this.ui();
  try{
   for(let round=0;round<4;round++){
    const meta=await G.req('GET',this.path(),{ok:[404]});
    let remote=null,tag=null;
    if(meta._status!==404){
     tag=meta.eTag;const url=meta['@microsoft.graph.downloadUrl'];
     const r=url?await withTimeout(fetch(url,{cache:'no-store'}),60000,'OneDrive antwortet nicht'):await G.req('GET',this.path()+':/content');
     remote=r&&typeof r.json==='function'?JSON.parse(await r.text()):r;
    }
    let res={changed:false,push:true};
    if(remote){res=mergeData(remote);if(res.changed){rebuildEx();saveLocal();changed()}}
    if(!res.push&&!this.isDirty())break;
    if(!tag)await this.ensureFolder();
    const up=await G.req('PUT',this.path()+':/content'+(tag?'':'?@microsoft.graph.conflictBehavior=fail'),{body:JSON.stringify(exportData({cloud:true})),headers:{'Content-Type':'application/json',...(tag?{'If-Match':tag}:{})},ok:[409,412]});
    if(up._status===409||up._status===412)continue;// another device wrote in between: merge again
    break;
   }
   if(this.ver===v0)lsSet('bahnfrei.dirty',null);
   this.last=Date.now();lsSet('bahnfrei.lastSync',String(this.last));this.state='ok';this.err='';
  }catch(e){
   if(e?.code==='login_required')this.state='login';
   else if(e?.network||!navigator.onLine)this.state='offline';
   else{this.state='error';this.err=e?.message||String(e)}
  }finally{
   this.busy=false;this.ui();
   if(this.again||this.ver!==v0){this.again=false;this.schedule(1500)}
  }
 },
 badge(){
  if(!this.configured())return{s:'local',t:'Nur auf diesem Gerät',h:'OneDrive ist in config.js noch nicht eingerichtet.'};
  if(!Auth.t)return{s:'local',t:'OneDrive verbinden',h:'Antippen, um dich mit Microsoft anzumelden'};
  if(Auth.t.needsLogin)return{s:'err',t:'Anmeldung nötig',h:'Antippen, um dich erneut anzumelden'};
  if(this.busy)return{s:'busy',t:'Gleiche ab …'};
  if(!navigator.onLine||this.state==='offline')return{s:'busy',t:'Offline, gespeichert',h:'Alles liegt auf diesem Gerät und wird abgeglichen, sobald wieder Internet da ist.'};
  if(this.state==='error')return{s:'err',t:'OneDrive-Fehler',h:this.err+' – antippen für einen neuen Versuch'};
  if(this.isDirty())return{s:'busy',t:'Änderungen ausstehend'};
  return{s:'ok',t:this.last?'Abgeglichen '+new Date(this.last).toLocaleTimeString('de-DE',{hour:'2-digit',minute:'2-digit'}):'OneDrive verbunden',h:'Mit OneDrive abgeglichen'};
 },
 click(){if(!this.configured())return toast('OneDrive ist noch nicht eingerichtet');if(!this.signedIn())return Auth.login();toast('Gleiche mit OneDrive ab …');this.schedule(0)},
 ui(){if(PLAT!=='pwa')return;const b=this.badge(),e=$('#sync');e.dataset.s=b.s;e.textContent=b.t;e.title=b.h||'';if(view==='verlauf'&&!$('#v-verlauf').hidden)rData()},
 async boot(){
  if('serviceWorker'in navigator&&location.protocol!=='file:'){try{await navigator.serviceWorker.register('sw.js')}catch(e){}}
  try{await navigator.storage?.persist?.()}catch(e){}
  Auth.load();await Auth.handleRedirect();
  const idle=ms=>Date.now()-(window._lastInput||0)>ms;
  for(const ev of['pointerdown','keydown'])addEventListener(ev,()=>{window._lastInput=Date.now()},true);
  addEventListener('online',()=>{this.schedule(800);setTimeout(()=>{if(idle(120e3))Auth.autoRenew()},3000)});
  addEventListener('offline',()=>this.ui());
  let hiddenAt=0;
  document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='hidden'){hiddenAt=Date.now();return}if(hiddenAt&&Date.now()-hiddenAt>30*60e3)setTimeout(()=>Auth.autoRenew(),2500);this.schedule(1200)});
  setInterval(()=>{if(document.visibilityState!=='visible')return;if(Auth.t?.needsLogin&&idle(5*60e3)&&Auth.autoRenew())return;this.schedule(0)},120000);
  if(this.justIn==='new')toast('Mit OneDrive verbunden'+(Auth.t?.name?' als '+Auth.t.name:''));
  this.justIn=false;this.ui();
  if(Auth.autoRenew())return;
  this.schedule(300);
 }
};
$('#sync').addEventListener('click',()=>{if(PLAT==='pwa')Cloud.click()});
$('#sync').addEventListener('keydown',e=>{if(PLAT==='pwa'&&(e.key==='Enter'||e.key===' ')){e.preventDefault();Cloud.click()}});

/* ---------- Installieren (nur installierbare App) ---------- */
let instEv=null;
addEventListener('beforeinstallprompt',e=>{e.preventDefault();instEv=e;$('#instTop').hidden=false;if(view==='verlauf')rData()});
addEventListener('appinstalled',()=>{instEv=null;$('#instTop').hidden=true;toast('App installiert');if(view==='verlauf')rData()});
async function install(){if(!instEv)return;instEv.prompt();try{await instEv.userChoice}catch(e){}instEv=null;$('#instTop').hidden=true;if(view==='verlauf')rData()}
$('#instTop').addEventListener('click',install);

/* ---------- Bereich „Daten“ im Verlauf ---------- */
function rData(){
 const d=$('#dPanel');if(!d)return;
 const n=`${S.log.length} Trainings, ${S.workouts.length} eigene Workouts, ${S.exercises.length} eigene Übungen`;
 if(PLAT==='artifact'){
  d.innerHTML=`<h2>Daten übertragen</h2><p class="mute">Für die installierbare App: Daten hier kopieren und dort im Verlauf unter „Abgleich und Sicherung“ einfügen. Enthalten sind ${n}, dein Profil und dein Plan.</p>
  <div class="row"><button class="btn" id="dCopy">Daten kopieren</button></div><textarea class="inp ta" id="dOut" rows="4" readonly hidden aria-label="Daten zum Kopieren"></textarea>`;
  $('#dCopy').onclick=async()=>{const txt=JSON.stringify(exportData());const o=$('#dOut');o.value=txt;
   try{await navigator.clipboard.writeText(txt);toast('Daten kopiert');o.hidden=true}
   catch(e){o.hidden=false;o.focus();o.select();toast('Bitte den markierten Text kopieren')}};
  return;
 }
 const b=Cloud.badge(),c=CFG(),signed=Cloud.signedIn();
 d.innerHTML=`<h2>Abgleich und Sicherung</h2>
 <p class="dst" data-s="${b.s}">${esc(b.t)}${Auth.t?.username?` <span class="mute" style="font-weight:400">· ${esc(Auth.t.username)}</span>`:''}</p>
 <p class="mute">${Cloud.configured()?`Tablet und PC gleichen sich über deinen OneDrive-Ordner „${esc(c.folder)}“ ab. Ohne Internet speichert die App alles auf dem Gerät und gleicht später ab.`:'Der OneDrive-Abgleich ist noch nicht eingerichtet. Deine Daten liegen nur auf diesem Gerät.'}${Cloud.state==='error'&&Cloud.err?' Letzter Fehler: '+esc(Cloud.err):''}</p>
 <div class="row">${Cloud.configured()?(signed?'<button class="btn" id="dSync">Jetzt abgleichen</button><button class="btn2" id="dOut2">Abmelden</button>':`<button class="btn" id="dIn">${Auth.t?.needsLogin?'Neu anmelden':'Mit Microsoft anmelden'}</button>`):''}${instEv?'<button class="btn2" id="dInst">App installieren</button>':''}</div>
 <h3 style="margin-top:6px">Sicherung</h3>
 <p class="mute">Enthält ${n}, dein Profil und deinen Plan. Beim Einlesen werden Daten zusammengeführt, nichts wird überschrieben.</p>
 <div class="row"><button class="btn2" id="dDl">Sicherung herunterladen</button><label class="btn2" style="cursor:pointer">Sicherung einlesen<input type="file" id="dFile" accept=".json,application/json" hidden></label><button class="btn2" id="dPaste">Aus der Claude-Fassung einfügen</button></div>
 <div id="dPasteBox" hidden><textarea class="inp ta" id="dIn2" rows="4" placeholder="In der Claude-Fassung unter Verlauf „Daten kopieren“ tippen und hier einfügen" aria-label="Daten einfügen"></textarea><div class="row" style="margin-top:8px"><button class="btn" id="dTake">Übernehmen</button></div></div>
 <p class="mute" style="font-size:13px">Version ${esc(APP_VERSION)}</p>`;
 $('#dSync')?.addEventListener('click',()=>{toast('Gleiche mit OneDrive ab …');Cloud.schedule(0)});
 $('#dIn')?.addEventListener('click',()=>Auth.login(Auth.t?.username?'renew':'interactive'));
 $('#dOut2')?.addEventListener('click',async()=>{if(await ask('Von OneDrive abmelden? Deine Daten bleiben auf diesem Gerät und in OneDrive.','Abmelden')){Auth.logout();Cloud.ui();rData()}});
 $('#dInst')?.addEventListener('click',install);
 $('#dDl').addEventListener('click',()=>{const blob=new Blob([JSON.stringify(exportData(),null,1)],{type:'application/json'}),u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download=`Trainings-App Sicherung ${localDay()}.json`;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),60000)});
 $('#dFile').addEventListener('change',async e=>{const f=e.target.files?.[0];if(f)importText(await f.text());e.target.value=''});
 $('#dPaste').addEventListener('click',()=>{$('#dPasteBox').hidden=false;$('#dIn2').focus()});
 $('#dTake').addEventListener('click',()=>{if(importText($('#dIn2').value))$('#dPasteBox').hidden=true});
}


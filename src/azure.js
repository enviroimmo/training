/* ---------- Azure-Stimmen (nur installierbare App) ----------
   Neural voices from the user's own Azure Speech resource. Key and region stay on this device (localStorage),
   never in the export, the OneDrive file or the repository. Every phrase is fetched once and kept in the Cache API,
   so announcements also work offline afterwards. */
const AZ_REGIONS=['westeurope','germanywestcentral','northeurope','swedencentral','switzerlandnorth','francecentral','uksouth','eastus','westus2'];
const AZ_CACHE='bfvoice-1';
const Azure={
 cfg:null,voices:[],ready:false,removedAt:+lsGet('bahnfrei.azureRemoved')||0,err:'',pending:new Map(),cur:null,curEl:null,seq:0,stored:0,
 load(){try{this.cfg=JSON.parse(lsGet('bahnfrei.azure')||'null')}catch(e){this.cfg=null}try{this.voices=JSON.parse(lsGet('bahnfrei.azureVoices')||'[]')}catch(e){this.voices=[]}this.ready=!!(this.cfg?.key&&this.cfg?.region&&this.cfg?.voice)},
 // a local change: stamp it, keep it and hand it to OneDrive so the other devices get the same voice
 change(){if(this.cfg){this.cfg.upd=Date.now();this.removedAt=0}else this.removedAt=Date.now();lsSet('bahnfrei.azureRemoved',this.removedAt?String(this.removedAt):null);this.save();if(PLAT==='pwa')Cloud.dirty()},
 stamp(){return this.cfg?.upd||this.removedAt||0},
 share(){return this.cfg?{key:this.cfg.key,region:this.cfg.region,voice:this.cfg.voice,upd:this.cfg.upd||0}:this.removedAt?{removed:true,upd:this.removedAt}:null},
 // setup from another device (via OneDrive): newer wins; returns true when applied, 'push' when ours is newer
 take(a){
  if(PLAT!=='pwa')return false;
  const t=a&&typeof a==='object'?+a.upd||0:0;
  if(t<=this.stamp())return this.stamp()>t?'push':false;
  if(a.removed){this.cfg=null;this.voices=[];this.removedAt=t;lsSet('bahnfrei.azureRemoved',String(t));this.save();if(UI.voice==='azure'){UI.voice='auto';saveUI()}setTimeout(rVoice,0);return true}
  if(typeof a.key!=='string'||typeof a.region!=='string'||typeof a.voice!=='string')return false;
  const first=!this.cfg,newRegion=this.cfg?.region!==a.region;
  this.cfg={key:a.key,region:a.region,voice:a.voice,upd:t};this.removedAt=0;lsSet('bahnfrei.azureRemoved',null);
  if(newRegion)this.voices=[];this.save();
  if(first&&UI.voice!=='azure'){UI.voice='azure';saveUI()}
  if(!this.voices.length)this.listVoices(a.key,a.region).then(v=>{this.voices=v;this.save();rVoice()}).catch(()=>{});
  setTimeout(rVoice,0);return true;
 },
 save(){lsSet('bahnfrei.azure',this.cfg?JSON.stringify(this.cfg):null);lsSet('bahnfrei.azureVoices',JSON.stringify(this.voices));this.ready=!!(this.cfg?.key&&this.cfg?.region&&this.cfg?.voice)},
 host(region){return`https://${encodeURIComponent(region||this.cfg.region)}.tts.speech.microsoft.com`},
 async listVoices(key,region){
  let r;
  try{r=await withTimeout(fetch(this.host(region)+'/cognitiveservices/voices/list',{headers:{'Ocp-Apim-Subscription-Key':key}}),20000,'Azure antwortet nicht')}
  catch(e){throw new Error('Keine Verbindung zu Azure. Prüfe Internet und Region.')}
  if(r.status===401||r.status===403)throw new Error('Azure lehnt den Schlüssel ab. Prüfe Schlüssel und Region.');
  if(!r.ok)throw new Error('Azure-Fehler '+r.status);
  const all=await r.json();
  return(Array.isArray(all)?all:[]).filter(v=>/^de-/i.test(v?.Locale||'')&&typeof v.ShortName==='string'&&!v.ShortName.includes(':'))
   .map(v=>({id:v.ShortName,name:String(v.LocalName||v.DisplayName||v.ShortName),g:v.Gender==='Female'?'weiblich':v.Gender==='Male'?'männlich':'',loc:String(v.Locale)}))
   .sort((a,b)=>(a.loc==='de-DE'?0:1)-(b.loc==='de-DE'?0:1)||a.name.localeCompare(b.name,'de'));
 },
 pickDefault(){const ids=this.voices.map(v=>v.id);return['de-DE-SeraphinaMultilingualNeural','de-DE-KatjaNeural','de-DE-ConradNeural'].find(x=>ids.includes(x))||ids[0]||''},
 ssml(t){
  const x=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
  const pct=Math.round((UI.rate-1)*100);
  return`<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="de-DE"><voice name="${x(this.cfg.voice)}"><prosody rate="${pct>=0?'+':''}${pct}%">${x(t)}</prosody></voice></speak>`;
 },
 key(t){return`https://bahnfrei.voice/${encodeURIComponent(this.cfg.voice)}/${Math.round(UI.rate*100)}/${encodeURIComponent(t)}`},
 get(t){
  const k=this.key(t);if(this.pending.has(k))return this.pending.get(k);
  const p=(async()=>{
   let c=null;
   try{c=await caches.open(AZ_CACHE);const hit=await c.match(k);if(hit)return await hit.arrayBuffer()}catch(e){}
   let r;
   try{r=await withTimeout(fetch(this.host()+'/cognitiveservices/v1',{method:'POST',headers:{'Ocp-Apim-Subscription-Key':this.cfg.key,'Content-Type':'application/ssml+xml','X-Microsoft-OutputFormat':'audio-24khz-48kbitrate-mono-mp3'},body:this.ssml(t)}),15000,'Azure antwortet nicht')}
   catch(e){const er=new Error(navigator.onLine?'Keine Verbindung zu Azure':'Offline, Ansage noch nicht gespeichert');er.network=true;throw er}
   if(!r.ok){const er=new Error(r.status===401||r.status===403?'Azure lehnt den Schlüssel ab':r.status===429?'Azure-Kontingent erreicht, später erneut':'Azure-Fehler '+r.status);er.status=r.status;throw er}
   const buf=await r.arrayBuffer();
   try{await c?.put(k,new Response(buf.slice(0),{headers:{'Content-Type':'audio/mpeg'}}));this.stored++}catch(e){}
   return buf;
  })();
  this.pending.set(k,p);p.then(()=>this.pending.delete(k),()=>this.pending.delete(k));
  return p;
 },
 // fetch the phrases of a workout ahead, in order, so the voice is ready when it is needed
 async prefetch(list){
  for(const t of list){if(!this.ready)return;try{await this.get(t)}catch(e){this.err=e.message;rDiag();if(e.status===401||e.status===403||e.network)return}}
  if(this.err&&!/Schlüssel/.test(this.err)){this.err='';rDiag()}
 },
 async play(t){
  const my=++this.seq;this.stop();
  let buf=null;
  try{buf=await Promise.race([this.get(t),sleep(2500).then(()=>null)])}catch(e){this.err=e.message;rDiag()}
  if(my!==this.seq)return;
  if(!buf){webSay(t);return}// not ready in time: say it once with the device voice
  audio();
  try{
   const ab=await AC.decodeAudioData(buf.slice(0));if(my!==this.seq)return;
   const src=AC.createBufferSource();src.buffer=ab;src.connect(AC.destination);
   src.onended=()=>{if(this.cur===src){this.cur=null;vState(false)}};
   this.cur=src;vState(true);src.start();
   if(this.err){this.err='';rDiag()}
  }catch(e){
   try{const a=new Audio(URL.createObjectURL(new Blob([buf],{type:'audio/mpeg'})));this.curEl=a;a.onended=()=>vState(false);vState(true);await a.play()}catch(e2){webSay(t)}
  }
 },
 stop(){try{this.cur?.stop()}catch(e){}this.cur=null;try{this.curEl?.pause()}catch(e){}this.curEl=null},
 async count(){try{const c=await caches.open(AZ_CACHE);return(await c.keys()).length}catch(e){return 0}}
};
Azure.load();
function rAz(){
 const box=$('#vAz');if(!box)return;
 const on=PLAT==='pwa'&&UI.voice==='azure';box.hidden=!on;if(!on)return;
 const setup=!Azure.ready||Azure.editing;
 $('#vAzSetup').hidden=!setup;$('#vAzOn').hidden=setup;
 if(setup){if(!$('#azReg').value)$('#azReg').value=Azure.cfg?.region||'westeurope';return}
 const sel=$('#azVoice');
 const vl=Azure.voices.length?Azure.voices:[{id:Azure.cfg.voice,name:Azure.cfg.voice.replace(/^[a-z]{2}-[A-Z]{2}-|Neural$/g,''),g:'',loc:Azure.cfg.voice.slice(0,5)}];
 sel.innerHTML=vl.map(v=>`<option value="${esc(v.id)}">${esc(v.name)}${v.g?' · '+v.g:''}${v.loc!=='de-DE'?' · '+esc(v.loc):''}</option>`).join('');
 sel.value=Azure.cfg.voice;
 Azure.count().then(n=>{const i=$('#azInfo');if(i)i.textContent=`Region ${Azure.cfg.region}. Neue Ansagen holt die App einmal von Azure und speichert sie auf diesem Gerät, gespeichert sind ${n}. Über OneDrive bekommen deine anderen Geräte dieselbe Stimme automatisch.`});
}
$('#azReg').insertAdjacentHTML('afterend',`<datalist id="azRegs">${AZ_REGIONS.map(r=>`<option value="${r}">`).join('')}</datalist>`);
$('#azGo').addEventListener('click',async()=>{
 const key=$('#azKey').value.trim(),region=$('#azReg').value.trim().toLowerCase().replace(/\s+/g,'');
 if(!key||!region){toast('Bitte Schlüssel und Region eintragen');return}
 audio();const b=$('#azGo');b.disabled=true;b.textContent='Prüfe …';
 try{
  const vs=await Azure.listVoices(key,region);if(!vs.length)throw new Error('Azure liefert für diese Region keine deutschen Stimmen');
  const keep=Azure.cfg?.voice;Azure.voices=vs;Azure.cfg={key,region,voice:vs.some(v=>v.id===keep)?keep:''};Azure.cfg.voice=Azure.cfg.voice||Azure.pickDefault();
  Azure.editing=false;Azure.err='';Azure.change();$('#azKey').value='';rVoice();toast('Azure verbunden');say(SAMPLE,true);
 }catch(e){toast(e.message);Azure.err=e.message;rDiag()}
 finally{b.disabled=false;b.textContent='Verbinden'}
});
$('#azVoice').addEventListener('change',e=>{Azure.cfg.voice=e.target.value;Azure.change();say(SAMPLE,true)});
$('#azEdit').addEventListener('click',()=>{Azure.editing=true;rAz();$('#azKey').focus()});
$('#azOff').addEventListener('click',async()=>{if(!(await ask('Azure-Stimme entfernen? Schlüssel und gespeicherte Ansagen werden gelöscht, über OneDrive auch auf deinen anderen Geräten.','Entfernen')))return;Azure.cfg=null;Azure.voices=[];Azure.change();try{await caches.delete(AZ_CACHE)}catch(e){}UI.voice='auto';saveUI();rVoice();toast('Azure-Stimme entfernt')});


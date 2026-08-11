"""The guided setup wizard as one self-contained page (inline CSS/JS, offline-safe).

Steps: 1 Permissions -> 2 Connect to server -> 3 Add cameras (Quick guided by IP, or paste
an RTSP URL directly, both with a live preview; or Bulk file import) -> 4 Streaming
(live flow animation + 'do not close').

Layout: the page is a full-height flex column so step 4 can hand the camera grid every
pixel the window has. Steps 1-3 stay a centred reading column — forms get worse, not
better, stretched across a maximized window. Step 4 embeds the grid from dashboard.py
directly instead of in an iframe, so there is one header, one footer and one scroll
context rather than two nested ones.
"""

from theme import TOKENS_CSS, BASE_CSS, SPINNER_CSS, BRAND_CSS
from brand import LOGO_MARK, FAVICON
from dashboard import DASH_CSS, DASH_JS, DASH_KPI_HTML, DASH_GRID_HTML, KPI_CSS

WIZARD_HTML = (r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Restreamer</title>
<link rel="icon" href='""" + FAVICON + r"""'>
<style>
""" + TOKENS_CSS + BASE_CSS + SPINNER_CSS + BRAND_CSS + KPI_CSS + DASH_CSS + r"""
  /* ---- app shell: full height, the page itself never scrolls ---- */
  body{display:flex;flex-direction:column;overflow:hidden}
  header{flex:0 0 auto;padding:12px 20px;border-bottom:1px solid var(--line);
    background:var(--surface-1);display:flex;align-items:center;gap:14px;min-width:0}
  .stepper{display:flex;gap:6px;margin-left:auto;flex-wrap:nowrap}
  .stepper .s{font-size:var(--t-sm);color:var(--muted);padding:4px 11px;border-radius:var(--r-pill);
    border:1px solid var(--line);white-space:nowrap;transition:all var(--dur) var(--ease)}
  .stepper .s.active{color:var(--text);border-color:var(--accent);background:var(--accent-dim)}
  .stepper .s.done{color:var(--live);border-color:var(--live-line);background:var(--live-dim)}

  /* min-height:0 is load-bearing — without it these flex children refuse to shrink
     and the page scrolls no matter what the grid does. */
  main{flex:1;min-height:0;display:flex;flex-direction:column}
  .step{display:none}
  .step.show{animation:fade .22s var(--ease)}
  .step:not(.wide).show{display:block;flex:1;min-height:0;overflow-y:auto;
    max-width:880px;width:100%;margin:0 auto;padding:26px 20px 40px}
  .step.wide.show{display:flex;flex-direction:column;flex:1;min-height:0;padding:0}
  @keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}

  h2{font-size:var(--t-xl);margin:0 0 6px}
  .lead{color:var(--muted);margin:0 0 20px;font-size:var(--t-base)}
  .card{background:var(--surface-2);border:1px solid var(--line-soft);border-radius:var(--r-lg);
    box-shadow:var(--shadow-2);padding:18px;margin-bottom:14px}
  .row{display:flex;align-items:center;gap:12px;padding:8px 0}
  .row .ic{width:22px;height:22px;flex:0 0 auto}
  label{display:block;font-size:var(--t-sm);color:var(--muted);margin:10px 0 4px}
  input[type=text],input[type=password],textarea{width:100%;background:var(--surface-1);
    color:var(--text);border:1px solid var(--line);border-radius:9px;padding:10px 12px;
    font-size:var(--t-base);font-family:inherit;transition:border-color var(--dur-fast)}
  input[type=text]:focus,input[type=password]:focus,textarea:focus{border-color:var(--accent);
    outline:none;box-shadow:0 0 0 3px #3b82f622}
  textarea{min-height:120px;resize:vertical;white-space:pre;font-family:var(--mono);font-size:var(--t-sm)}
  /* wizard buttons are the roomy kind; the dashboard's compact ones keep theme.py's size */
  .step button{padding:10px 16px;font-size:var(--t-base);border-radius:9px}
  .step .acts button{padding:4px 10px;font-size:var(--t-xs);border-radius:var(--r-sm)}
  .btns{display:flex;gap:10px;margin-top:18px;flex-wrap:wrap}
  .issues{list-style:none;padding:0;margin:10px 0 0}
  .issues li{padding:8px 10px;background:#3b0d0d33;border:1px solid var(--down-line);
    border-radius:var(--r-sm);margin:6px 0;font-size:var(--t-md)}
  .tabs{display:flex;gap:8px;margin-bottom:14px}
  .tab{padding:8px 14px;border-radius:9px;border:1px solid var(--line);background:var(--surface-1);
    color:var(--muted);cursor:pointer;font-size:var(--t-md);font-weight:600;
    transition:all var(--dur-fast)}
  .tab.active{color:var(--text);border-color:var(--accent);background:var(--accent-dim)}
  .found{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
  .found .ip{padding:6px 10px;border:1px solid var(--line);border-radius:var(--r-sm);
    background:var(--surface-1);cursor:pointer;font-size:var(--t-md);
    font-variant-numeric:tabular-nums;transition:border-color var(--dur-fast)}
  .found .ip:hover{border-color:var(--accent)}
  .preview{width:100%;max-height:320px;object-fit:contain;border-radius:var(--r-md);
    border:1px solid var(--line);background:#000}

  /* ---- step 4: one slim strip, the grid gets all remaining height ---- */
  .strip{flex:0 0 auto;display:flex;align-items:center;gap:12px;padding:10px 16px;
    border-bottom:1px solid var(--line);background:var(--surface-1);min-width:0}
  .strip h2{font-size:var(--t-base);margin:0;white-space:nowrap}
  .strip .live-note{color:var(--stall);font-size:var(--t-sm);white-space:nowrap;
    overflow:hidden;text-overflow:ellipsis;min-width:0}
  .strip .pills{margin-left:auto}
  .strip button{flex:0 0 auto;padding:6px 12px;font-size:var(--t-sm)}
</style>
</head>
<body>
<header>
  <div class="brand">
    <img src='""" + LOGO_MARK + r"""' alt="">
    <span class="wordmark">Restreamer</span>
    <span class="by">by samajh.ai</span>
  </div>
  <div class="stepper" id="stepper">
    <span class="s" data-n="1">1 · Permissions</span>
    <span class="s" data-n="2">2 · Server</span>
    <span class="s" data-n="3">3 · Cameras</span>
    <span class="s" data-n="4">4 · Streaming</span>
  </div>
</header>
<main>

<!-- STEP 1: permissions -->
<section class="step" id="step1">
  <h2>Permissions</h2>
  <p class="lead">Restreamer needs a few Windows permissions so it can start on power-on and reach the network.</p>
  <div class="card" id="permCard"><div class="muted"><span class="spinner"></span> checking…</div></div>
  <div class="btns">
    <button class="ghost" onclick="loadPerms()">Re-check</button>
    <button class="primary" onclick="fixPerms(this)">Grant / Fix</button>
    <button class="ok" onclick="go(2)">Continue →</button>
  </div>
</section>

<!-- STEP 2: server -->
<section class="step" id="step2">
  <h2>Connect to the cloud server</h2>
  <p class="lead">Checking that this machine can reach your streaming server.</p>
  <div class="card" id="serverCard"><div class="muted"><span class="spinner"></span> connecting…</div></div>
  <div class="btns">
    <button class="ghost" onclick="checkServer()">Retry</button>
    <button class="ok" id="serverNext" onclick="go(3)" disabled>Continue →</button>
  </div>
</section>

<!-- STEP 3: cameras -->
<section class="step" id="step3">
  <h2>Add cameras</h2>
  <p class="lead">Find a camera by IP, paste its RTSP URL, or import many at once.</p>
  <div class="tabs">
    <div class="tab active" id="tabQuick" onclick="tab('quick')">Quick (one camera)</div>
    <div class="tab" id="tabRtsp" onclick="tab('rtsp')">RTSP URL</div>
    <div class="tab" id="tabBulk" onclick="tab('bulk')">Bulk import</div>
  </div>

  <!-- quick -->
  <div id="quick">
    <div class="card">
      <button class="ghost" onclick="scan(this)">🔍 Scan network for cameras</button>
      <div class="found" id="found"></div>
      <label>Camera IP</label><input id="ip" type="text" placeholder="11.11.76.150">
      <div style="display:flex;gap:12px">
        <div style="flex:1"><label>Username</label><input id="user" type="text" value="admin"></div>
        <div style="flex:1"><label>Password</label><input id="pass" type="password" placeholder="camera password"></div>
      </div>
      <div class="btns"><button class="primary" onclick="testCam(this)">Test camera</button></div>
      <div id="testMsg" class="muted"></div>
    </div>
  </div>

  <!-- rtsp url -->
  <div id="rtsp" class="hide">
    <div class="card">
      <p class="muted" style="margin:0">Already know the camera's stream address? Paste it here —
        no scan, no path guessing.</p>
      <label>Camera RTSP URL</label>
      <input id="rtspUrl" type="text" placeholder="rtsp://admin:pass@11.11.76.150:554/profile1">
      <p class="muted" style="margin:8px 0 0">Special characters in the password must be
        URL-encoded — <code>@</code> becomes <code>%40</code>.</p>
      <div class="btns"><button class="primary" onclick="testRtsp(this)">Test URL</button></div>
      <div id="rtspMsg" class="muted"></div>
    </div>
  </div>

  <!-- bulk -->
  <div id="bulk" class="hide">
    <div class="card">
      <p class="muted">Upload or paste a list, one camera per line:
        <code>name, rtsp_url, pushed_stream</code></p>
      <input type="file" id="csvFile" accept=".csv,.conf,.txt" onchange="loadFile()" style="margin:8px 0">
      <label>…or paste here</label>
      <textarea id="csvText" placeholder="cam150, rtsp://admin:YourPass%40123@11.11.76.150:554/profile1, 150
cam160, rtsp://admin:YourPass%40123@11.11.76.160:554/profile1, 160"></textarea>
      <div class="btns"><button class="ok" onclick="importBulk(this)">Import &amp; start all</button></div>
      <div id="bulkMsg" class="muted"></div>
    </div>
  </div>

  <!-- shared preview + confirm (quick and rtsp tabs both land here) -->
  <div class="card hide" id="previewCard">
    <div class="row"><span class="pill ok">camera OK</span><span class="muted" id="camInfo"></span></div>
    <img class="preview" id="previewImg" alt="camera preview">
    <div style="display:flex;gap:12px">
      <div style="flex:1"><label>Camera name</label><input id="camName" type="text" placeholder="cam150"></div>
      <div style="flex:1"><label>Pushed stream <span class="muted">(blank = auto-assign from server)</span></label><input id="pushed" type="text" placeholder="auto"></div>
    </div>
    <div class="btns"><button class="ok" onclick="addCam(this)">▶ Start streaming this camera</button></div>
  </div>
</section>

<!-- STEP 4: streaming — one slim strip, then the grid takes the rest of the window -->
<section class="step wide" id="step4">
  <div class="strip">
    <h2>Streaming to the cloud</h2>
    <span class="live-note">⚠ Keep this running — closing the window keeps it streaming in the tray.</span>
""" + DASH_KPI_HTML + r"""
    <button class="ghost" onclick="go(3)">＋ Add camera</button>
  </div>
""" + DASH_GRID_HTML + r"""
</section>

</main>
<script>
""" + DASH_JS + r"""

let CUR=1, RTSP=null, CURTAB='quick';
function go(n){
  CUR=n;
  document.querySelectorAll('.step').forEach(s=>s.classList.remove('show'));
  document.getElementById('step'+n).classList.add('show');
  document.querySelectorAll('#stepper .s').forEach(s=>{
    const k=+s.dataset.n; s.classList.toggle('active',k===n); s.classList.toggle('done',k<n);
  });
  if(n===1) loadPerms();
  if(n===2) checkServer();
  // Poll only while the grid is on screen — the old build kept polling on every step.
  // fit() needs a frame: the section has just become visible, so it has no box yet.
  if(n===4){ startDash(); requestAnimationFrame(fit); } else { stopDash(); }
}
async function jget(u){const r=await fetch(u);return r.json();}
async function jpost(u,b){const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})});return r.json();}

// step 1
async function loadPerms(){
  const c=document.getElementById('permCard');
  c.innerHTML='<div class="muted"><span class="spinner"></span> checking…</div>';
  const p=await jget('/api/permissions');
  const row=(label,ok,note)=>`<div class="row"><span class="pill ${ok?'ok':'warn'}">${ok?'ok':'needed'}</span>
    <b>${label}</b><span class="muted" style="margin-left:auto">${note||''}</span></div>`;
  if(p.platform!=='nt'){
    c.innerHTML='<div class="row"><span class="pill ok">dev</span><b>Running on non-Windows (dev)</b></div>';
    return;
  }
  c.innerHTML=row('Auto-start on power-on',p.autostart,'runs in background after reboot')
    +'<div class="muted" style="margin-top:8px">Fixing will ask for administrator approval (UAC).</div>';
}
async function fixPerms(btn){btn.disabled=true;const t=btn.textContent;btn.textContent='Applying…';
  await jpost('/api/permissions/fix');btn.textContent=t;btn.disabled=false;loadPerms();}

// step 2
async function checkServer(){
  const c=document.getElementById('serverCard'),nx=document.getElementById('serverNext');
  c.innerHTML='<div class="muted"><span class="spinner"></span> connecting…</div>';nx.disabled=true;
  const r=await jget('/api/server/check');
  if(r.ok){
    c.innerHTML=`<div class="row"><span class="pill ok">connected</span><b>${r.host}:${r.port}</b>
      <span class="muted" style="margin-left:auto">RTSP responding ✓</span></div>`;
    nx.disabled=false;
  }else{
    let li=(r.possible_issues||[]).map(x=>`<li>${x}</li>`).join('');
    const label=(r.tcp_ok&&!r.rtsp_ok)?'TCP only — no RTSP':'not reachable';
    c.innerHTML=`<div class="row"><span class="pill bad">${label}</span><b>${r.host}:${r.port}</b></div>
      <ul class="issues">${li}</ul>`;
  }
}

// step 3 tabs
const TABS={quick:'tabQuick',rtsp:'tabRtsp',bulk:'tabBulk'};
function tab(which){
  for(const [panel,btn] of Object.entries(TABS)){
    document.getElementById(panel).classList.toggle('hide',panel!==which);
    document.getElementById(btn).classList.toggle('active',panel===which);
  }
  // a stream tested in one tab must not be addable from another
  CURTAB=which; RTSP=null;
  document.getElementById('previewCard').classList.add('hide');
}
function activeMsgId(){return CURTAB==='rtsp'?'rtspMsg':'testMsg';}
async function scan(btn){
  const f=document.getElementById('found');btn.disabled=true;const t=btn.textContent;btn.textContent='Scanning…';
  f.innerHTML='<span class="muted"><span class="spinner"></span> scanning the local network…</span>';
  const r=await jpost('/api/discovery/scan',{});
  btn.textContent=t;btn.disabled=false;
  if(!r.found||!r.found.length){f.innerHTML='<span class="muted">No cameras found on '+(r.subnet||'the network')+'. Enter the IP manually.</span>';return;}
  f.innerHTML='<span class="muted" style="width:100%">Found on '+r.subnet+' — click to use:</span>'+
    r.found.map(ip=>`<span class="ip" onclick="document.getElementById('ip').value='${ip}'">${ip}</span>`).join('');
}
async function testCam(btn){
  const ip=document.getElementById('ip').value.trim();
  if(!ip){msg('testMsg','Enter the camera IP first.');return;}
  btn.disabled=true;const t=btn.textContent;btn.textContent='Testing…';
  msg('testMsg','<span class="spinner"></span> trying to connect to the camera…');
  const user=document.getElementById('user').value,pass=document.getElementById('pass').value;
  const r=await jpost('/api/camera/test',{ip,user,password:pass});
  btn.textContent=t;btn.disabled=false;
  if(r.ok){onCameraOk(r);return;}
  // Auto-detect failed — hand off to the RTSP tab with a best-guess URL to edit.
  msg('testMsg','');
  const creds=user?encodeURIComponent(user)+':'+encodeURIComponent(pass)+'@':'';
  tab('rtsp');
  document.getElementById('rtspUrl').value='rtsp://'+creds+ip+':554/';
  msg('rtspMsg','<span class="pill warn">not detected</span> No common RTSP path worked for '+ip+
      ' — check the camera manual and edit the URL above.');
}
async function testRtsp(btn){
  const rtsp=document.getElementById('rtspUrl').value.trim();
  if(!rtsp){msg('rtspMsg','Paste the camera RTSP URL first.');return;}
  if(!/^rtsp:\/\//i.test(rtsp)){
    msg('rtspMsg','<span class="pill bad">invalid</span> The URL must start with <code>rtsp://</code>.');return;}
  btn.disabled=true;const t=btn.textContent;btn.textContent='Testing…';
  msg('rtspMsg','<span class="spinner"></span> trying to open the stream…');
  const r=await jpost('/api/camera/test',{rtsp});
  btn.textContent=t;btn.disabled=false;
  if(r.ok) onCameraOk(r);
  else msg('rtspMsg','<span class="pill bad">failed</span> '+(r.error||'could not open stream'));
}
function camNameFor(rtspUrl){
  const ip=CURTAB==='quick'?(document.getElementById('ip').value||'').trim():'';
  const host=ip||hostOf(rtspUrl);
  if(!host) return '';
  return /^\d+(\.\d+){3}$/.test(host) ? 'cam'+host.split('.').pop() : 'cam_'+host.replace(/[^A-Za-z0-9]+/g,'_');
}
function hostOf(rtspUrl){
  try{ const h=new URL(rtspUrl).hostname; if(h) return h; }catch(e){}
  const m=/^rtsp:\/\/(?:[^@/]*@)?\[?([^\]:/?#]+)/i.exec(rtspUrl||'');
  return m?m[1]:'';
}
function onCameraOk(r){
  RTSP=r.rtsp;
  document.getElementById('camInfo').textContent=r.info||'';
  document.getElementById('previewImg').src='/api/camera/preview?rtsp='+encodeURIComponent(r.rtsp)+'&t='+Date.now();
  const nameEl=document.getElementById('camName');
  if(!nameEl.value) nameEl.value=camNameFor(r.rtsp);
  document.getElementById('previewCard').classList.remove('hide');
  document.getElementById('previewCard').scrollIntoView({behavior:'smooth'});
  msg(activeMsgId(),'<span class="pill ok">connected</span> '+(r.info||''));
}
async function addCam(btn){
  const name=document.getElementById('camName').value.trim();
  let pushed=document.getElementById('pushed').value.trim();
  if(!name){alert('Enter a camera name.');return;}
  if(!RTSP){alert('Test a camera first.');return;}
  btn.disabled=true;
  let token='';
  if(!pushed){
    // Auto-allocate a fresh path + token from the server control API.
    btn.textContent='Assigning stream slot…';
    try{
      const a=await jpost('/api/camera/allocate',{name});
      if(!a.path) throw new Error(a.detail||'allocation failed');
      pushed=a.path; token=a.token;
    }catch(e){
      alert('Could not get a stream slot from the server: '+e.message+
            '\\nYou can type a pushed stream manually instead.');
      btn.disabled=false;btn.textContent='▶ Start streaming this camera';return;
    }
  }
  btn.textContent='Starting…';
  await jpost('/api/camera/add',{name,rtsp:RTSP,pushed_stream:pushed,token});
  // reset the entry panels for the next camera
  document.getElementById('previewCard').classList.add('hide');
  document.getElementById('camName').value='';document.getElementById('pushed').value='';
  document.getElementById('rtspUrl').value='';
  msg('rtspMsg','');msg('testMsg','');
  RTSP=null;
  btn.disabled=false;btn.textContent='▶ Start streaming this camera';
  go(4);
}
function loadFile(){
  const f=document.getElementById('csvFile').files[0];if(!f)return;
  const rd=new FileReader();rd.onload=e=>document.getElementById('csvText').value=e.target.result;rd.readAsText(f);
}
async function importBulk(btn){
  const text=document.getElementById('csvText').value;
  if(!text.trim()){msg('bulkMsg','Paste or upload a camera list first.');return;}
  btn.disabled=true;const t=btn.textContent;btn.textContent='Importing…';
  const r=await jpost('/api/cameras/import',{text});
  btn.textContent=t;btn.disabled=false;
  msg('bulkMsg','<span class="pill ok">done</span> added '+r.added+' — '+r.total+' total');
  setTimeout(()=>go(4),700);
}
function msg(id,html){document.getElementById(id).innerHTML=html;}

go(1);
</script>
</body>
</html>
""")

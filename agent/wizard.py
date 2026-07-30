"""The guided setup wizard as one self-contained page (inline CSS/JS, offline-safe).

Steps: 1 Permissions -> 2 Connect to server -> 3 Add cameras (Quick guided with live
preview, or Bulk file import) -> 4 Streaming (live flow animation + 'do not close').
"""

WIZARD_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Restreamer Setup</title>
<style>
  :root{--bg:#0b0f17;--panel:#131a26;--panel2:#0f1520;--line:#223047;--text:#e6edf6;
    --muted:#8598b0;--live:#22c55e;--stall:#f59e0b;--down:#ef4444;--accent:#3b82f6;}
  *{box-sizing:border-box}
  body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
    background:var(--bg);color:var(--text);min-height:100vh}
  header{padding:16px 22px;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:12px}
  header h1{font-size:16px;margin:0;font-weight:650}
  .stepper{display:flex;gap:6px;margin-left:auto;flex-wrap:wrap}
  .stepper .s{font-size:12px;color:var(--muted);padding:4px 10px;border-radius:999px;border:1px solid var(--line)}
  .stepper .s.active{color:var(--text);border-color:var(--accent);background:#0b2447}
  .stepper .s.done{color:var(--live);border-color:#14532d;background:#052e16}
  main{max-width:760px;margin:0 auto;padding:26px 20px 60px}
  .step{display:none}
  .step.show{display:block;animation:fade .25s ease}
  @keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1}}
  h2{font-size:20px;margin:0 0 6px}
  .lead{color:var(--muted);margin:0 0 20px;font-size:14px}
  .card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px;margin-bottom:14px}
  .row{display:flex;align-items:center;gap:12px;padding:8px 0}
  .row .ic{width:22px;height:22px;flex:0 0 auto}
  label{display:block;font-size:12px;color:var(--muted);margin:10px 0 4px}
  input[type=text],input[type=password],textarea{width:100%;background:var(--panel2);color:var(--text);
    border:1px solid var(--line);border-radius:9px;padding:10px 12px;font-size:14px;font-family:inherit}
  textarea{min-height:120px;resize:vertical;white-space:pre;font-family:ui-monospace,monospace;font-size:12px}
  button{background:var(--accent);color:#fff;border:0;border-radius:9px;padding:10px 16px;
    font-size:14px;font-weight:600;cursor:pointer}
  button.ghost{background:var(--panel2);color:var(--text);border:1px solid var(--line)}
  button.ok{background:var(--live)}
  button:disabled{opacity:.5;cursor:default}
  .btns{display:flex;gap:10px;margin-top:18px;flex-wrap:wrap}
  .pill{font-size:11px;font-weight:650;padding:3px 9px;border-radius:999px;text-transform:uppercase;letter-spacing:.4px}
  .pill.ok{color:var(--live);background:#052e16;border:1px solid #14532d}
  .pill.bad{color:var(--down);background:#3b0d0d;border:1px solid #7a1d1d}
  .pill.warn{color:var(--stall);background:#3a2a06;border:1px solid #78500a}
  .muted{color:var(--muted);font-size:13px}
  .issues{list-style:none;padding:0;margin:10px 0 0}
  .issues li{padding:8px 10px;background:#3b0d0d33;border:1px solid #7a1d1d;border-radius:8px;margin:6px 0;font-size:13px}
  .tabs{display:flex;gap:8px;margin-bottom:14px}
  .tab{padding:8px 14px;border-radius:9px;border:1px solid var(--line);background:var(--panel2);
    color:var(--muted);cursor:pointer;font-size:13px;font-weight:600}
  .tab.active{color:var(--text);border-color:var(--accent);background:#0b2447}
  .found{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
  .found .ip{padding:6px 10px;border:1px solid var(--line);border-radius:8px;background:var(--panel2);
    cursor:pointer;font-size:13px;font-variant-numeric:tabular-nums}
  .found .ip:hover{border-color:var(--accent)}
  .preview{width:100%;max-height:300px;object-fit:contain;border-radius:10px;border:1px solid var(--line);background:#000}
  .spinner{width:18px;height:18px;border:2px solid var(--line);border-top-color:var(--accent);
    border-radius:50%;display:inline-block;animation:spin 1s linear infinite;vertical-align:middle}
  @keyframes spin{to{transform:rotate(360deg)}}
  .banner{background:#3a2a0633;border:1px solid #78500a;color:#fde68a;border-radius:10px;padding:12px 14px;
    font-size:13px;margin-bottom:14px}
  iframe{width:100%;height:440px;border:1px solid var(--line);border-radius:12px;background:var(--bg)}
  .hide{display:none}
  a{color:var(--accent)}
</style>
</head>
<body>
<header>
  <h1>📡 Restreamer Setup</h1>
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
    <button onclick="fixPerms(this)">Grant / Fix</button>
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
  <p class="lead">Find a camera and preview it, or import many at once.</p>
  <div class="tabs">
    <div class="tab active" id="tabQuick" onclick="tab('quick')">Quick (one camera)</div>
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
      <div class="btns"><button onclick="testCam(this)">Test camera</button></div>
      <div id="testMsg" class="muted"></div>

      <div id="manualBox" class="hide">
        <label>Couldn't auto-detect — paste the full RTSP URL</label>
        <input id="rtspManual" type="text" placeholder="rtsp://admin:pass@11.11.76.150:554/profile1">
        <div class="btns"><button onclick="testManual(this)">Test URL</button></div>
      </div>
    </div>

    <div class="card hide" id="previewCard">
      <div class="row"><span class="pill ok">camera OK</span><span class="muted" id="camInfo"></span></div>
      <img class="preview" id="previewImg" alt="camera preview">
      <div style="display:flex;gap:12px">
        <div style="flex:1"><label>Camera name</label><input id="camName" type="text" placeholder="cam150"></div>
        <div style="flex:1"><label>Pushed stream <span class="muted">(blank = auto-assign from server)</span></label><input id="pushed" type="text" placeholder="auto"></div>
      </div>
      <div class="btns"><button class="ok" onclick="addCam(this)">▶ Start streaming this camera</button></div>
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
</section>

<!-- STEP 4: streaming -->
<section class="step" id="step4">
  <h2>Streaming to the cloud</h2>
  <div class="banner">⚠ Data is being sent to the cloud. <b>Keep this running.</b>
    Closing this window keeps it running in the system tray — do not fully quit the app.</div>
  <iframe id="dashFrame" src="about:blank"></iframe>
  <div class="btns">
    <button class="ghost" onclick="go(3)">＋ Add another camera</button>
  </div>
</section>

</main>
<script>
let CUR=1, RTSP=null;
function go(n){
  CUR=n;
  document.querySelectorAll('.step').forEach(s=>s.classList.remove('show'));
  document.getElementById('step'+n).classList.add('show');
  document.querySelectorAll('#stepper .s').forEach(s=>{
    const k=+s.dataset.n; s.classList.toggle('active',k===n); s.classList.toggle('done',k<n);
  });
  if(n===1) loadPerms();
  if(n===2) checkServer();
  if(n===4){ const f=document.getElementById('dashFrame'); if(f.src.endsWith('about:blank')) f.src='/dashboard'; }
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
      <span class="muted" style="margin-left:auto">server reachable ✓</span></div>`;
    nx.disabled=false;
  }else{
    let li=(r.possible_issues||[]).map(x=>`<li>${x}</li>`).join('');
    c.innerHTML=`<div class="row"><span class="pill bad">not reachable</span><b>${r.host}:${r.port}</b></div>
      <ul class="issues">${li}</ul>`;
  }
}

// step 3 tabs
function tab(which){
  document.getElementById('quick').classList.toggle('hide',which!=='quick');
  document.getElementById('bulk').classList.toggle('hide',which!=='bulk');
  document.getElementById('tabQuick').classList.toggle('active',which==='quick');
  document.getElementById('tabBulk').classList.toggle('active',which==='bulk');
}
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
  const r=await jpost('/api/camera/test',{ip,user:document.getElementById('user').value,password:document.getElementById('pass').value});
  btn.textContent=t;btn.disabled=false;
  if(r.ok){document.getElementById('manualBox').classList.add('hide');onCameraOk(r);}
  else{msg('testMsg','');document.getElementById('manualBox').classList.remove('hide');
    document.getElementById('rtspManual').value='rtsp://'+ip+':554/';}
}
async function testManual(btn){
  const rtsp=document.getElementById('rtspManual').value.trim();
  if(!rtsp){return;}
  btn.disabled=true;const t=btn.textContent;btn.textContent='Testing…';
  const r=await jpost('/api/camera/test',{rtsp});
  btn.textContent=t;btn.disabled=false;
  if(r.ok) onCameraOk(r); else msg('testMsg','<span class="pill bad">failed</span> '+(r.error||'could not open stream'));
}
function onCameraOk(r){
  RTSP=r.rtsp;
  document.getElementById('camInfo').textContent=r.info||'';
  document.getElementById('previewImg').src='/api/camera/preview?rtsp='+encodeURIComponent(r.rtsp)+'&t='+Date.now();
  const ip=(document.getElementById('ip').value||'').trim();
  if(ip&&!document.getElementById('camName').value) document.getElementById('camName').value='cam'+ip.split('.').pop();
  document.getElementById('previewCard').classList.remove('hide');
  document.getElementById('previewCard').scrollIntoView({behavior:'smooth'});
  msg('testMsg','<span class="pill ok">connected</span> '+(r.info||''));
}
async function addCam(btn){
  const name=document.getElementById('camName').value.trim();
  let pushed=document.getElementById('pushed').value.trim();
  if(!name){alert('Enter a camera name.');return;}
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
  // reset quick panel for next camera
  document.getElementById('previewCard').classList.add('hide');
  document.getElementById('camName').value='';document.getElementById('pushed').value='';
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
"""

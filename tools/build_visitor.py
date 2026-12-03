"""Builds the visitors' page (your-website/lights/) from the Tree Arcade: the same games, but the
lights go to the tree through the public relay, one player at a time, plus what's playing and
voting for the next song. Nothing for setup, wiring, brightness or the show itself.

    python tools/build_visitor.py      -> relay_web/web/index.html (+ the relay program beside it)
"""
import json, shutil
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
OUT = APP / "relay_web"


def rep(s, old, new):
    assert s.count(old) == 1, old[:70]
    return s.replace(old, new, 1)


def show_name():
    """data/show.json {"name": "..."} - shown on the visitors' page"""
    try:
        return json.loads((APP / "data" / "show.json").read_text(encoding="utf-8"))["name"]
    except Exception:
        return "Our Light Show"


def main():
    name = show_name()
    s = (APP / "pixel_preview" / "arcade.html").read_text(encoding="utf-8")
    s = rep(s, "<title>Tree Arcade – 10×50 simulator</title>", f"<title>{name} – play on the tree</title>")
    # on a phone: what's on + votes first, then the game controller, the simulated tree last
    s = rep(s, "</style></head>", "@media (max-width:760px){body{gap:14px;padding:12px}#vbar{order:0}.phone{order:1}.yard{order:2}}"
            + chr(10) + "</style></head>")
    # the owner's tools go: show countdown button, setup row, queue simulator, the simulator's pretend song info
    s = rep(s, '<button class="big" id="cdBtn"', '<button class="big" id="cdBtn" hidden')
    s = rep(s, '<div class="sim" style="flex-wrap:wrap;max-width:300px;justify-content:center">',
            '<div class="sim" style="display:none">')
    s = rep(s, '<div class="sim">Simulate people waiting in line:', '<div class="sim" style="display:none">Simulate people waiting in line:')
    s = rep(s, '<div class="np"><div class="muted">🎶 Now playing on the tree</div>',
            '<div class="np" style="display:none"><div class="muted">🎶 Now playing on the tree</div>')
    s = rep(s, '<div class="muted" id="lineInfo"></div>', '<div class="muted" id="lineInfo" style="display:none"></div>')
    # the visitor bar: what's on, votes, whose turn it is
    s = rep(s, "<body>\n", """<body>
<div id="vbar" style="width:100%;max-width:760px;background:#101a30;border-radius:16px;padding:14px 16px;box-sizing:border-box">
  <div style="font-size:20px;font-weight:800">🎄 {name}</div>
  <div id="vNow" class="muted" style="font-size:15px;margin-top:4px">Connecting to the lights…</div>
  <div id="vTurn" style="margin-top:8px;font-weight:700"></div>
  <div style="margin-top:10px;font-weight:700">🗳 Vote for the next song</div>
  <div id="vVote" style="display:flex;flex-wrap:wrap;gap:8px;margin-top:6px"></div>
  <div id="vMsg" class="muted" style="margin-top:6px"></div>
</div>
""")
    s = s.replace("🎄 {name}</div>", f"🎄 {name}</div>")
    # lights go through the relay, only while it's this phone's turn
    s = rep(s, "sending=true;fetch('/frame',{method:'POST',body:out}).then(r=>{$('bridgeInfo').textContent=r.status===409?'🎶 A song is playing - your game goes on the tree when it ends':'';$('songWait').style.display=r.status===409?'block':'none';}).catch(()=>{$('bridgeInfo').textContent='⚠ tree not answering - retrying';}).finally(()=>sending=false);",
            "if(RELAY.mine&&RELAY.ws&&RELAY.ws.readyState===1)RELAY.ws.send(out);")
    s = rep(s, "  if(!wiringTest&&!['count','game','over'].includes(mode))return;",
            "  if(!['game','over'].includes(mode))return;")
    s = rep(s, "function setMode(m){mode=m;", "function setMode(m){relayMode(m);mode=m;")
    s = rep(s, "$('realOut').onchange();", "")
    s = s.replace("</body>", """<script>
const RELAY={ws:null,mine:false};
const NAMES={cdrom:'CD-ROM Lounge',skating:'Skating',wizards:'Wizards in Winter',merry:'Merry Christmas',carol:'Carol of the Bells'};
let NEED_LOC=false;
function getPass(){            // only people at the show can play or vote: the phone shares its location once
  const p=JSON.parse(localStorage.getItem('lsPass')||'null');
  if(!NEED_LOC)return Promise.resolve('');
  if(p&&p.exp>Date.now())return Promise.resolve(p.t);
  return new Promise(res=>{
    if(!navigator.geolocation){vSay('Your phone can\'t share its location, so it can\'t play on the tree.');return res(null);}
    vSay('📍 Checking you\'re at the light show…');
    navigator.geolocation.getCurrentPosition(async pos=>{
      try{const r=await fetch('/lights/api/here',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({lat:pos.coords.latitude,lon:pos.coords.longitude,acc:pos.coords.accuracy})});
        const x=await r.json();
        if(x.ok){localStorage.setItem('lsPass',JSON.stringify({t:x.pass,exp:Date.now()+(x.hours||3)*3600e3-60e3}));vSay('');res(x.pass);}
        else if(x.error==='later'){vSay('📍 Too many location checks right now - please try again in a little while.');res(null);}
        else{vSay('🎄 Playing on the tree and voting are only for people at the light show. Come see it in person!');res(null);}
      }catch(e){res(null);}
    },()=>{vSay('📍 To play on the real tree, allow your location (we only check you\'re at the show - it isn\'t kept).');res(null);},
    {enableHighAccuracy:true,timeout:15000,maximumAge:60000});
  });
}
function vSay(t){document.getElementById('vMsg').textContent=t;}
function relayMode(m){
  if(!RELAY.ws||RELAY.ws.readyState!==1)return;
  if(m==='game')getPass().then(p=>{if(p!==null&&RELAY.ws&&RELAY.ws.readyState===1)RELAY.ws.send('want:'+p);});
  if(m==='show'&&mode!=='show')RELAY.ws.send('done');
}
function relayConnect(){
  const ws=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/lights/ws/play');
  ws.binaryType='arraybuffer';RELAY.ws=ws;
  ws.onopen=()=>{if(mode==='game')relayMode('game');};
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.type!=='turn')return;RELAY.mine=m.yours;
    if(m.need_location){localStorage.removeItem('lsPass');document.getElementById('vTurn').textContent='📍 Share your location to play on the real tree (only people at the show can).';return;}
    document.getElementById('vTurn').textContent=m.yours?'✨ You\\'re on the tree! Look at it while you play.'
      :m.timeout?'Your turn ended (no moves for a while). Start a game to play again.'
      :`Someone is playing on the tree. You're number ${m.place} in line - start a game and it goes on the tree when it's your turn.`;};
  ws.onclose=()=>{RELAY.mine=false;setTimeout(relayConnect,3000);};
}
async function relayState(){
  try{const r=await fetch('/lights/api/state',{cache:'no-store'});const st=await r.json();
    NEED_LOC=!!st.need_location;
    const v=document.getElementById('vNow');
    document.getElementById('songWait').style.display=(st.online&&st.phase==='song')?'block':'none';
    if(!st.online){v.textContent='The lights are off right now (they run every evening).';}
    else{let t=st.phase==='song'?`🎶 Playing now: ${NAMES[st.song]||st.song||'a song'}`:st.phase==='game'?'🎮 Someone is playing a game on the tree'
        :st.phase==='night'?'The lights are off for the night - see you tomorrow evening!':'✨ Light patterns';
      if(st.phase==='patterns'&&st.next_in!=null)t+=` · next song in ${Math.floor(st.next_in/60)}:${String(st.next_in%60).padStart(2,'0')}`;
      v.textContent=t;}
    const box=document.getElementById('vVote');
    if(box.dataset.songs!==String(st.songs)){box.dataset.songs=String(st.songs);box.innerHTML='';
      (st.songs||[]).forEach(k=>{const b=document.createElement('button');b.className='tile';b.style.background='#2a7a4a';b.style.padding='10px 12px';
        b.dataset.k=k;b.onclick=()=>vote(k);box.appendChild(b);});}
    box.querySelectorAll('button').forEach(b=>{const n=(st.votes||{})[b.dataset.k]||0;b.textContent=(NAMES[b.dataset.k]||b.dataset.k)+(n?` (${n})`:'');});
  }catch(e){}
}
async function vote(k){
  const p=await getPass();if(p===null)return;
  const r=await fetch('/lights/api/vote',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({song:k,pass:p})});
  const x=await r.json();document.getElementById('vMsg').textContent=x.ok?`Thanks! You voted for ${NAMES[k]||k}. The song with the most votes plays next.`:(x.error||'Voting is closed right now');
  relayState();
}
relayConnect();relayState();setInterval(relayState,3000);
// the owner sets the show's spot once: open /lights/?sethome=<key> standing at the show
(function(){const k=new URLSearchParams(location.search).get('sethome');if(!k)return;
  const b=document.createElement('button');b.className='big';b.textContent='📍 This is where the light show is';
  b.style.margin='10px 0';document.getElementById('vbar').appendChild(b);
  b.onclick=()=>navigator.geolocation.getCurrentPosition(async pos=>{
    const r=await fetch('/lights/api/sethome',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({key:k,lat:pos.coords.latitude,lon:pos.coords.longitude,radius_m:300})});
    b.textContent=r.ok?'✅ Saved: only people within about 300 m can play or vote now':'⚠ Not saved (wrong key?)';
  },()=>{b.textContent='⚠ Allow location for this page, then tap again';},{enableHighAccuracy:true,timeout:20000});
})();
</script>
</body>""")
    (OUT / "web").mkdir(parents=True, exist_ok=True)
    (OUT / "web" / "index.html").write_text(s, encoding="utf-8")
    shutil.copy(APP / "tools" / "lights_relay.py", OUT / "lights_relay.py")
    print("built", OUT / "web" / "index.html")


if __name__ == "__main__":
    main()

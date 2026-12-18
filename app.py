from flask import Flask, request, jsonify
import yt_dlp, traceback, subprocess, time, re
from flask import Response

import os, sys, webbrowser, threading
BASE = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
_qjs = os.path.join(BASE, "qjs.exe")
_ff = os.path.join(BASE, "ffmpeg.exe")
RUNTIMES = {"quickjs": {"path": _qjs}} if os.path.exists(_qjs) else {"node": {}}
FFMPEG = _ff if os.path.exists(_ff) else "ffmpeg"
app = Flask(__name__)

PAGE = r"""<!doctype html>
<html><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PipeDesk</title>
<style>
:root{--bg:#0f0f13;--card:#1a1a22;--acc:#ff4757;--txt:#f1f1f5;--mut:#8b8b9a}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;background:var(--bg);color:var(--txt);font-family:system-ui,sans-serif}
header{position:sticky;top:0;z-index:10;background:rgba(15,15,19,.92);
  backdrop-filter:blur(10px);padding:12px;display:flex;gap:8px;align-items:center}
.logo{font-weight:800;font-size:18px;color:var(--acc)}
#q{flex:1;min-width:0;padding:11px 14px;border-radius:24px;border:1px solid #2a2a35;
  background:var(--card);color:var(--txt);font-size:15px;outline:none;transition:.2s}
#q:focus{border-color:var(--acc);box-shadow:0 0 0 3px rgba(255,71,87,.2)}
button{border:0;cursor:pointer;font-size:15px;transition:transform .15s,background .2s,opacity .2s}
button:active{transform:scale(.92)}
#go{background:var(--acc);color:#fff;border-radius:50%;width:42px;height:42px}
#go:hover{background:#ff6b7a}
#player-wrap{position:sticky;top:66px;z-index:9;background:#000;max-height:0;overflow:hidden;
  transition:max-height .35s ease}
#player-wrap.open{max-height:520px}
video{width:100%;max-height:300px;display:block;background:#000}
.pbar{display:flex;gap:8px;align-items:center;padding:8px 12px;background:var(--card)}
.ptitle{flex:1;font-size:13px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.chip{background:#2a2a35;color:var(--txt);padding:7px 12px;border-radius:16px;font-size:13px}
.chip.on{background:var(--acc)}
#results{padding:6px 12px 40px;display:grid;gap:14px}
.card{background:var(--card);border-radius:14px;overflow:hidden;cursor:pointer;
  animation:rise .35s ease both;transition:transform .15s,box-shadow .2s}
.card:active{transform:scale(.97)}
.card:hover{box-shadow:0 6px 20px rgba(0,0,0,.4)}
.thumb{position:relative;aspect-ratio:16/9;background:#222}
.thumb img{width:100%;height:100%;object-fit:cover;display:block}
.dur{position:absolute;right:8px;bottom:8px;background:rgba(0,0,0,.8);
  padding:2px 6px;border-radius:5px;font-size:12px}
.info{padding:10px 12px}
.title{font-size:15px;font-weight:600;line-height:1.3}
.ch{color:var(--mut);font-size:13px;margin-top:4px}
.card.loading .thumb::after{content:"";position:absolute;inset:0;
  background:rgba(0,0,0,.5);}
.card.loading .thumb::before{content:"";position:absolute;z-index:2;top:50%;left:50%;
  width:30px;height:30px;margin:-15px;border:3px solid #fff4;border-top-color:#fff;
  border-radius:50%;animation:spin .7s linear infinite}
.skel{height:230px;border-radius:14px;
  background:linear-gradient(90deg,#1a1a22 25%,#252530 50%,#1a1a22 75%);
  background-size:200% 100%;animation:shine 1.2s infinite}
#toast{position:fixed;left:12px;right:12px;bottom:20px;background:#3a1218;
  border:1px solid var(--acc);padding:12px 14px;border-radius:12px;font-size:13px;
  transform:translateY(150%);transition:transform .3s;z-index:20}
#toast.show{transform:translateY(0)}
.empty{text-align:center;color:var(--mut);padding:60px 20px}
@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes shine{to{background-position:-200% 0}}
</style></head><body>
<header>
  <span class="logo">▶ Pipe</span>
  <input id="q" placeholder="Search YouTube" enterkeyhint="search">
  <button id="go" onclick="search()">🔍</button>
</header>

<div id="player-wrap">
  <video id="player" controls playsinline></video>
  <div class="pbar">
    <div class="ptitle" id="ptitle"></div>
    <button class="chip" id="qBtn" onclick="cycleQ()">360p</button>
    <button class="chip" id="audioBtn" onclick="toggleAudio()">🎧 Audio</button>
    <button class="chip" onclick="closePlayer()">✕</button>
  </div>
</div>

<div id="results"><div class="empty">Search for something to start 👆</div></div>
<div id="toast"></div>

<script>
const quals=[360,480,720];let qi=0;
function cycleQ(){qi=(qi+1)%3;$('qBtn').textContent=quals[qi]+'p';if(current&&cardEl)play(current,cardEl)}
let audioOnly=false, current=null, cardEl=null;
const $=id=>document.getElementById(id);

$('q').addEventListener('keydown',e=>{if(e.key==='Enter')search()});

function toast(msg){
  const t=$('toast');t.textContent=msg;t.classList.add('show');
  clearTimeout(t._h);t._h=setTimeout(()=>t.classList.remove('show'),6000);
}
function fmt(s){
  if(!s)return '';
  s=Math.floor(s);const h=Math.floor(s/3600),m=Math.floor(s%3600/60),r=s%60;
  const p=n=>String(n).padStart(2,'0');
  return h?h+':'+p(m)+':'+p(r):m+':'+p(r);
}
async function search(){
  const q=$('q').value.trim();if(!q)return;
  const box=$('results');box.textContent='';
  for(let i=0;i<4;i++){const s=document.createElement('div');s.className='skel';box.append(s)}
  try{
    const r=await fetch('/api/search?q='+encodeURIComponent(q));
    const data=await r.json();
    if(!r.ok)throw new Error(data.error||'Search failed');
    box.textContent='';
    if(!data.length){box.innerHTML='<div class="empty">No results</div>';return}
    data.forEach((v,i)=>{
      const c=document.createElement('div');c.className='card';
      c.style.animationDelay=(i*50)+'ms';
      const th=document.createElement('div');th.className='thumb';
      const img=document.createElement('img');img.src=v.thumb;img.loading='lazy';
      th.append(img);
      if(v.duration){const d=document.createElement('div');d.className='dur';
        d.textContent=fmt(v.duration);th.append(d)}
      const info=document.createElement('div');info.className='info';
      const t=document.createElement('div');t.className='title';t.textContent=v.title;
      const ch=document.createElement('div');ch.className='ch';ch.textContent=v.channel||'';
      info.append(t,ch);c.append(th,info);
      c.onclick=()=>play(v,c);
      box.append(c);
    });
  }catch(e){box.textContent='';toast('Search error: '+e.message)}
}
async function play(v,card){
  current=v;
  if(cardEl)cardEl.classList.remove('loading');
  cardEl=card;card.classList.add('loading');
  try{
    const r=await fetch('/api/stream?id='+v.id+'&audio='+(audioOnly?1:0)+'&q='+quals[qi]);
    const data=await r.json();
    if(!r.ok)throw new Error(data.error||'Could not get stream');
    const p=$('player');
    p.src=data.url;
    $('ptitle').textContent=v.title;
    $('player-wrap').classList.add('open');
    window.scrollTo({top:0,behavior:'smooth'});
    await p.play();
  }catch(e){toast('Play error: '+e.message)}
  card.classList.remove('loading');
}
$('player').addEventListener('error',()=>{
  if($('player').src)toast('The browser could not play this stream (blocked or unsupported format).');
});
function toggleAudio(){
  audioOnly=!audioOnly;
  $('audioBtn').classList.toggle('on',audioOnly);
  if(current&&cardEl)play(current,cardEl);
}
function closePlayer(){
  const p=$('player');p.pause();p.removeAttribute('src');p.load();
  $('player-wrap').classList.remove('open');
}
</script></body></html>"""

@app.route("/")
def home():
    return PAGE

def ydl_opts(extra=None):
    o = {"quiet": True, "no_warnings": True, "js_runtimes": RUNTIMES}
    if extra:
        o.update(extra)
    return o

@app.route("/api/search")
def search():
    q = request.args.get("q", "")
    try:
        with yt_dlp.YoutubeDL(ydl_opts({"extract_flat": True})) as y:
            info = y.extract_info(f"ytsearch12:{q}", download=False)
        return jsonify([{
            "id": e["id"],
            "title": e.get("title"),
            "channel": e.get("channel") or e.get("uploader"),
            "duration": e.get("duration"),
            "thumb": f"https://i.ytimg.com/vi/{e['id']}/mqdefault.jpg",
        } for e in info["entries"]])
    except Exception as ex:
        traceback.print_exc()
        return jsonify({"error": str(ex)[:300]}), 500

CACHE = {}

def get_formats(vid):
    c = CACHE.get(vid)
    if c and time.time() - c[0] < 1800:
        return c[1]
    opts = ydl_opts({"ignore_no_formats_error": True, "check_formats": False})
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info("https://www.youtube.com/watch?v=" + vid, download=False)
    fm = [f for f in info.get("formats", [])
          if f.get("url") and f.get("protocol") in ("https", "http")]
    CACHE[vid] = (time.time(), fm)
    return fm

def best(lst):
    return max(lst, key=lambda f: ((f.get("height") or 0), (f.get("tbr") or 0))) if lst else None

def pick(fm, q, audio):
    nov = lambda f: f.get("vcodec") in (None, "none")
    noa = lambda f: f.get("acodec") in (None, "none")
    if audio:
        aud = [f for f in fm if nov(f) and not noa(f)]
        m4a = [f for f in aud if f.get("ext") == "m4a"]
        return max(m4a or aud, key=lambda f: f.get("tbr") or 0), None
    h = lambda f: (f.get("height") or 0) <= q
    muxed = best([f for f in fm if not nov(f) and not noa(f) and h(f)])
    if q <= 360 and muxed:
        return muxed, None
    vid = best([f for f in fm if noa(f) and not nov(f) and h(f)
                and str(f.get("vcodec", "")).startswith("avc1")])
    aud = [f for f in fm if nov(f) and not noa(f) and f.get("ext") == "m4a"]
    if vid and aud and (not muxed or (vid.get("height") or 0) > (muxed.get("height") or 0)):
        return vid, max(aud, key=lambda f: f.get("tbr") or 0)
    return muxed, None

@app.route("/api/stream")
def stream():
    vid = request.args.get("id")
    q = int(request.args.get("q", 360))
    audio = request.args.get("audio") == "1"
    try:
        fm = get_formats(vid)
        v, a = pick(fm, q, audio)
        if not v:
            raise Exception("No playable format found")
        if a:
            return jsonify({"url": f"/api/merge?id={vid}&q={q}"})
        return jsonify({"url": v["url"]})
    except Exception as ex:
        traceback.print_exc()
        return jsonify({"error": re.sub(r"\x1b\[[0-9;]*m", "", str(ex))[:300]}), 500

@app.route("/api/merge")
def merge():
    vid = request.args.get("id")
    q = int(request.args.get("q", 720))
    v, a = pick(get_formats(vid), q, False)
    ua = (v.get("http_headers") or {}).get("User-Agent", "Mozilla/5.0")
    cmd = [FFMPEG, "-loglevel", "error",
           "-user_agent", ua, "-i", v["url"],
           "-user_agent", ua, "-i", a["url"],
           "-map", "0:v:0", "-map", "1:a:0", "-c", "copy",
           "-movflags", "frag_keyframe+empty_moov+default_base_moof",
           "-f", "mp4", "pipe:1"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    def gen():
        try:
            while True:
                chunk = p.stdout.read(65536)
                if not chunk:
                    break
                yield chunk
        finally:
            p.kill()
    return Response(gen(), mimetype="video/mp4")

if __name__ == "__main__":
    threading.Timer(1.5, lambda: webbrowser.open("http://127.0.0.1:5000")).start()
    print("PipeDesk running at http://127.0.0.1:5000 (close this window to quit)")
    app.run(host="127.0.0.1", port=5000, threaded=True)

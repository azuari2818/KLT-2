"""
SIMULATOR KLT 3D (Kromatografi Lapis Tipis) - Streamlit, satu file.
Jalankan:  pip install streamlit   ->   streamlit run app.py
Catatan : visual 3D memakai three.js dari CDN (cdnjs) -> perlu koneksi internet.
Skala 3D 1:1 (1 satuan = 1 cm): pelat 5 x 10 cm, chamber 7,5 x 3,2 x 11,5 cm.
"""
import json
import math
import random
import csv
import io
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Simulator KLT 3D", page_icon="🧪", layout="wide")

# =====================================================================
# 1. DATABASE (pelarut, senyawa, sampel)
# =====================================================================
# Kekuatan eluen relatif pada silika (skala 0-1, mengacu pada eluotropic series)
SOLVENTS = {
    "n-Heksana": 0.00, "Toluena": 0.29, "Diklorometana": 0.42,
    "Aseton": 0.56, "Etil asetat": 0.58, "Metanol": 0.95,
}
PHASES = {
    "Silika gel 60 F254 (polar)": "silica",
    "Fase terbalik RP-18 / C18 F254 (non-polar)": "c18",
}
RATIOS = ["9:1", "8:2", "7:3", "6:4", "5:5", "4:6", "3:7", "2:8", "1:9"]

# p = kepolaran senyawa (0-1). vis = warna tampak; uv254 = memadamkan fluoresensi;
# uv366 = warna fluoresensi; nin / h2so4 = warna setelah disemprot; tail = kecenderungan berekor
COMPOUNDS = {
    "parasetamol": dict(n="Parasetamol", p=.62, vis=None, uv254=True, uv366=None, nin=None, h2so4="#7a5230", tail=.05),
    "kafein": dict(n="Kafein", p=.50, vis=None, uv254=True, uv366=None, nin=None, h2so4="#8b6b3f", tail=.0),
    "ibuprofen": dict(n="Ibuprofen", p=.30, vis=None, uv254=True, uv366=None, nin=None, h2so4="#9a7b4f", tail=.25),
    "aspirin": dict(n="Asam asetilsalisilat", p=.57, vis=None, uv254=True, uv366="#7aa8ff", nin=None, h2so4="#8a6a45", tail=.3),
    "sudan": dict(n="Sudan III (merah)", p=.12, vis="#d62828", uv254=True, uv366=None, nin=None, h2so4="#7d1d1d", tail=.0),
    "rhodamin": dict(n="Rhodamin B (merah muda)", p=.70, vis="#e0306a", uv254=True, uv366="#ff9a3d", nin=None, h2so4="#8e2a4a", tail=.1),
    "metilen": dict(n="Metilen biru", p=.86, vis="#2a5bd7", uv254=True, uv366=None, nin=None, h2so4="#1c3a8a", tail=.15),
    "tartrazin": dict(n="Tartrazin (kuning)", p=.93, vis="#f2d21b", uv254=True, uv366=None, nin=None, h2so4="#a58f10", tail=.0),
    "karoten": dict(n="β-Karoten", p=.05, vis="#f0a30a", uv254=True, uv366=None, nin=None, h2so4="#7a5a1a", tail=.0),
    "feofitin": dict(n="Feofitin a", p=.22, vis="#7a7a2f", uv254=True, uv366="#ff3030", nin=None, h2so4="#4a4a22", tail=.0),
    "klorofila": dict(n="Klorofil a", p=.36, vis="#2f7d32", uv254=True, uv366="#ff2a2a", nin=None, h2so4="#33441f", tail=.0),
    "klorofilb": dict(n="Klorofil b", p=.46, vis="#6aa84f", uv254=True, uv366="#ff5a3a", nin=None, h2so4="#455a2e", tail=.0),
    "xantofil": dict(n="Xantofil (lutein)", p=.62, vis="#e3c21a", uv254=True, uv366=None, nin=None, h2so4="#7b6a1a", tail=.0),
    "glisin": dict(n="Glisin", p=.88, vis=None, uv254=False, uv366=None, nin="#b04fd0", h2so4="#6e5a40", tail=.2),
    "alanin": dict(n="Alanin", p=.80, vis=None, uv254=False, uv366=None, nin="#a45cc8", h2so4="#6e5a40", tail=.2),
    "leusin": dict(n="Leusin", p=.66, vis=None, uv254=False, uv366=None, nin="#9b4fc0", h2so4="#6e5a40", tail=.15),
    "prolin": dict(n="Prolin", p=.74, vis=None, uv254=False, uv366=None, nin="#e8c820", h2so4="#6e5a40", tail=.15),
    "fenilalanin": dict(n="Fenilalanin", p=.57, vis=None, uv254=True, uv366=None, nin="#a050c8", h2so4="#6e5a40", tail=.1),
}
# mix = komponen sampel sebenarnya; std = standar yang tersedia (boleh ada pengecoh/decoy)
SAMPLES = {
    "Obat: Parasetamol + Kafein + Ibuprofen (3 komponen)": dict(
        mix=["parasetamol", "kafein", "ibuprofen"], std=["parasetamol", "kafein", "ibuprofen", "aspirin"], stains=["h2so4"]),
    "Obat sederhana: Parasetamol + Kafein (2 komponen)": dict(
        mix=["parasetamol", "kafein"], std=["parasetamol", "kafein"], stains=["h2so4"]),
    "Zat warna: Sudan III + Rhodamin B + Metilen biru": dict(
        mix=["sudan", "rhodamin", "metilen"], std=["sudan", "rhodamin", "metilen", "tartrazin"], stains=["h2so4"]),
    "Zat warna tunggal: Rhodamin B (1 komponen)": dict(
        mix=["rhodamin"], std=["rhodamin", "tartrazin"], stains=["h2so4"]),
    "Ekstrak daun (pigmen klorofil)": dict(
        mix=["karoten", "klorofila", "klorofilb", "xantofil"], std=["karoten", "feofitin", "klorofila", "klorofilb", "xantofil"], stains=["h2so4"]),
    "Asam amino (pereaksi ninhidrin)": dict(
        mix=["glisin", "leusin", "prolin"], std=["glisin", "alanin", "leusin", "prolin", "fenilalanin"], stains=["nin", "h2so4"]),
}
QUIZ_GROUPS = {
    "obat": ["parasetamol", "kafein", "ibuprofen", "aspirin"],
    "warna": ["sudan", "rhodamin", "metilen", "tartrazin"],
    "daun": ["karoten", "feofitin", "klorofila", "klorofilb", "xantofil"],
    "amino": ["glisin", "alanin", "leusin", "prolin", "fenilalanin"],
}
CONC = {"Encer": .6, "Normal": 1.0, "Pekat": 2.8}


# =====================================================================
# 2. MODEL KIMIA
# =====================================================================
def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


def eluent_strength(sa, sb, ratio):
    a, b = [int(v) for v in ratio.split(":")]
    f = a / (a + b)
    return f * SOLVENTS[sa] + (1 - f) * SOLVENTS[sb]


def calc_rf(p, E, phase, saturated=True):
    """Silika: eluen makin kuat (polar) -> Rf makin besar; senyawa polar tertahan.
    C18 (fase terbalik): kebalikannya, eluen non-polar = eluen kuat."""
    z = 6 * (E - p) if phase == "silica" else 6 * (p - E)
    rf = sigmoid(z)
    if not saturated:
        rf *= 1.12
    return min(max(rf, .03), .97)


def comp_payload(cid, E, phase, saturated, k, hide=False):
    c = COMPOUNDS[cid]
    rf = calc_rf(c["p"], E, phase, saturated)
    tail = c["tail"] * k + max(0, k - 1.4) * .45 * (.4 + rf)
    return dict(
        id=cid, name="?" if hide else c["n"], p=c["p"], rf=round(rf, 4),
        r=round(.15 * math.sqrt(k) * (1 + .4 * rf), 3), tail=round(tail, 3),
        a=round(min(1.0, .5 * k ** .7 + .1), 3),
        vis=c["vis"], uv254=c["uv254"], uv366=c["uv366"], nin=c["nin"], h2so4=c["h2so4"])


def build_cfg(title, mix, std, phase, phase_label, E, eluent_label, conc, tilt, immersed,
              saturated, mode, stains, hide_mix=False, sample_label="Sampel"):
    k = CONC[conc]
    lanes = [dict(tag="S", name=sample_label if not hide_mix else "Sampel misteri",
                  comps=[comp_payload(c, E, phase, saturated, k, hide_mix) for c in mix])]
    for i, s in enumerate(std, 1):
        lanes.append(dict(tag=str(i), name="Std " + COMPOUNDS[s]["n"],
                          comps=[comp_payload(s, E, phase, saturated, 1.0)]))
    return dict(title=title, stationary=phase, phase_label=phase_label, E=round(E, 3),
                eluent=eluent_label, tilt=.1 if tilt else 0.0, immersed=bool(immersed),
                saturated=bool(saturated), mode=mode, stains=stains, lanes=lanes)


def separation_quality(rfs):
    rs = sorted(rfs)
    gaps = [b - a for a, b in zip(rs, rs[1:])]
    s_range = 50 * sum(.12 <= r <= .88 for r in rs) / max(1, len(rs))
    s_gap = 50 * min(1.0, min(gaps) / .12) if gaps else 50
    return round(s_range + s_gap), (min(gaps) if gaps else None)


# =====================================================================
# 3. WIDGET 3D (three.js) - HTML/JS tertanam
# =====================================================================
HTML = r"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
html,body{margin:0;height:100%;background:#0e1420;font-family:system-ui,Segoe UI,sans-serif;color:#e8eef7;overflow:hidden}
#wrap{position:relative;width:100%;height:100%}
canvas{display:block}
.panel{position:absolute;background:rgba(14,20,32,.88);border:1px solid #2b3a55;border-radius:10px;padding:9px;font-size:12px;line-height:1.35}
#steps{left:8px;top:8px;width:212px}
#info{right:8px;top:8px;width:248px;max-height:62%;overflow:auto}
#cams{left:50%;transform:translateX(-50%);bottom:8px;display:flex;gap:6px;padding:6px}
#mol{right:8px;bottom:8px;width:300px;display:none}
.b{display:block;width:100%;margin:3px 0;padding:6px;border:0;border-radius:6px;background:#2d6cdf;color:#fff;cursor:pointer;font-size:12px;text-align:left}
.b:disabled{background:#2a3347;color:#7d8aa3;cursor:not-allowed}
.b.on{background:#18a572}.b.alt{background:#7a4fd0}.b.mini{display:inline-block;width:auto;margin:0}
h4{margin:2px 0 4px;font-size:13px;color:#8fc2ff}
#hint{background:#1e3a2b;border-radius:6px;padding:6px;margin:6px 0;color:#bff5d4}
#log div{border-top:1px solid #243049;padding:2px 0;color:#c9d6ea}
input[type=number]{width:70px}
</style></head><body><div id="wrap">
<div id="steps" class="panel"><h4 id="ttl"></h4>
<button class="b" id="s1">1 · Jenuhkan chamber</button>
<button class="b" id="s2">2 · Totolkan sampel &amp; standar</button>
<button class="b" id="s3">3 · Masukkan pelat &amp; tutup</button>
<button class="b" id="s4">4 · Angkat pelat &amp; tandai garis depan</button>
<button class="b alt" id="auto">⚡ Jalankan otomatis (sandbox)</button>
<div id="hint"></div>
<h4>Visualisasi</h4>
<button class="b" id="vis">💡 Lampu ruang</button>
<button class="b" id="uv254">🟢 UV 254 nm</button>
<button class="b" id="uv366">🟣 UV 366 nm</button>
<button class="b" id="nin">🧴 Semprot ninhidrin</button>
<button class="b" id="h2so4">🧴 Semprot H₂SO₄ (+pemanasan)</button>
<button class="b" id="ruler">📏 Penggaris virtual</button>
<button class="b" id="png">🖼️ Unduh gambar pelat</button>
<div>Kecepatan elusi <input type="range" id="speed" min="0.5" max="8" step="0.5" value="2" style="width:100%"></div>
<button class="b" id="reset" style="background:#8a3b3b">↺ Ulangi dari awal</button></div>
<div id="info" class="panel"><h4>Pengukuran &amp; Log</h4><div id="meas">Setelah pelat diangkat, klik bercak (atau titik mana saja) pada pelat 3D untuk mengukur jarak dari garis awal.</div><div id="log"></div></div>
<div id="cams" class="panel"><button class="b mini" id="c1">Tampak depan pelat</button><button class="b mini" id="c2">Sudut chamber</button><button class="b mini" id="c3">Meja lab</button><button class="b mini" id="c4">Mode UV</button></div>
<div id="mol" class="panel"><h4>🔬 Zoom molekuler <button class="b mini" id="molx" style="float:right;background:#8a3b3b">×</button></h4><div id="molc"></div><div id="moldesc" style="margin-top:4px"></div></div>
</div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script>
const CFG=__CFG__;
const $=id=>document.getElementById(id);
const PL={base:1.5,top:9.0}, CH={w:7.5,d:3.2,h:11.5}, TH=.15, PX=100;
const DEPTH=CFG.immersed?2.4:0.8;
const S={step:0,busy:false,view:'vis',stain:null,stainK:0,front:0,t:0,prog:0,eluting:false,done:false,speed:2,
 spotted:CFG.lanes.map(()=>false),wet:1,marked:false,mark:null,sel:null,sat:0,inserted:false,ruler:false,dark:1,own:false};
CFG.lanes.forEach((l,i)=>{l.x=CFG.lanes.length>1?-2+i*4/(CFG.lanes.length-1):0;});
const hex2rgb=h=>{const n=parseInt(h.slice(1),16);return (n>>16&255)+','+(n>>8&255)+','+(n&255);};
$('ttl').textContent=CFG.title;
if(CFG.mode==='guided')$('auto').style.display='none';

// ---------- animasi ----------
const anims=[];
function anim(dur,fn){return new Promise(res=>anims.push({t:0,dur,fn,res}));}
function stepAnims(dt){for(let i=anims.length-1;i>=0;i--){const a=anims[i];a.t+=dt;const k=Math.min(a.t/a.dur,1);const e=k<.5?2*k*k:1-Math.pow(-2*k+2,2)/2;a.fn(e);if(k>=1){anims.splice(i,1);a.res();}}}
const wait=ms=>anim(ms/1000,()=>{});

// ---------- scene ----------
const wrap=$('wrap');
const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
renderer.setPixelRatio(Math.min(devicePixelRatio,2));
wrap.insertBefore(renderer.domElement,wrap.firstChild);
const scene=new THREE.Scene();scene.background=new THREE.Color(0x1d2636);
const camera=new THREE.PerspectiveCamera(40,1,.1,300);
const amb=new THREE.AmbientLight(0xffffff,.8),dl=new THREE.DirectionalLight(0xffffff,.7);dl.position.set(10,25,18);scene.add(amb,dl);
function resize(){const w=wrap.clientWidth,h=wrap.clientHeight;renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix();}
addEventListener('resize',resize);

const bench=new THREE.Mesh(new THREE.PlaneGeometry(90,60),new THREE.MeshLambertMaterial({color:0x5a6472}));
bench.rotation.x=-Math.PI/2;scene.add(bench);
function box(w,h,d,x,y,z,mat){const m=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),mat);m.position.set(x,y,z);scene.add(m);return m;}
const glass=new THREE.MeshPhysicalMaterial({color:0xbfe3ff,transparent:true,opacity:.13,roughness:.05,side:THREE.DoubleSide,depthWrite:false});
box(CH.w,TH,CH.d,0,TH/2,0,glass);box(CH.w,CH.h,TH,0,CH.h/2,-CH.d/2,glass);box(CH.w,CH.h,TH,0,CH.h/2,CH.d/2,glass);
box(TH,CH.h,CH.d,-CH.w/2,CH.h/2,0,glass);box(TH,CH.h,CH.d,CH.w/2,CH.h/2,0,glass);
const edges=new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(CH.w,CH.h,CH.d)),new THREE.LineBasicMaterial({color:0x9fd0ff,transparent:true,opacity:.6}));
edges.position.y=CH.h/2;scene.add(edges);
const vapor=box(CH.w-.3,CH.h-.5,CH.d-.3,0,CH.h/2,0,new THREE.MeshBasicMaterial({color:0xcfe6ff,transparent:true,opacity:0,depthWrite:false}));
const liquid=new THREE.Mesh(new THREE.BoxGeometry(CH.w-.3,1,CH.d-.3).translate(0,.5,0),new THREE.MeshPhongMaterial({color:0xd6ebff,transparent:true,opacity:.55}));
liquid.position.y=TH;liquid.scale.y=.001;scene.add(liquid);
// kertas saring
const pc=document.createElement('canvas');pc.width=64;pc.height=256;const pg=pc.getContext('2d');const ptex=new THREE.CanvasTexture(pc);
function drawPaper(w){pg.fillStyle='#f4f1e6';pg.fillRect(0,0,64,256);const g=pg.createLinearGradient(0,256,0,256*(1-w));g.addColorStop(0,'rgba(110,150,200,.65)');g.addColorStop(1,'rgba(110,150,200,.15)');pg.fillStyle=g;pg.fillRect(0,256*(1-w),64,256*w);ptex.needsUpdate=true;}
drawPaper(0);
const paper=new THREE.Mesh(new THREE.PlaneGeometry(CH.w-.6,CH.h-2),new THREE.MeshBasicMaterial({map:ptex,transparent:true,opacity:0,side:THREE.DoubleSide}));
paper.position.set(0,TH+(CH.h-2)/2,-CH.d/2+TH/2+.05);scene.add(paper);
// tutup chamber
const lid=box(CH.w+.5,.35,CH.d+.5,0,CH.h+.18,0,new THREE.MeshPhysicalMaterial({color:0x9fc5e8,transparent:true,opacity:.4,roughness:.1}));
function lidTo(open,dur=1.2){const s=lid.position.clone();const t=open?new THREE.Vector3(CH.w/2+6,.18,0):new THREE.Vector3(0,CH.h+.18,0);return anim(dur,e=>{lid.position.lerpVectors(s,t,e);lid.position.y+=Math.sin(Math.PI*e)*3;});}
// botol eluen
const bottle=new THREE.Group();
const bb=new THREE.Mesh(new THREE.CylinderGeometry(.9,.9,3.2,20),new THREE.MeshPhongMaterial({color:0x3b6ea5,transparent:true,opacity:.85}));
const bn=new THREE.Mesh(new THREE.CylinderGeometry(.35,.35,1,14),new THREE.MeshPhongMaterial({color:0x3b6ea5}));bn.position.y=2.1;bottle.add(bb,bn);bottle.position.set(-10,1.6,3);scene.add(bottle);
// pelat
const cvs=document.createElement('canvas');cvs.width=500;cvs.height=1000;const ctx=cvs.getContext('2d');
const ptx=new THREE.CanvasTexture(cvs);
const sideM=new THREE.MeshLambertMaterial({color:0xdadada});
const plate=new THREE.Mesh(new THREE.BoxGeometry(5,10,.2),[sideM,sideM,sideM,sideM,new THREE.MeshBasicMaterial({map:ptx}),new THREE.MeshLambertMaterial({color:0xbfc4c9})]);
plate.rotation.x=-Math.PI/2;plate.position.set(0,.1,8);scene.add(plate);
const holder=box(5.6,.5,1.1,0,.25,7.7,new THREE.MeshLambertMaterial({color:0x3a2f27}));holder.visible=false;
// penggaris
const rc=document.createElement('canvas');rc.width=80;rc.height=1000;const rg=rc.getContext('2d');
rg.fillStyle='#e8d28a';rg.fillRect(0,0,80,1000);rg.fillStyle='#222';rg.font='16px sans-serif';
for(let i=0;i<=100;i++){const d=i/10,v=d-PL.base;if(v<-.001)continue;const y=(10-d)*100,mm=Math.round(v*10);const len=mm%10==0?34:mm%5==0?24:13;rg.fillRect(0,y-1,len,2);if(mm%10==0)rg.fillText(Math.round(v),38,y+5);}
const ruler=new THREE.Mesh(new THREE.PlaneGeometry(.8,10),new THREE.MeshBasicMaterial({map:new THREE.CanvasTexture(rc)}));
ruler.position.set(2.95,0,.12);ruler.visible=false;plate.add(ruler);
// pipa kapiler
const pip=new THREE.Mesh(new THREE.CylinderGeometry(.04,.09,7,8).translate(0,3.5,0),new THREE.MeshPhongMaterial({color:0xcfe9ff,transparent:true,opacity:.8}));
pip.rotation.z=.3;pip.position.set(0,6,11.5);pip.visible=false;scene.add(pip);
// semprot
const SPN=150,SP=[];for(let i=0;i<SPN;i++)SP.push([(Math.random()-.5)*.6,5.5+(Math.random()-.5)*.6,11,(Math.random()-.5)*5,5.5+(Math.random()-.5)*7,7.6]);
const spray=new THREE.Points(new THREE.BufferGeometry(),new THREE.PointsMaterial({size:.14,color:0xffffff,transparent:true,opacity:0,depthWrite:false}));
spray.geometry.setAttribute('position',new THREE.BufferAttribute(new Float32Array(SPN*3),3));spray.frustumCulled=false;scene.add(spray);

// ---------- kamera ----------
const cam={az:.4,el:.5,r:36,t:new THREE.Vector3(0,4,5)};
function placeCam(){const ce=Math.cos(cam.el);camera.position.set(cam.t.x+cam.r*Math.sin(cam.az)*ce,cam.t.y+cam.r*Math.sin(cam.el),cam.t.z+cam.r*Math.cos(cam.az)*ce);camera.lookAt(cam.t);}
function goCam(az,el,r,tx,ty,tz,dur=1.2){const s={az:cam.az,el:cam.el,r:cam.r,x:cam.t.x,y:cam.t.y,z:cam.t.z};return anim(dur,e=>{cam.az=s.az+(az-s.az)*e;cam.el=s.el+(el-s.el)*e;cam.r=s.r+(r-s.r)*e;cam.t.set(s.x+(tx-s.x)*e,s.y+(ty-s.y)*e,s.z+(tz-s.z)*e);});}
const camFront=()=>goCam(0,.05,15,plate.position.x,plate.position.y,plate.position.z);
let drag=null;const cv=renderer.domElement;
cv.addEventListener('pointerdown',e=>{drag={x:e.clientX,y:e.clientY,x0:e.clientX,y0:e.clientY};cv.setPointerCapture(e.pointerId);});
cv.addEventListener('pointermove',e=>{if(!drag)return;cam.az-=(e.clientX-drag.x)*.008;cam.el=Math.max(-.1,Math.min(1.45,cam.el+(e.clientY-drag.y)*.006));drag.x=e.clientX;drag.y=e.clientY;});
cv.addEventListener('pointerup',e=>{if(drag&&Math.hypot(e.clientX-drag.x0,e.clientY-drag.y0)<5)onClick(e);drag=null;});
cv.addEventListener('wheel',e=>{e.preventDefault();cam.r=Math.max(4,Math.min(60,cam.r*(1+Math.sign(e.deltaY)*.08)));},{passive:false});

// ---------- gambar pelat (kanvas 2D) ----------
const Y=d=>(10-d)*PX,X=x=>(x+2.5)*PX;
function laneFront(x,f){let r=f;if(f>0){if(!CFG.saturated)r+=.45*Math.pow(x/2.5,2)*Math.min(1,Math.max(0,(f-.8)/3));r+=CFG.tilt*2.2*x;}return Math.min(r,9.4);}
function spotD(c,x){const lf=laneFront(x,S.front);return PL.base+c.rf*Math.max(0,lf-PL.base);}
function style(c){
 if(S.view==='uv254')return c.uv254?{col:'15,40,20',a:.9*c.a,comp:'source-over'}:null;
 if(S.view==='uv366')return c.uv366?{col:hex2rgb(c.uv366),a:c.a,comp:'lighter'}:null;
 if(S.stain&&S.stainK>0){const h=c[S.stain];if(h)return{col:hex2rgb(h),a:Math.min(1,c.a*(.3+.7*S.stainK)),comp:'source-over'};}
 if(c.vis)return{col:hex2rgb(c.vis),a:c.a*((S.stain&&S.stainK>0)?.6:1),comp:'source-over'};
 return null;}
function blob(x,y,rx,ry,col,a,comp){ctx.save();ctx.globalCompositeOperation=comp;ctx.translate(x,y);ctx.scale(1,ry/rx);a=Math.min(1,a);
 const g=ctx.createRadialGradient(0,0,0,0,0,rx);g.addColorStop(0,'rgba('+col+','+a+')');g.addColorStop(.55,'rgba('+col+','+(a*.75)+')');g.addColorStop(1,'rgba('+col+',0)');
 ctx.fillStyle=g;ctx.beginPath();ctx.arc(0,0,rx,0,6.2832);ctx.fill();ctx.restore();}
function drawPlate(){
 const W=500,H=1000,m=S.view;ctx.globalCompositeOperation='source-over';
 ctx.fillStyle=m==='uv254'?'#6fdc74':m==='uv366'?'#150c28':(CFG.stationary==='c18'?'#eceae2':'#f6f4ee');ctx.fillRect(0,0,W,H);
 if(S.stain&&S.stainK>0&&m==='vis'){ctx.fillStyle='rgba(150,110,160,'+(.07*S.stainK)+')';ctx.fillRect(0,0,W,H);}
 if(S.front>0&&S.wet>0){ctx.beginPath();ctx.moveTo(0,H);for(let px=0;px<=W;px+=10)ctx.lineTo(px,Y(laneFront(px/PX-2.5,S.front)));ctx.lineTo(W,H);ctx.closePath();
  ctx.fillStyle=m==='vis'?'rgba(95,110,135,'+(.28*S.wet)+')':'rgba(0,0,0,'+(.18*S.wet)+')';ctx.fill();}
 ctx.strokeStyle=m==='uv366'?'#6b6a85':'#6f747c';ctx.lineWidth=2;
 ctx.beginPath();ctx.moveTo(X(-2.3),Y(PL.base));ctx.lineTo(X(2.3),Y(PL.base));ctx.stroke();
 ctx.setLineDash([6,6]);ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(X(-2.3),Y(PL.top));ctx.lineTo(X(2.3),Y(PL.top));ctx.stroke();ctx.setLineDash([]);
 if(S.marked){ctx.lineWidth=2.5;ctx.beginPath();for(let px=0;px<=W;px+=10){const yy=Y(laneFront(px/PX-2.5,S.front));px?ctx.lineTo(px,yy):ctx.moveTo(px,yy);}ctx.stroke();}
 const wash=CFG.immersed?Math.max(.04,1-S.t/6):1;
 CFG.lanes.forEach((ln,i)=>{
  ctx.fillStyle=m==='uv366'?'#8c8aa8':'#444';ctx.font='bold 24px sans-serif';ctx.textAlign='center';ctx.fillText(ln.tag,X(ln.x),Y(.6));
  if(!S.spotted[i])return;
  ln.comps.forEach(c=>{const st=style(c);if(!st)return;const d=spotD(c,ln.x),yy=Y(d),xx=X(ln.x);
   const rx=c.r*PX*(.65+.35*S.prog),ry=rx*(1+.3*c.rf*S.prog),a=st.a*wash;
   const tl=c.tail*S.prog*PX;if(tl>2){for(let k=1;k<=10;k++)blob(xx,yy+tl*k/10,rx*(1-.35*k/10),ry,st.col,a*.55*(1-k/10),st.comp);}
   blob(xx,yy,rx,ry,st.col,a,st.comp);});
 });
 if(S.mark){const yy=Y(S.mark.d);ctx.strokeStyle='#00c8ff';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(0,yy);ctx.lineTo(W,yy);ctx.stroke();
  ctx.fillStyle='#00c8ff';ctx.font='20px sans-serif';ctx.textAlign='left';ctx.fillText('d = '+(S.mark.d-PL.base).toFixed(2)+' cm',6,yy-6);}
 ptx.needsUpdate=true;}

// ---------- langkah praktikum ----------
const HINTS=['1) Jenuhkan chamber: tuang eluen, pasang kertas saring, tutup dan tunggu uap jenuh.',
 '2) Totolkan sampel (S) &amp; standar (1,2,…) pada garis awal 1,5 cm dengan pipa kapiler.',
 '3) Masukkan pelat ke chamber (totolan harus di atas permukaan eluen), lalu tutup.',
 'Elusi berjalan: eluen naik secara kapilaritas… tunggu sampai garis batas atas (9,0 cm).',
 '4) Angkat pelat dan segera tandai garis depan pelarut dengan pensil.',
 '5) Amati di bawah UV, semprot pereaksi, lalu klik bercak untuk mengukur dan menghitung Rf.'];
const logs=[];function say(m){logs.unshift(m);if(logs.length>6)logs.pop();$('log').innerHTML=logs.map(x=>'<div>'+x+'</div>').join('');}
function refresh(){const st=S.step,b=S.busy;
 $('s1').disabled=b||st!==0;$('s2').disabled=b||st!==1;$('s3').disabled=b||st!==2;$('s4').disabled=b||st!==4;$('auto').disabled=b||st!==0;
 ['vis','uv254','uv366','nin','h2so4','ruler','png'].forEach(k=>$(k).disabled=st<5||b);
 $('nin').style.display=CFG.stains.includes('nin')?'block':'none';$('h2so4').style.display=CFG.stains.includes('h2so4')?'block':'none';
 ['vis','uv254','uv366'].forEach(k=>$(k).classList.toggle('on',S.view===k));$('ruler').classList.toggle('on',S.ruler);
 $('hint').innerHTML=HINTS[Math.min(st,5)];}
const PL_BENCH=[0,.1,8,-Math.PI/2,0],PL_ABOVE=[0,17,-.9,-.1,CFG.tilt],PL_IN=[0,TH+5,-.9,-.1,CFG.tilt],PL_STAND=[0,5.55,7,-.15,0];
function movePlate(pose,dur){const p=plate.position,r=plate.rotation,s=[p.x,p.y,p.z,r.x,r.z];return anim(dur,e=>{p.set(s[0]+(pose[0]-s[0])*e,s[1]+(pose[1]-s[1])*e,s[2]+(pose[2]-s[2])*e);r.x=s[3]+(pose[3]-s[3])*e;r.z=s[4]+(pose[4]-s[4])*e;});}
async function pour(){const s=bottle.position.clone(),p=new THREE.Vector3(3.6,CH.h+2.6,0);
 await anim(1,e=>{bottle.position.lerpVectors(s,p,e);bottle.rotation.z=e*1.9;});
 await anim(1.8,e=>{liquid.scale.y=.001+(DEPTH-.001)*e;});
 await anim(1,e=>{bottle.position.lerpVectors(p,s,e);bottle.rotation.z=1.9*(1-e);});}
async function doStep1(){S.busy=true;refresh();goCam(.5,.35,28,0,5,2);await lidTo(true);
 await anim(.8,e=>paper.material.opacity=e);await pour();await lidTo(false);
 const tg=CFG.saturated?1:.1;await anim(CFG.saturated?3.5:1,e=>{S.sat=e*tg;});
 say(CFG.saturated?'Chamber jenuh (kertas saring basah, uap eluen merata).':'⚠ Chamber tidak dijenuhkan → Rf cenderung lebih besar &amp; front melengkung (efek tepi).');
 S.step=1;S.busy=false;refresh();}
async function doStep2(){S.busy=true;refresh();goCam(0,1.05,17,0,0,10.5);pip.visible=true;
 for(let i=0;i<CFG.lanes.length;i++){const x=CFG.lanes[i].x,z=8+5-PL.base,from=pip.position.clone(),hi=new THREE.Vector3(x,3,z),lo=new THREE.Vector3(x,.28,z);
  await anim(.45,e=>pip.position.lerpVectors(from,hi,e));await anim(.35,e=>pip.position.lerpVectors(hi,lo,e));S.spotted[i]=true;await wait(250);await anim(.3,e=>pip.position.lerpVectors(lo,hi,e));}
 pip.visible=false;say('Totolan selesai ('+CFG.lanes.length+' lajur) pada garis awal 1,5 cm.');S.step=2;S.busy=false;refresh();}
async function doStep3(){S.busy=true;refresh();goCam(.5,.3,26,0,5,2);await lidTo(true);
 await movePlate(PL_ABOVE,1.3);await movePlate(PL_IN,1.2);await lidTo(false);
 S.inserted=true;S.eluting=true;S.t=0;S.step=3;S.busy=false;refresh();goCam(0,.1,17,0,5.2,0);
 say(CFG.immersed?'⚠ Permukaan eluen (2,4 cm) di atas garis totolan (1,5 cm): sampel larut ke eluen!':'Elusi dimulai (permukaan eluen 0,8 cm < garis totolan 1,5 cm).');
 if(CFG.tilt)say('⚠ Pelat dimiringkan → garis elusi miring.');}
async function doStep4(){S.busy=true;refresh();await lidTo(true);await movePlate(PL_ABOVE,1.2);await movePlate(PL_STAND,1.5);holder.visible=true;await lidTo(false);
 S.marked=true;S.step=5;S.busy=false;refresh();camFront();anim(5,e=>S.wet=1-e);
 say('Garis depan ditandai. Klik bercak untuk mengukur d bercak &amp; d pelarut.');}
$('s1').onclick=doStep1;$('s2').onclick=doStep2;$('s3').onclick=doStep3;$('s4').onclick=doStep4;
$('auto').onclick=async()=>{await doStep1();await doStep2();await doStep3();S.speed=Math.max(S.speed,5);$('speed').value=S.speed;
 await new Promise(r=>{const iv=setInterval(()=>{if(S.done){clearInterval(iv);r();}},200);});await doStep4();};
$('speed').oninput=e=>S.speed=parseFloat(e.target.value);
$('reset').onclick=()=>location.reload();

// ---------- visualisasi ----------
function setView(v){S.view=v;refresh();}
$('vis').onclick=()=>setView('vis');$('uv254').onclick=()=>{setView('uv254');say('UV 254 nm: latar hijau berfluoresensi, senyawa penyerap UV tampak gelap (pemadaman fluoresensi).');};
$('uv366').onclick=()=>{setView('uv366');say('UV 366 nm: latar gelap, hanya senyawa berfluoresensi yang menyala.');};
async function doSpray(kind){if(S.view!=='vis')setView('vis');S.stain=kind;S.stainK=0;S.busy=true;refresh();
 spray.material.color.set(kind==='nin'?0xe7a1ff:0xf3e5ab);const pos=spray.geometry.attributes.position;
 await anim(1.4,e=>{for(let i=0;i<SPN;i++){const s=SP[i];pos.setXYZ(i,s[0]+(s[3]-s[0])*e,s[1]+(s[4]-s[1])*e,s[2]+(s[5]-s[2])*e);}pos.needsUpdate=true;spray.material.opacity=.85*(1-e*e);});
 await anim(2.5,e=>{S.stainK=e;});S.busy=false;refresh();
 say(kind==='nin'?'Ninhidrin + pemanasan: asam amino → ungu (Ruhemann), prolin → kuning.':'H₂SO₄ + pemanasan 110 °C: senyawa organik menjadi arang kecokelatan/hitam.');}
$('nin').onclick=()=>doSpray('nin');$('h2so4').onclick=()=>doSpray('h2so4');
$('ruler').onclick=()=>{S.ruler=!S.ruler;ruler.visible=S.ruler;refresh();};
$('png').onclick=()=>{const t=document.createElement('canvas');t.width=500;t.height=1060;const g=t.getContext('2d');g.fillStyle='#fff';g.fillRect(0,0,500,1060);g.drawImage(cvs,0,0);
 g.fillStyle='#222';g.font='14px sans-serif';g.fillText(CFG.title+' | Eluen: '+CFG.eluent,8,1022);g.fillText('Fase diam: '+CFG.phase_label+' | Tampilan: '+S.view,8,1044);
 const a=document.createElement('a');a.href=t.toDataURL('image/png');a.download='pelat_KLT_'+S.view+'.png';document.body.appendChild(a);a.click();a.remove();say('Gambar pelat diunduh (jika diblokir browser, ambil tangkapan layar).');};
$('c1').onclick=camFront;$('c2').onclick=()=>goCam(.55,.35,27,0,5,0);$('c3').onclick=()=>goCam(.35,.5,36,0,4,5);
$('c4').onclick=()=>{if(S.step>=5)setView('uv366');camFront();};

// ---------- pengukuran Rf ----------
const ray=new THREE.Raycaster();
function onClick(e){if(S.step<5)return;const r=cv.getBoundingClientRect();
 ray.setFromCamera({x:(e.clientX-r.left)/r.width*2-1,y:-((e.clientY-r.top)/r.height)*2+1},camera);
 const h=ray.intersectObject(plate)[0];if(!h||h.face.materialIndex!==4)return;
 const x=(h.uv.x-.5)*5,d=h.uv.y*10;let best=null,bd=.45;
 CFG.lanes.forEach(ln=>ln.comps.forEach(c=>{if(!style(c))return;const dd=Math.hypot(x-ln.x,d-spotD(c,ln.x));if(dd<bd){bd=dd;best={ln,c};}}));
 if(best){const dsp=spotD(best.c,best.ln.x);S.mark={d:dsp};S.sel=best;best.dsp=dsp;best.dfr=laneFront(best.ln.x,S.front)-PL.base;showSel(best);openMol(best.c);}
 else{S.mark={d};S.sel=null;$('meas').innerHTML='Titik ukur: <b>'+(d-PL.base).toFixed(2)+' cm</b> dari garis awal (d pelarut lajur terdekat ≈ '+(laneFront(x,S.front)-PL.base).toFixed(2)+' cm).';}}
function showSel(s){const db=s.dsp-PL.base,dp=s.dfr,rf=db/dp;
 let h='<b>Lajur '+s.ln.tag+'</b> — '+s.c.name+'<br>d bercak = <b>'+db.toFixed(2)+' cm</b><br>d pelarut = <b>'+dp.toFixed(2)+' cm</b><br>';
 h+='<label><input type="checkbox" id="own" '+(S.own?'checked':'')+'> Hitung Rf sendiri dulu</label><div id="rfbox"></div>';$('meas').innerHTML=h;
 const draw=()=>{S.own=$('own').checked;$('rfbox').innerHTML=S.own?'Rf = <input type="number" step="0.01" id="rfin"> <button class="b mini" id="chk">Periksa</button> <span id="fb"></span>':'Rf = d bercak / d pelarut = <b>'+rf.toFixed(2)+'</b>';
  if(S.own)$('chk').onclick=()=>{const v=parseFloat($('rfin').value);$('fb').innerHTML=Math.abs(v-rf)<=.03?'✅ Benar (Rf = '+rf.toFixed(2)+')':'❌ Hitung ulang: Rf = '+db.toFixed(2)+' / '+dp.toFixed(2);};};
 $('own').onchange=draw;draw();}

// ---------- zoom molekuler 3D ----------
const mol={open:false,mols:[],c:null,sites:[],ang:0,fb:0};
const mr=new THREE.WebGLRenderer({antialias:true,alpha:true});mr.setSize(284,200);$('molc').appendChild(mr.domElement);
const ms=new THREE.Scene(),mc=new THREE.PerspectiveCamera(45,284/200,.1,50);ms.add(new THREE.AmbientLight(0xffffff,.8));const ml=new THREE.DirectionalLight(0xffffff,.8);ml.position.set(3,6,4);ms.add(ml);
const mg=new THREE.Group();ms.add(mg);
const sph=(r,c)=>new THREE.Mesh(new THREE.SphereGeometry(r,14,10),new THREE.MeshLambertMaterial({color:c}));
function openMol(c){mol.c=c;mol.open=true;$('mol').style.display='block';while(mg.children.length)mg.remove(mg.children[0]);mol.sites=[];mol.mols=[];
 for(let i=0;i<6;i++)for(let j=0;j<4;j++){const x=(i-2.5)*.9,z=(j-1.5)*.9;mol.sites.push([x,z]);
  if(CFG.stationary==='silica'){const si=sph(.2,0xc9b27a);si.position.set(x,0,z);const o=sph(.12,0xe53935);o.position.set(x,.32,z);const h=sph(.07,0xffffff);h.position.set(x,.5,z);mg.add(si,o,h);}
  else{const ln=new THREE.Mesh(new THREE.CylinderGeometry(.03,.03,1.4,6),new THREE.MeshLambertMaterial({color:0x8d99a8}));ln.position.set(x,.7,z);mg.add(ln);const t=sph(.08,0x6bbf59);t.position.set(x,1.4,z);mg.add(t);}}
 const polar=c.p>.5,col=polar?0x4aa3ff:0xb9b39a;mol.fb=1-c.rf;
 for(let k=0;k<26;k++){const g=new THREE.Group();g.add(sph(.14,col));
  if(polar){const o=sph(.09,0xe53935);o.position.set(.16,.06,0);const h=sph(.05,0xffffff);h.position.set(.26,.1,0);g.add(o,h);}
  else{const a=sph(.12,col);a.position.set(.2,0,0);const b=sph(.1,col);b.position.set(.38,.05,0);g.add(a,b);}
  const geo=new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(),new THREE.Vector3(0,-.4,0)]);
  const line=new THREE.Line(geo,new THREE.LineDashedMaterial({color:0xffd54f,dashSize:.07,gapSize:.05}));line.visible=false;mg.add(line);mg.add(g);
  mol.mols.push({g,line,bound:Math.random()<mol.fb,site:Math.floor(Math.random()*24),tm:Math.random()*2,x:(Math.random()-.5)*5,y:1.7+Math.random()*1,z:(Math.random()-.5)*3.4,fy:1.7+Math.random()*1});}
 const sil=CFG.stationary==='silica';
 $('moldesc').innerHTML='<b>'+c.name+'</b> (Rf ≈ '+c.rf.toFixed(2)+')<br>'+(sil?
  (polar?'Molekul <b>polar</b> membentuk ikatan hidrogen (garis putus-putus) dengan gugus silanol Si–OH sehingga lebih lama tertahan di fase diam → Rf kecil.':'Molekul <b>non-polar</b> berinteraksi lemah dengan Si–OH, lebih banyak berada di fase gerak dan mudah terbawa eluen → Rf besar.'):
  (polar?'Pada C18 (fase terbalik) molekul polar tidak tertahan rantai alkil non-polar dan terbawa eluen → Rf besar.':'Pada C18 molekul non-polar terselip di antara rantai alkil (interaksi van der Waals) → tertahan, Rf kecil.'));}
$('molx').onclick=()=>{mol.open=false;$('mol').style.display='none';};
function molLoop(dt){if(!mol.open)return;const c=mol.c,sil=CFG.stationary==='silica';mol.ang+=dt*.35;
 mc.position.set(5*Math.sin(mol.ang),3.4,5*Math.cos(mol.ang));mc.lookAt(0,.9,0);
 mol.mols.forEach(m=>{m.tm-=dt;if(m.tm<=0){m.bound=Math.random()<mol.fb;m.site=Math.floor(Math.random()*24);m.tm=1.2+Math.random()*2;}
  const g=m.g;let tx,ty,tz;
  if(m.bound){const s=mol.sites[m.site];tx=s[0]+(sil?0:.2);ty=sil?.95:.9;tz=s[1];m.x+=(tx-m.x)*Math.min(1,dt*4);m.y+=(ty-m.y)*Math.min(1,dt*4);m.z+=(tz-m.z)*Math.min(1,dt*4);}
  else{m.x+=(.5+2.5*c.rf)*dt;if(m.x>3)m.x=-3;m.y+=(m.fy-m.y)*Math.min(1,dt*2);}
  const j=m.bound?.03:0;g.position.set(m.x+Math.sin(performance.now()/90+m.site)*j,m.y+Math.cos(performance.now()/110+m.site)*j,m.z);
  const L=m.line;L.visible=sil&&m.bound&&c.p>.5;if(L.visible){const s=mol.sites[m.site],p=L.geometry.attributes.position;p.setXYZ(0,g.position.x,g.position.y,g.position.z);p.setXYZ(1,s[0],.52,s[1]);p.needsUpdate=true;L.computeLineDistances();}});
 mr.render(ms,mc);}

// ---------- loop utama ----------
let last=performance.now(),lastSat=-1;
function loop(now){requestAnimationFrame(loop);const dt=Math.min((now-last)/1000,.05);last=now;stepAnims(dt);
 if(S.eluting){S.t+=dt*S.speed;const k=Math.min(S.t/36,1);S.prog=Math.sqrt(k);S.front=DEPTH+(PL.top-DEPTH)*S.prog;
  if(k>=1){S.eluting=false;S.done=true;S.step=4;say('Elusi selesai: eluen mencapai garis batas atas.');refresh();}}
 const tg=S.view==='vis'?1:.1;S.dark+=(tg-S.dark)*Math.min(1,dt*5);amb.intensity=.75*S.dark+.1;dl.intensity=.7*S.dark;
 scene.background.setRGB(.11*S.dark+.03,.15*S.dark+.02,.21*S.dark+.07);
 vapor.material.opacity=.07*S.sat;if(S.sat!==lastSat){drawPaper(S.sat);lastSat=S.sat;}
 drawPlate();placeCam();renderer.render(scene,camera);molLoop(dt);}
resize();refresh();say('Selamat datang! Ikuti langkah di panel kiri. Seret = putar kamera, scroll = zoom.');
requestAnimationFrame(loop);
</script></body></html>"""


def render_widget(cfg, height=780):
    components.html(HTML.replace("__CFG__", json.dumps(cfg)), height=height, scrolling=False)


# =====================================================================
# 4. ANTARMUKA STREAMLIT
# =====================================================================
st.title("🧪 Simulator Kromatografi Lapis Tipis (KLT) 3D")
st.caption("Skala 1:1 — pelat 5 × 10 cm, chamber 7,5 × 3,2 × 11,5 cm • Rf = jarak tempuh bercak / jarak tempuh pelarut")

with st.sidebar:
    st.header("⚙️ Variabel Eksperimen")
    mode_label = st.radio("Mode", ["Terpandu (tutorial)", "Eksplorasi bebas (sandbox)"])
    mode = "guided" if mode_label.startswith("Terpandu") else "sandbox"
    phase_label = st.selectbox("Fase diam", list(PHASES))
    phase = PHASES[phase_label]
    sa = st.selectbox("Pelarut A", list(SOLVENTS), index=0)
    sb = st.selectbox("Pelarut B", list(SOLVENTS), index=3)
    ratio = st.select_slider("Rasio A : B (v/v)", options=RATIOS, value="7:3")
    sample_key = st.selectbox("Sampel", list(SAMPLES))
    conc = st.select_slider("Konsentrasi totolan", ["Encer", "Normal", "Pekat"], value="Normal")
    with st.expander("🛠️ Diagnosis kesalahan praktikum"):
        err_over = st.checkbox("Totolan terlalu pekat (overloading / tailing)")
        err_tilt = st.checkbox("Pelat miring (garis elusi miring)")
        err_imm = st.checkbox("Pelat tercelup melewati garis totolan")
        err_unsat = st.checkbox("Chamber tidak dijenuhkan")
    if err_over:
        conc = "Pekat"
    if sa == sb:
        st.warning("Pelarut A dan B sama; pilih pelarut berbeda untuk melihat pengaruh kepolaran.")

E = eluent_strength(sa, sb, ratio)
eluent_label = f"{sa} : {sb} = {ratio}"
sample = SAMPLES[sample_key]
cfg = build_cfg(sample_key, sample["mix"], sample["std"], phase, phase_label, E, eluent_label, conc,
                err_tilt, err_imm, not err_unsat, mode, sample["stains"])

tab1, tab2, tab3, tab4 = st.tabs(["🔬 Simulator 3D", "📊 Hasil & Laporan", "🧠 Kuis Identifikasi", "📘 Teori & Troubleshooting"])

# ---------------- TAB 1 ----------------
with tab1:
    c1, c2, c3 = st.columns(3)
    c1.metric("Eluen", eluent_label)
    c2.metric("Kekuatan eluen (ε° relatif)", f"{E:.2f}")
    c3.metric("Fase diam", "Silika (polar)" if phase == "silica" else "C18 (non-polar)")
    render_widget(cfg)
    st.caption("Alur MVP: pilih eluen → totol → elusi di chamber → cek UV/pereaksi → ukur Rf. "
               "Klik bercak pada pelat 3D untuk zoom molekuler (Si–OH).")

# ---------------- TAB 2 ----------------
with tab2:
    st.subheader("Perbandingan Sampel vs Standar")
    rows, report_rows = [], []
    std_info = {l["name"].replace("Std ", ""): l["comps"][0] for l in cfg["lanes"][1:]}
    for comp in cfg["lanes"][0]["comps"]:
        cands = [(n, abs(s["rf"] - comp["rf"]), s) for n, s in std_info.items() if abs(s["rf"] - comp["rf"]) <= .05]
        cands.sort(key=lambda x: x[1])
        ident = ", ".join(f"{n} (ΔRf={d:.3f})" for n, d, _ in cands) or "tidak ada standar yang cocok"
        rows.append({"Komponen": comp["name"], "Rf": round(comp["rf"], 2),
                     "d bercak (cm, asumsi d pelarut 7,5)": round(comp["rf"] * 7.5, 2), "Kandidat identitas": ident})
        report_rows.append([comp["name"], f"{comp['rf']:.2f}", ident])
    st.dataframe(rows, use_container_width=True)
    st.markdown("**Nilai Rf standar**")
    st.dataframe([{"Standar": n, "Rf": round(s["rf"], 2)} for n, s in std_info.items()], use_container_width=True)
    score, mg = separation_quality([c["rf"] for c in cfg["lanes"][0]["comps"]])
    st.info(f"Kualitas pemisahan: **{score}/100**" + (f" (selisih Rf terkecil = {mg:.2f})" if mg is not None else ""))
    if min(c["rf"] for l in cfg["lanes"] for c in l["comps"]) > .85:
        st.warning("Semua bercak mendekati garis depan → eluen terlalu kuat.")
    elif max(c["rf"] for l in cfg["lanes"] for c in l["comps"]) < .15:
        st.warning("Semua bercak dekat garis awal → eluen terlalu lemah.")
    conclusion = (f"Dengan eluen {eluent_label} pada fase diam {phase_label}, sampel menghasilkan {len(rows)} bercak "
                  f"dengan Rf " + ", ".join(f"{r['Rf']:.2f}" for r in rows) + ". Identifikasi berdasarkan kesamaan Rf dan warna/fluoresensi bercak standar.")
    st.markdown("**Kesimpulan:** " + conclusion)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Komponen", "Rf", "Kandidat identitas"])
    w.writerows(report_rows)
    md = (f"# Laporan Pengamatan KLT\n\n- Sampel: {sample_key}\n- Fase diam: {phase_label}\n- Eluen: {eluent_label}\n"
          f"- Konsentrasi totolan: {conc}\n\n| Komponen | Rf | Kandidat identitas |\n|---|---|---|\n"
          + "\n".join(f"| {a} | {b} | {c} |" for a, b, c in report_rows)
          + f"\n\nRf = d bercak / d pelarut\n\n**Kesimpulan:** {conclusion}\n")
    d1, d2 = st.columns(2)
    d1.download_button("⬇️ Unduh tabel Rf (CSV)", buf.getvalue(), "tabel_Rf_KLT.csv", "text/csv")
    d2.download_button("⬇️ Unduh laporan (Markdown)", md, "laporan_KLT.md", "text/markdown")
    st.caption("Gambar pelat diunduh lewat tombol 🖼️ pada simulator 3D.")

# ---------------- TAB 3 ----------------
with tab3:
    st.subheader("Kuis: Sampel Misterius")
    if "quiz" not in st.session_state or st.button("🎲 Soal baru"):
        g = random.choice(list(QUIZ_GROUPS))
        ids = QUIZ_GROUPS[g]
        st.session_state.quiz = dict(group=g, mix=random.sample(ids, random.choice([2, 3])))
        st.session_state.pop("quiz_result", None)
    qz = st.session_state.quiz
    ids = QUIZ_GROUPS[qz["group"]]
    qa, qb, qc, qd = st.columns(4)
    q_phase_label = qa.selectbox("Fase diam ", list(PHASES), key="qp")
    q_sa = qb.selectbox("Pelarut A ", list(SOLVENTS), index=0, key="qsa")
    q_sb = qc.selectbox("Pelarut B ", list(SOLVENTS), index=3, key="qsb")
    q_ratio = qd.select_slider("Rasio ", RATIOS, value="7:3", key="qr")
    q_phase = PHASES[q_phase_label]
    qE = eluent_strength(q_sa, q_sb, q_ratio)
    qcfg = build_cfg("Kuis: sampel misteri", qz["mix"], ids, q_phase, q_phase_label, qE,
                     f"{q_sa} : {q_sb} = {q_ratio}", "Normal", False, False, True, "sandbox",
                     ["nin", "h2so4"] if qz["group"] == "amino" else ["h2so4"], hide_mix=True)
    render_widget(qcfg, 760)
    ans = st.multiselect("Senyawa apa saja yang ada di sampel misteri?", [COMPOUNDS[i]["n"] for i in ids])
    if st.button("✅ Periksa jawaban"):
        truth = {COMPOUNDS[i]["n"] for i in qz["mix"]}
        sc, mg = separation_quality([c["rf"] for c in qcfg["lanes"][0]["comps"]])
        ok = set(ans) == truth
        st.session_state.quiz_result = (ok, sc, truth)
    if "quiz_result" in st.session_state:
        ok, sc, truth = st.session_state.quiz_result
        (st.success if ok else st.error)("Identifikasi " + ("benar! 🎉" if ok else "belum tepat. Bandingkan Rf & warna bercak sampel dengan standar."))
        st.write(f"Skor kualitas eluen (resolusi): **{sc}/100** — skor total: **{(50 if ok else 0) + sc // 2}/100**")
        if ok:
            st.write("Jawaban: " + ", ".join(sorted(truth)))

# ---------------- TAB 4 ----------------
with tab4:
    st.subheader("Rumus")
    st.latex(r"R_f=\frac{d_{bercak}}{d_{pelarut}}")
    st.markdown("""
**Prinsip:** pada silika gel (polar), senyawa polar terikat kuat oleh gugus silanol (–Si–OH) sehingga Rf kecil; senyawa non-polar mudah terbawa eluen sehingga Rf besar. Pada fase terbalik C18 hasilnya kebalikannya.

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| Bercak berekor (tailing) / melebar | Totolan terlalu pekat, atau senyawa asam/basa | Encerkan sampel, tambahkan sedikit asam/basa ke eluen |
| Garis elusi miring | Pelat tidak tegak / dasar chamber tidak rata | Letakkan pelat tegak dan sejajar dinding |
| Bercak hilang / sangat pudar | Eluen lebih tinggi dari garis totolan | Tinggi eluen < garis awal (± 0,5–1 cm) |
| Front melengkung, Rf lebih besar | Chamber tidak jenuh (efek tepi) | Jenuhkan chamber dengan kertas saring ± 15–30 menit |
| Bercak menumpuk di dekat front / garis awal | Eluen terlalu kuat / terlalu lemah | Ubah rasio pelarut non-polar : polar |

**Catatan model:** nilai Rf dihitung dari model semi-kuantitatif (kekuatan eluen campuran linear terhadap fraksi volume dan kepolaran relatif senyawa) untuk tujuan pembelajaran, bukan prediksi data eksperimen sesungguhnya.
""")

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="TURBO RACE 3D",
    page_icon="🏎️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    #MainMenu, header, footer { visibility: hidden; }
    .block-container { padding: 0 !important; margin: 0 !important; max-width: 100% !important; }
    body { background: #0a0a14; overflow: hidden; }
</style>
""", unsafe_allow_html=True)

components.html("""
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  body {
    background:#0a0a14;
    display:flex;
    justify-content:center;
    align-items:flex-start;
    font-family:'Arial Black',Arial,sans-serif;
    overflow:hidden;
  }
  canvas {
    display:block;
    box-shadow:0 0 40px #ff660044;
    border:2px solid #222;
  }
</style>
</head>
<body>
<canvas id="c"></canvas>
<script>
const canvas = document.getElementById('c');
const ctx    = canvas.getContext('2d');
const W = 900, H = 680;
canvas.width  = W;
canvas.height = H;

// ─── INPUT ───────────────────────────────────────────────────────────────
const keys = {};
window.addEventListener('keydown', e => { keys[e.code]=true;  e.preventDefault(); });
window.addEventListener('keyup',   e => { keys[e.code]=false; });
canvas.addEventListener('click', e => {
  const r = canvas.getBoundingClientRect();
  handleClick(e.clientX - r.left, e.clientY - r.top);
});

// ─── CONSTANTS ───────────────────────────────────────────────────────────
const HORIZON   = 270;
const ROAD_TOP  = 160;
const ROAD_BOT  = 560;
const MID       = W / 2;
const N_STRIPS  = 80;
const MAX_SPD   = 10;
const ENEMY_COLORS = ['#dc3232','#3232dc','#32b432','#c8c832','#b432b4','#32c8c8','#e08c00'];

const DIFFS = {
  EASY:   { enemySpd:3.5, spawnInt:95,  curveStr:0.5, mult:1 },
  MEDIUM: { enemySpd:6.5, spawnInt:60,  curveStr:1.0, mult:2 },
  HARD:   { enemySpd:10,  spawnInt:38,  curveStr:1.5, mult:3 },
};
const DIFF_NAMES = ['EASY','MEDIUM','HARD'];

// ─── GAME STATE ──────────────────────────────────────────────────────────
let scene = 'menu';
let tick  = 0;
let selectedDiff = 1;
let difficulty   = 'MEDIUM';

// playing state
let player, enemies, score, lives, spawnTimer, combo, comboTimer, crashFreeze, particles;

// road state
let roadOffset=0, curve=0, targetCurve=0, curveTimer=0;

// trees
let trees = [];
function initTrees(){
  trees = [];
  for(let side of [-1,1]){
    for(let i=0;i<10;i++){
      trees.push({
        side, depth: i/10,
        offX: (Math.random()-0.5)*0.2,
        kind: Math.random()>0.5?'pine':'round',
        col: ['#228b22','#145014','#1e8c3a','#0f6020'][Math.floor(Math.random()*4)]
      });
    }
  }
}
initTrees();

// clouds
let clouds = [];
function initClouds(){
  clouds = [];
  for(let i=0;i<6;i++){
    clouds.push({ x:Math.random()*W, y:HORIZON-40+Math.random()*50, w:60+Math.random()*80, spd:0.2+Math.random()*0.5 });
  }
}
initClouds();

// high scores
let highScores = [];
try { highScores = JSON.parse(localStorage.getItem('turborace_hs')||'[]'); } catch(e){}
function saveScore(s,d){
  highScores.push({score:s,diff:d});
  highScores.sort((a,b)=>b.score-a.score);
  highScores=highScores.slice(0,10);
  try{ localStorage.setItem('turborace_hs',JSON.stringify(highScores)); }catch(e){}
}
function getBest(){ return highScores.length?highScores[0].score:0; }

// ─── RESET ───────────────────────────────────────────────────────────────
function resetGame(){
  difficulty = DIFF_NAMES[selectedDiff];
  player = { x:MID, y:H-120, spd:0, tilt:0, invTimer:0, crashFlash:0 };
  enemies    = [];
  particles  = [];
  score      = 0;
  lives      = 3;
  spawnTimer = 0;
  combo      = 0;
  comboTimer = 0;
  crashFreeze= 0;
  roadOffset = 0;
  curve      = 0;
  targetCurve= 0;
  curveTimer = 0;
}

// ─── ROAD HELPERS ────────────────────────────────────────────────────────
function roadBoundsAt(y){
  if(y<=HORIZON) return [MID-ROAD_TOP/2, MID+ROAD_TOP/2];
  const t  = (y-HORIZON)/(H-HORIZON);
  const rw = ROAD_TOP + (ROAD_BOT-ROAD_TOP)*t;
  const co = curve*t*160;
  return [MID+co-rw/2, MID+co+rw/2];
}

function projectEnemy(e){
  const t   = e.depth;
  const y   = HORIZON + (H-HORIZON)*t;
  const rw  = ROAD_TOP + (ROAD_BOT-ROAD_TOP)*t;
  const co  = curve*t*160;
  e.sx = MID+co + (e.lanePos-0.5)*rw;
  e.sy = y;
  e.scale = t*0.92+0.05;
}

// ─── UPDATE ──────────────────────────────────────────────────────────────
function updateGame(){
  const cfg = DIFFS[difficulty];

  if(crashFreeze>0){ crashFreeze--; return; }

  // ── player input
  if(keys['ArrowUp']   ||keys['KeyW']) player.spd = Math.min(player.spd+0.28, MAX_SPD);
  else if(keys['ArrowDown']||keys['KeyS']) player.spd = Math.max(player.spd-0.45, 0);
  else player.spd = Math.max(player.spd-0.08, 0);

  let move=0;
  if(keys['ArrowLeft'] ||keys['KeyA']){ move=-1; player.tilt=Math.max(player.tilt-1.8,-14); }
  else if(keys['ArrowRight']||keys['KeyD']){ move=1; player.tilt=Math.min(player.tilt+1.8,14); }
  else player.tilt*=0.82;

  const latSpd = 5*(player.spd/MAX_SPD+0.3);
  player.x += move*latSpd;
  const [rl,rr] = roadBoundsAt(player.y);
  player.x = Math.max(rl+32, Math.min(rr-32, player.x));

  if(player.invTimer>0)  player.invTimer--;
  if(player.crashFlash>0) player.crashFlash--;

  // ── road
  roadOffset=(roadOffset+player.spd*0.45)%N_STRIPS;
  curveTimer--;
  if(curveTimer<=0){
    targetCurve=(Math.random()*2-1)*cfg.curveStr;
    curveTimer=120+Math.random()*180;
  }
  curve+=(targetCurve-curve)*0.022;

  // ── clouds
  for(const cl of clouds){ cl.x-=cl.spd; if(cl.x<-cl.w) cl.x=W+cl.w; }

  // ── spawn enemies
  spawnTimer++;
  if(spawnTimer>=cfg.spawnInt){
    spawnTimer=0;
    let lp; let tries=0;
    do{ lp=0.1+Math.random()*0.8; tries++; }
    while(Math.abs(lp-(player.x-roadBoundsAt(player.y)[0])/(roadBoundsAt(player.y)[1]-roadBoundsAt(player.y)[0]))<0.15 && tries<6);
    enemies.push({ lanePos:lp, depth:0, spd:cfg.enemySpd*(0.8+Math.random()*0.4),
                   col:ENEMY_COLORS[Math.floor(Math.random()*ENEMY_COLORS.length)],
                   sx:0,sy:0,scale:0.1, overtaken:false });
  }

  // ── update enemies
  for(const e of enemies){
    e.depth += e.spd*0.003;
    projectEnemy(e);
    // overtake bonus
    if(!e.overtaken && e.depth>0.95){
      e.overtaken=true;
      combo++;
      comboTimer=45;
      score+=50*combo*cfg.mult;
    }
  }
  enemies = enemies.filter(e=>e.depth<1.02);

  // combo decay
  if(comboTimer>0) comboTimer--;
  else combo=0;

  // ── collision
  for(const e of enemies){
    if(e.depth>0.68 && e.depth<1.0 && player.invTimer<=0){
      const ew=Math.max(8,55*e.scale), eh=Math.max(10,90*e.scale);
      if(Math.abs(player.x-e.sx)<(30+ew/2-8) && Math.abs(player.y-e.sy)<(50+eh/2-10)){
        player.invTimer=120; player.crashFlash=30; player.spd*=0.25;
        crashFreeze=14; combo=0; comboTimer=0;
        emitCrash(player.x, player.y);
        lives--;
        if(lives<=0){ saveScore(score,difficulty); scene='gameover'; }
        break;
      }
    }
  }

  // ── particles
  if(player.spd>3 && Math.random()<0.35)
    particles.push({x:player.x,y:player.y+45,vx:(Math.random()-0.5)*0.8,vy:-0.5-Math.random()*0.5,life:18,col:'#a08060',sz:3});
  updateParticles();

  // ── score
  if(player.spd>0)
    score += Math.floor(cfg.mult*(player.spd/MAX_SPD+0.3)*0.8);
}

// ─── PARTICLES ───────────────────────────────────────────────────────────
function emitCrash(x,y){
  for(let i=0;i<38;i++){
    const a=Math.random()*Math.PI*2, s=2+Math.random()*8;
    particles.push({x,y,vx:Math.cos(a)*s,vy:Math.sin(a)*s-Math.random()*3,
      life:25+Math.random()*20,
      col:['#ff4400','#ffaa00','#ffff00','#ffffff','#cccccc'][Math.floor(Math.random()*5)],
      sz:3+Math.random()*6});
  }
}
function updateParticles(){
  for(const p of particles){ p.x+=p.vx; p.y+=p.vy; p.vy+=0.14; p.vx*=0.96; p.life--; }
  particles=particles.filter(p=>p.life>0);
}

// ─── DRAW HELPERS ────────────────────────────────────────────────────────
function fillText(txt,x,y,col,size,align='center',font='Arial Black'){
  ctx.fillStyle=col; ctx.font=`bold ${size}px "${font}",Arial`;
  ctx.textAlign=align; ctx.fillText(txt,x,y);
}
function glowText(txt,x,y,col,glow,size){
  ctx.shadowColor=glow; ctx.shadowBlur=18;
  fillText(txt,x,y,col,size);
  ctx.shadowBlur=0;
}
function roundRect(x,y,w,h,r,fill,stroke,sw=2){
  ctx.beginPath();
  ctx.roundRect(x,y,w,h,r);
  if(fill){ ctx.fillStyle=fill; ctx.fill(); }
  if(stroke){ ctx.strokeStyle=stroke; ctx.lineWidth=sw; ctx.stroke(); }
}

// ─── DRAW ROAD ───────────────────────────────────────────────────────────
function drawRoad(){
  // sky
  const sg=ctx.createLinearGradient(0,0,0,HORIZON);
  sg.addColorStop(0,'#0d1f3c'); sg.addColorStop(1,'#5aaae0');
  ctx.fillStyle=sg; ctx.fillRect(0,0,W,HORIZON);

  // clouds
  for(const cl of clouds){
    ctx.fillStyle='rgba(230,245,255,0.85)';
    ctx.beginPath(); ctx.ellipse(cl.x,cl.y,cl.w/2,cl.w/5,0,0,Math.PI*2); ctx.fill();
    ctx.beginPath(); ctx.ellipse(cl.x+cl.w/5,cl.y-cl.w/8,cl.w/3,cl.w/5.5,0,0,Math.PI*2); ctx.fill();
    ctx.beginPath(); ctx.ellipse(cl.x-cl.w/5,cl.y-cl.w/10,cl.w/4,cl.w/6,0,0,Math.PI*2); ctx.fill();
  }

  // strips
  let cAcc=0;
  for(let i=0;i<N_STRIPS;i++){
    const tT=i/N_STRIPS, tB=(i+1)/N_STRIPS;
    cAcc+=curve*0.012;
    const cxT=MID+cAcc*160*tT, cxB=MID+cAcc*160*tB;
    const yT=HORIZON+(H-HORIZON)*tT, yB=HORIZON+(H-HORIZON)*tB;
    const rwT=ROAD_TOP+(ROAD_BOT-ROAD_TOP)*tT, rwB=ROAD_TOP+(ROAD_BOT-ROAD_TOP)*tB;
    const dark=(Math.floor(tT*10+roadOffset*0.1))%2===0;

    ctx.fillStyle=dark?'#147828':'#22a83a';
    ctx.fillRect(0,yT,W,yB-yT);

    ctx.fillStyle=dark?'#323237':'#464650';
    ctx.beginPath();
    ctx.moveTo(cxT-rwT/2,yT); ctx.lineTo(cxT+rwT/2,yT);
    ctx.lineTo(cxB+rwB/2,yB); ctx.lineTo(cxB-rwB/2,yB);
    ctx.closePath(); ctx.fill();

    const kw=Math.max(2,rwT*0.075);
    ctx.fillStyle=dark?'#cc2222':'#eeeeee';
    ctx.beginPath();
    ctx.moveTo(cxT-rwT/2,yT); ctx.lineTo(cxT-rwT/2+kw,yT);
    ctx.lineTo(cxB-rwB/2+kw,yB); ctx.lineTo(cxB-rwB/2,yB);
    ctx.closePath(); ctx.fill();
    ctx.beginPath();
    ctx.moveTo(cxT+rwT/2-kw,yT); ctx.lineTo(cxT+rwT/2,yT);
    ctx.lineTo(cxB+rwB/2,yB); ctx.lineTo(cxB+rwB/2-kw,yB);
    ctx.closePath(); ctx.fill();

    // center dash
    if((Math.floor(tT*14+roadOffset*0.18))%2===0){
      const dw=Math.max(2,rwT*0.013), dh=Math.max(2,(H-HORIZON)/N_STRIPS);
      ctx.fillStyle='#e8e8e8';
      ctx.fillRect(MID+cAcc*160*((tT+tB)/2)-dw/2, (yT+yB)/2, dw, dh);
    }
  }

  // trees
  const sortedTrees=[...trees].sort((a,b)=>a.depth-b.depth);
  for(const tr of sortedTrees){
    const t=tr.depth;
    const yBase=HORIZON+(H-HORIZON)*t;
    const rw=ROAD_TOP+(ROAD_BOT-ROAD_TOP)*t;
    const co=curve*t*160;
    const gap=rw/2+20+tr.offX*80;
    const x=MID+co+tr.side*gap;
    const h2=Math.max(10,75*t);
    const trW=Math.max(3,8*t), trH=Math.max(4,h2*0.35);
    ctx.fillStyle='#7a4010';
    ctx.fillRect(x-trW/2,yBase-trH,trW,trH);
    const fr=Math.max(6,h2*0.65);
    ctx.fillStyle=tr.col;
    if(tr.kind==='pine'){
      ctx.beginPath();
      ctx.moveTo(x,yBase-trH-fr);
      ctx.lineTo(x-fr,yBase-trH);
      ctx.lineTo(x+fr,yBase-trH);
      ctx.closePath(); ctx.fill();
    } else {
      ctx.beginPath();
      ctx.arc(x,yBase-trH-fr/2,fr,0,Math.PI*2);
      ctx.fill();
    }
  }
}

// ─── DRAW PARTICLES ──────────────────────────────────────────────────────
function drawParticles(){
  for(const p of particles){
    const a=p.life/40;
    ctx.globalAlpha=Math.min(1,a);
    ctx.fillStyle=p.col;
    ctx.beginPath();
    ctx.arc(p.x,p.y,p.sz*(p.life/40),0,Math.PI*2);
    ctx.fill();
  }
  ctx.globalAlpha=1;
}

// ─── DRAW ENEMY CAR ──────────────────────────────────────────────────────
function drawEnemy(e){
  const sc=e.scale, cx=e.sx, cy=e.sy;
  const w=Math.max(8,55*sc), h=Math.max(10,88*sc);
  if(sc<0.05) return;
  const dark=(r,g,b)=>`rgb(${Math.max(0,r-50)},${Math.max(0,g-50)},${Math.max(0,b-50)})`;
  const pr=parseInt(e.col.slice(1,3),16),pg=parseInt(e.col.slice(3,5),16),pb=parseInt(e.col.slice(5,7),16);

  // shadow
  ctx.globalAlpha=0.3;
  ctx.fillStyle='#000';
  ctx.beginPath(); ctx.ellipse(cx,cy+h/2-h*0.05,w/2+3,h*0.1,0,0,Math.PI*2); ctx.fill();
  ctx.globalAlpha=1;

  // body
  ctx.fillStyle=e.col;
  ctx.beginPath();
  ctx.moveTo(cx-w/2+w*0.1, cy-h/2+h*0.2);
  ctx.lineTo(cx+w/2-w*0.1, cy-h/2+h*0.2);
  ctx.lineTo(cx+w/2,        cy+h/2-h*0.15);
  ctx.lineTo(cx-w/2,        cy+h/2-h*0.15);
  ctx.closePath(); ctx.fill();

  // roof
  ctx.fillStyle=dark(pr,pg,pb);
  ctx.beginPath();
  ctx.moveTo(cx-w*0.35, cy-h/2+h*0.2);
  ctx.lineTo(cx+w*0.35, cy-h/2+h*0.2);
  ctx.lineTo(cx+w*0.30, cy-h/2+h*0.03);
  ctx.lineTo(cx-w*0.30, cy-h/2+h*0.03);
  ctx.closePath(); ctx.fill();

  // windshield
  ctx.fillStyle='rgba(150,210,255,0.8)';
  ctx.beginPath();
  ctx.roundRect(cx-w*0.28,cy-h/2+h*0.04,w*0.56,h*0.14,2);
  ctx.fill();

  // headlights
  ctx.fillStyle='#ffdd00';
  ctx.beginPath(); ctx.ellipse(cx-w/2+w*0.12,cy-h/2+h*0.23,w*0.1,h*0.05,0,0,Math.PI*2); ctx.fill();
  ctx.beginPath(); ctx.ellipse(cx+w/2-w*0.12,cy-h/2+h*0.23,w*0.1,h*0.05,0,0,Math.PI*2); ctx.fill();

  // tail lights
  ctx.fillStyle='#ff2222';
  ctx.beginPath(); ctx.ellipse(cx-w/2+w*0.12,cy+h/2-h*0.13,w*0.1,h*0.05,0,0,Math.PI*2); ctx.fill();
  ctx.beginPath(); ctx.ellipse(cx+w/2-w*0.12,cy+h/2-h*0.13,w*0.1,h*0.05,0,0,Math.PI*2); ctx.fill();

  // wheels
  if(w>20){
    const ww=Math.max(3,w*0.13), wh=Math.max(5,h*0.21);
    ctx.fillStyle='#111';
    for(const [wx,wy] of [[cx-w/2-ww/2,cy-h/4-wh/2],[cx+w/2-ww/2,cy-h/4-wh/2],[cx-w/2-ww/2,cy+h/4-wh/2],[cx+w/2-ww/2,cy+h/4-wh/2]]){
      ctx.beginPath(); ctx.roundRect(wx,wy,ww,wh,2); ctx.fill();
    }
  }
}

// ─── DRAW PLAYER ─────────────────────────────────────────────────────────
function drawPlayer(){
  if(player.crashFlash>0 && Math.floor(player.crashFlash/5)%2===1) return;
  const cx=player.x, cy=player.y, tl=player.tilt;
  const w=60, h=98;

  // speed glow
  const sr=player.spd/MAX_SPD;
  if(sr>0.3){
    ctx.globalAlpha=sr*0.5;
    ctx.fillStyle='#ff6600';
    ctx.beginPath(); ctx.ellipse(cx+tl,cy+h/2-10,w/2,12,0,0,Math.PI*2); ctx.fill();
    ctx.globalAlpha=1;
  }

  // shadow
  ctx.globalAlpha=0.35;
  ctx.fillStyle='#000';
  ctx.beginPath(); ctx.ellipse(cx,cy+h/2-8,w/2+4,10,0,0,Math.PI*2); ctx.fill();
  ctx.globalAlpha=1;

  // body
  ctx.fillStyle='#cc1a1a';
  ctx.beginPath();
  ctx.moveTo(cx-w/2+8+tl, cy-h/2+20);
  ctx.lineTo(cx+w/2-8+tl, cy-h/2+20);
  ctx.lineTo(cx+w/2+tl,   cy+h/2-14);
  ctx.lineTo(cx-w/2+tl,   cy+h/2-14);
  ctx.closePath(); ctx.fill();

  // roof
  ctx.fillStyle='#aa1010';
  ctx.beginPath();
  ctx.moveTo(cx-w/2+14+tl*0.5, cy-h/2+20);
  ctx.lineTo(cx+w/2-14+tl*0.5, cy-h/2+20);
  ctx.lineTo(cx+w/2-18+tl*0.5, cy-h/2+2);
  ctx.lineTo(cx-w/2+18+tl*0.5, cy-h/2+2);
  ctx.closePath(); ctx.fill();

  // windshield
  ctx.fillStyle='rgba(150,210,255,0.85)';
  ctx.beginPath();
  ctx.moveTo(cx-w/2+16+tl*0.5, cy-h/2+20);
  ctx.lineTo(cx+w/2-16+tl*0.5, cy-h/2+20);
  ctx.lineTo(cx+w/2-20+tl*0.5, cy-h/2+5);
  ctx.lineTo(cx-w/2+20+tl*0.5, cy-h/2+5);
  ctx.closePath(); ctx.fill();

  // yellow stripes
  ctx.strokeStyle='#ffdd00'; ctx.lineWidth=3;
  ctx.beginPath(); ctx.moveTo(cx-w/2+3+tl,cy-h/2+26); ctx.lineTo(cx-w/2+3+tl,cy+h/2-17); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(cx+w/2-3+tl,cy-h/2+26); ctx.lineTo(cx+w/2-3+tl,cy+h/2-17); ctx.stroke();

  // headlights
  ctx.fillStyle='#ffee44';
  ctx.beginPath(); ctx.ellipse(cx-w/2+10+tl,cy-h/2+23,7,5,0,0,Math.PI*2); ctx.fill();
  ctx.beginPath(); ctx.ellipse(cx+w/2-10+tl,cy-h/2+23,7,5,0,0,Math.PI*2); ctx.fill();

  // bumpers
  ctx.fillStyle='#222';
  ctx.beginPath(); ctx.roundRect(cx-w/2+4+tl,cy-h/2+27,w-8,5,2); ctx.fill();
  ctx.beginPath(); ctx.roundRect(cx-w/2+tl,cy+h/2-15,w,6,2); ctx.fill();

  // tail lights
  ctx.fillStyle='#ff2222';
  ctx.beginPath(); ctx.ellipse(cx-w/2+8+tl,cy+h/2-13,7,5,0,0,Math.PI*2); ctx.fill();
  ctx.beginPath(); ctx.ellipse(cx+w/2-8+tl,cy+h/2-13,7,5,0,0,Math.PI*2); ctx.fill();

  // wheels
  const ww=10, wh=18;
  ctx.fillStyle='#111';
  for(const [wx,wy] of [[cx-w/2-3+tl,cy-h/4-wh/2],[cx+w/2-7+tl,cy-h/4-wh/2],[cx-w/2-3+tl,cy+h/4-wh/2],[cx+w/2-7+tl,cy+h/4-wh/2]]){
    ctx.beginPath(); ctx.roundRect(wx,wy,ww,wh,3); ctx.fill();
    ctx.fillStyle='#555';
    ctx.beginPath(); ctx.roundRect(wx+2,wy+3,ww-4,wh-6,2); ctx.fill();
    ctx.fillStyle='#111';
  }
}

// ─── DRAW HUD ────────────────────────────────────────────────────────────
function drawHUD(){
  // Score panel
  ctx.globalAlpha=0.75;
  roundRect(10,10,210,58,10,'#000000','#444444');
  ctx.globalAlpha=1;
  fillText(score.toLocaleString(),22,46,'#ffd700',30,'left');
  fillText('SCORE',22,60,'#aaaaaa',13,'left');
  if(getBest()>0) fillText('BEST: '+getBest().toLocaleString(),130,60,'#c0c0c0',13,'left');

  // Lives
  ctx.globalAlpha=0.7;
  roundRect(10,72,140,34,8,'#000000','#444');
  ctx.globalAlpha=1;
  fillText('LIVES:',18,93,'#aaa',13,'left');
  for(let i=0;i<3;i++){
    ctx.fillStyle = i<lives ? '#ff3333' : '#333333';
    ctx.beginPath(); ctx.arc(82+i*22,88,9,0,Math.PI*2); ctx.fill();
    ctx.strokeStyle='#fff'; ctx.lineWidth=1.5;
    ctx.beginPath(); ctx.arc(82+i*22,88,9,0,Math.PI*2); ctx.stroke();
  }

  // Difficulty badge
  const dcols={EASY:'#22c55e',MEDIUM:'#eab308',HARD:'#ef4444'};
  const dc=dcols[difficulty]||'#fff';
  ctx.globalAlpha=0.8;
  roundRect(W-90,10,80,28,8,'#0a0a14',dc,2);
  ctx.globalAlpha=1;
  fillText(difficulty,W-50,29,dc,13);

  // Speedometer
  const sr=player.spd/MAX_SPD;
  const cx2=W-75, cy2=H-75, r=58;
  ctx.globalAlpha=0.9;
  ctx.fillStyle='#1a1a1a'; ctx.beginPath(); ctx.arc(cx2,cy2,r,0,Math.PI*2); ctx.fill();
  ctx.strokeStyle='#555'; ctx.lineWidth=3; ctx.beginPath(); ctx.arc(cx2,cy2,r,0,Math.PI*2); ctx.stroke();
  ctx.globalAlpha=1;

  const sa=Math.PI*0.75, ea=sa+Math.PI*1.5*sr;
  const arc_col=sr<0.6?'#22c55e':sr<0.85?'#eab308':'#ef4444';
  ctx.strokeStyle=arc_col; ctx.lineWidth=7; ctx.lineCap='round';
  ctx.beginPath(); ctx.arc(cx2,cy2,r-8,sa,Math.max(sa+0.01,ea)); ctx.stroke();

  // needle
  const na=sa+Math.PI*1.5*sr;
  ctx.strokeStyle='#fff'; ctx.lineWidth=3;
  ctx.beginPath();
  ctx.moveTo(cx2,cy2);
  ctx.lineTo(cx2+Math.cos(na)*(r-14),cy2+Math.sin(na)*(r-14));
  ctx.stroke();
  ctx.fillStyle='#ccc'; ctx.beginPath(); ctx.arc(cx2,cy2,6,0,Math.PI*2); ctx.fill();

  const kmh=Math.floor(sr*280);
  fillText(kmh,cx2,cy2+18,'#fff',18);
  fillText('km/h',cx2,cy2+32,'#aaa',12,'center','Arial');

  // combo
  if(combo>1 && comboTimer>0){
    ctx.globalAlpha=Math.min(1,comboTimer/20);
    glowText('x'+combo+' OVERTAKE!',MID,HORIZON+65,'#00eeff','#006688',26);
    ctx.globalAlpha=1;
  }
}

// ─── BACKGROUND (menu screens) ───────────────────────────────────────────
function drawMenuBG(){
  ctx.fillStyle='#0a0a16'; ctx.fillRect(0,0,W,H);
  const gridOff=tick%40;
  ctx.strokeStyle='rgba(30,30,80,0.9)'; ctx.lineWidth=1;
  for(let x=-40;x<W+40;x+=40){ ctx.beginPath(); ctx.moveTo(x,0); ctx.lineTo(x,H); ctx.stroke(); }
  for(let y=-40+gridOff;y<H+40;y+=40){ ctx.beginPath(); ctx.moveTo(0,y); ctx.lineTo(W,y); ctx.stroke(); }
}

// ─── DRAW BUTTON ─────────────────────────────────────────────────────────
function drawButton(rect, label, bgcol='#2a2a50', bordercol='#5050a0', textcol='#ffffff', sz=20){
  roundRect(rect[0],rect[1],rect[2],rect[3],10,bgcol,bordercol,2.5);
  fillText(label,rect[0]+rect[2]/2,rect[1]+rect[3]/2+7,textcol,sz);
}
function inRect(x,y,r){ return x>=r[0]&&x<=r[0]+r[2]&&y>=r[1]&&y<=r[1]+r[3]; }

// ─── MENU BUTTONS ────────────────────────────────────────────────────────
const menuBtns = [
  { label:'▶  PLAY GAME',    action:'play',       y:370 },
  { label:'⚙  DIFFICULTY',   action:'difficulty', y:430 },
  { label:'🏆  HIGH SCORES', action:'scores',     y:490 },
  { label:'Controls: WASD / Arrow Keys', action:'', y:560, info:true },
];
const diffBtns = [
  { label:'EASY',   sub:'Gentle curves · 1× score',   col:'#22c55e', y:160 },
  { label:'MEDIUM', sub:'Moderate speed · 2× score',  col:'#eab308', y:252 },
  { label:'HARD',   sub:'Wild curves · 3× score',     col:'#ef4444', y:344 },
];

// ─── DRAW MENU ───────────────────────────────────────────────────────────
function drawMenu(){
  drawMenuBG();

  // Title
  const bob=Math.sin(tick*0.04)*7;
  ctx.shadowColor='#ff6600'; ctx.shadowBlur=30;
  fillText('TURBO RACE',MID,120+bob,'#ffd700',68);
  ctx.shadowColor='#00ccff'; ctx.shadowBlur=25;
  fillText('3D',MID,192+bob,'#00eeff',68);
  ctx.shadowBlur=0;

  // Deco cars
  drawDemoCar(MID-210,300,-1,'#cc2020');
  drawDemoCar(MID+150,300,1,'#2050cc');

  // Buttons
  for(const b of menuBtns){
    if(b.info){ fillText(b.label,MID,b.y,'#555555',15); continue; }
    drawButton([MID-140,b.y-28,280,48], b.label);
  }
  if(getBest()>0) fillText('Best: '+getBest().toLocaleString(),MID,350,'#ffd700',16);
}

function drawDemoCar(cx,cy,flip,col){
  ctx.fillStyle=col;
  ctx.beginPath();
  ctx.moveTo(cx-25*flip,cy-40); ctx.lineTo(cx+25*flip,cy-40);
  ctx.lineTo(cx+30*flip,cy+40); ctx.lineTo(cx-30*flip,cy+40);
  ctx.closePath(); ctx.fill();
  ctx.fillStyle='#ffdd00';
  ctx.fillRect(cx-12,cy-38,24,10);
}

// ─── DRAW DIFFICULTY ────────────────────────────────────────────────────
function drawDifficulty(){
  drawMenuBG();
  ctx.shadowColor='#ffffff'; ctx.shadowBlur=10;
  fillText('SELECT DIFFICULTY',MID,80,'#ffffff',32);
  ctx.shadowBlur=0;

  diffBtns.forEach((b,i)=>{
    const sel=i===selectedDiff;
    if(sel){ ctx.shadowColor=b.col; ctx.shadowBlur=18; }
    roundRect(MID-230,b.y,460,80,12,sel?'#1a1a30':'#0f0f22',b.col,sel?3:1.5);
    ctx.shadowBlur=0;
    fillText(b.label,MID-100,b.y+30,b.col,22,'left');
    fillText(b.sub,MID-100,b.y+56,'#aaaaaa',15,'left','Arial');
    if(sel) fillText('✔',MID+190,b.y+48,b.col,22);
  });

  drawButton([MID-150,470,140,48],'▶ PLAY','#1a5c1a','#22c55e','#ffffff',18);
  drawButton([MID+10, 470,140,48],'◀ BACK','#5c1a1a','#ef4444','#ffffff',18);
}

// ─── DRAW GAME OVER ──────────────────────────────────────────────────────
function drawGameOver(){
  drawMenuBG();
  const pulse=Math.abs(Math.sin(tick*0.05));
  const rc=`rgb(${Math.floor(180+70*pulse)},${Math.floor(20*pulse)},${Math.floor(20*pulse)})`;
  ctx.shadowColor='#880000'; ctx.shadowBlur=30;
  fillText('GAME OVER',MID,120,rc,66);
  ctx.shadowBlur=0;

  ctx.globalAlpha=0.82;
  roundRect(MID-195,155,390,185,14,'#000000','#ffd700',2);
  ctx.globalAlpha=1;

  const rows=[['SCORE',score.toLocaleString(),'#ffd700'],
              ['BEST', getBest().toLocaleString(),'#c0c0c0'],
              ['MODE', difficulty,{EASY:'#22c55e',MEDIUM:'#eab308',HARD:'#ef4444'}[difficulty]]];
  rows.forEach(([l,v,c],i)=>{
    fillText(l,MID-165,196+i*52,'#aaaaaa',15,'left');
    fillText(v,MID+30, 193+i*52,c,22,'left');
  });

  if(score>0 && score>=getBest()){
    ctx.shadowColor='#ffd700'; ctx.shadowBlur=15;
    fillText('🏆 NEW HIGH SCORE!',MID,358,'#ffd700',20);
    ctx.shadowBlur=0;
  }

  drawButton([MID-210,380,190,50],'▶ RETRY',    '#1a5c1a','#22c55e','#fff',18);
  drawButton([MID+20, 380,190,50],'◀ MAIN MENU','#3c1a5c','#8844cc','#fff',18);
}

// ─── DRAW HIGH SCORES ────────────────────────────────────────────────────
function drawHighScores(){
  drawMenuBG();
  ctx.shadowColor='#ffd700'; ctx.shadowBlur=15;
  fillText('🏆  HIGH SCORES',MID,65,'#ffd700',34);
  ctx.shadowBlur=0;

  ctx.globalAlpha=0.75;
  roundRect(MID-240,90,480,highScores.length?highScores.length*48+20:80,12,'#000000','#555');
  ctx.globalAlpha=1;

  if(!highScores.length){
    fillText('No scores yet! Play a game.',MID,140,'#666',18);
  } else {
    const medals=['🥇','🥈','🥉'];
    highScores.slice(0,10).forEach((e,i)=>{
      const y=112+i*48;
      fillText(i<3?medals[i]:`${i+1}.`,MID-215,y+20,i<3?['#ffd700','#c0c0c0','#cd7f32'][i]:'#777',i<3?22:16,'left');
      fillText(e.score.toLocaleString(),MID-155,y+20,'#ffffff',20,'left');
      const dc={EASY:'#22c55e',MEDIUM:'#eab308',HARD:'#ef4444'};
      fillText(e.diff||'',MID+60,y+20,dc[e.diff]||'#fff',15,'left');
    });
  }

  drawButton([MID-100,H-80,200,48],'◀ BACK','#3c1a5c','#8844cc','#fff',18);
}

// ─── DRAW PAUSE ──────────────────────────────────────────────────────────
function drawPause(){
  ctx.fillStyle='rgba(0,0,0,0.62)'; ctx.fillRect(0,0,W,H);
  ctx.shadowColor='#ffffff'; ctx.shadowBlur=20;
  fillText('PAUSED',MID,H/2-80,'#ffffff',64);
  ctx.shadowBlur=0;
  drawButton([MID-120,H/2,240,50],'▶ RESUME',   '#1a5c1a','#22c55e','#fff',20);
  drawButton([MID-120,H/2+70,240,50],'◀ MAIN MENU','#5c1a1a','#ef4444','#fff',18);
}

// ─── CLICK HANDLER ───────────────────────────────────────────────────────
function handleClick(mx,my){
  if(scene==='menu'){
    for(const b of menuBtns){
      if(b.info) continue;
      if(inRect(mx,my,[MID-140,b.y-28,280,48])){
        if(b.action==='play'){ resetGame(); scene='playing'; }
        else if(b.action==='difficulty') scene='difficulty';
        else if(b.action==='scores')     scene='scores';
      }
    }
  } else if(scene==='difficulty'){
    diffBtns.forEach((b,i)=>{ if(inRect(mx,my,[MID-230,b.y,460,80])) selectedDiff=i; });
    if(inRect(mx,my,[MID-150,470,140,48])){ resetGame(); scene='playing'; }
    if(inRect(mx,my,[MID+10, 470,140,48])) scene='menu';
  } else if(scene==='playing'){
    // no click action
  } else if(scene==='paused'){
    if(inRect(mx,my,[MID-120,H/2,240,50]))    scene='playing';
    if(inRect(mx,my,[MID-120,H/2+70,240,50])) scene='menu';
  } else if(scene==='gameover'){
    if(inRect(mx,my,[MID-210,380,190,50])){ resetGame(); scene='playing'; }
    if(inRect(mx,my,[MID+20, 380,190,50]))  scene='menu';
  } else if(scene==='scores'){
    if(inRect(mx,my,[MID-100,H-80,200,48])) scene='menu';
  }
}

// ESC key
window.addEventListener('keydown',e=>{
  if(e.code==='Escape'){
    if(scene==='playing')  scene='paused';
    else if(scene==='paused') scene='playing';
    else scene='menu';
  }
});

// ─── MAIN LOOP ───────────────────────────────────────────────────────────
function loop(){
  tick++;

  if(scene==='playing') updateGame();

  // Draw
  if(scene==='playing' || scene==='paused'){
    drawRoad();
    drawParticles();
    const sorted=[...enemies].sort((a,b)=>a.depth-b.depth);
    for(const e of sorted) drawEnemy(e);
    drawPlayer();
    drawHUD();
    if(scene==='paused') drawPause();
  } else if(scene==='menu'){
    drawMenu();
  } else if(scene==='difficulty'){
    drawDifficulty();
  } else if(scene==='gameover'){
    drawGameOver();
  } else if(scene==='scores'){
    drawHighScores();
  }

  requestAnimationFrame(loop);
}

// focus canvas for keyboard
canvas.setAttribute('tabindex','0');
canvas.focus();
window.focus();

loop();
</script>
</body>
</html>
""", height=710, scrolling=False)

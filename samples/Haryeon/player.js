function img(name){const v=new Image();v.src="data:image/png;base64,"+FILES["assets/"+name+".png"];return v.decode().then(()=>v)}
async function init(){
 [actor,art,sky]=await Promise.all([actorLayer(),img("haryeon"),img("sky")]);
 document.getElementById("note").hidden=true;
 window.go=t=>render(t);
 window.haeonSummon={render,scene:actor.scene,pose:()=>actor.run({op:'pose',id:'Haryeon'}),error:()=>actor.gl.getError(),canvas};
}
function fatal(e){window.fail=true;let note=document.getElementById('note');note.hidden=false;note.textContent=String(e);console.error(e.stack||e)}

const $=id=>document.getElementById(id);
let mode="load",offline=false,paused=false,drag=null,prior="poster",showingMotion=false,needsDraw=true,then=0,muted=false,idleAt=0;
let shot=11.4,orbit,performanceScale=1,lastTick=0,slow=0,wall=0;
const song=new Audio("data:audio/mpeg;base64,"+FILES["assets/score.mp3"]);
song.preload='auto';song.volume=.89;
const duration=17.5;
const resetOrbit=()=>orbit={a:.05,b:.05,d:3.86,y:.908};
resetOrbit();
function setMode(next){
 mode=next;$('frame').dataset.mode=next;$('frame').classList.remove('dim');
 $('startLabel').textContent=mode==="award"?"다시 소환":"소환하기";
 $('heading').textContent=mode==="inspect"?"하련 · 3D 감상":"별바다의 초대";
 needsDraw=true;wake()
}
function wake(){
 idleAt=performance.now();
 $('frame').classList.remove('dim');
 $('hint').style.opacity=1;
}
function setSize(){
 const side=Math.min(1920,Math.max(960,$('frame').clientWidth*Math.min(window.devicePixelRatio||1,2)));
 const w=Math.round(side*performanceScale/16)*16;
 if(canvas.width!==w){canvas.width=w;canvas.height=w*9/16;needsDraw=true}
}
let clockMode=false;
function clock(){return clockMode?(performance.now()-wall)/1000:song.currentTime}
function playSound(t){
 wall=performance.now()-t*1000;
 clockMode=false;song.currentTime=t;
 let p=song.play();
 if(p)p.catch(()=>{if(mode==='film'&&!paused){clockMode=true;wall=performance.now()-t*1000}});
}
function start(){
 paused=false;slow=0;setMode('film');$('pause').textContent='Ⅱ';
 playSound(0);
}
function stopAtEnd(){
 song.pause();setMode('award');performanceScale=1;setSize();
}
function pause(){
 if(mode!=='film')return;
 if(!paused){lastTick=clock();song.pause()}
 else playSound(lastTick);
 paused=!paused;$('pause').textContent=paused?'▶':'Ⅱ';
 $('pause').setAttribute('aria-label',paused?'계속 재생':'일시 정지');
 wake()
}
function toggleStudio(){
 if(mode==='film'||mode==='load')return;
 if(mode==='inspect'){setMode(prior);return}
 prior=mode;setMode('inspect');resetOrbit();showingMotion=false;shot=11.4;$('spin').textContent='모션 재생'
}
function spin(){
 showingMotion=!showingMotion;$('spin').textContent=showingMotion?'멈춤':'모션 재생';
 if(showingMotion&&shot>11.25)shot=5.12;
 needsDraw=true;
}
function key(e){
 if(mode==='load'||e.repeat)return;
 if(e.code==='Space'){e.preventDefault();if(mode==='film')pause();else if(mode==='inspect')spin();else start()}
 if(e.code==='Escape'){if(mode==='inspect')toggleStudio();else if(mode==='film')stopAtEnd()}
 if(e.code==='KeyR'&&mode!=='inspect')start();
 if(e.code==='KeyV')toggleStudio();
 if(e.code==='KeyM')$('music').click();
 if(e.code==='KeyF')$('full').click();
}
$('summon').onclick=start;
$('view').onclick=toggleStudio;$('back').onclick=toggleStudio;
$('spin').onclick=spin;
$('scrub').oninput=()=>{if(showingMotion)spin();shot=+$('scrub').value;needsDraw=true};
$('body').onclick=()=>{orbit.d=3.86;orbit.y=.908;orbit.b=.05;needsDraw=true};
$('face').onclick=()=>{orbit.d=1.03;orbit.y=1.55;orbit.b=.04;needsDraw=true};
$('home').onclick=()=>{if(showingMotion)spin();resetOrbit();shot=11.4;needsDraw=true};
$('music').onclick=()=>{muted=!muted;song.muted=muted;$('music').classList.toggle('muted',muted);$('music').setAttribute("aria-pressed",String(muted))};
$('skip').onclick=()=>{if(mode==='film'){if(!paused&&clock()<12.24)playSound(12.24);else stopAtEnd()}};
$('pause').onclick=pause;
$('full').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch{$('full').hidden=true}};
if(!document.fullscreenEnabled)$('full').style.display="none";
canvas.onpointerdown=e=>{
 if(mode!=="inspect")return;
 drag={x:e.clientX,y:e.clientY,id:e.pointerId};canvas.setPointerCapture(e.pointerId);
}
canvas.onpointermove=e=>{
 if(!drag||e.pointerId!==drag.id)return;
 let ratio=tau/canvas.clientWidth;
 orbit.a-=(e.clientX-drag.x)*ratio;
 orbit.b=min(.71,max(-.27,orbit.b+(e.clientY-drag.y)*ratio));
 drag.x=e.clientX;drag.y=e.clientY;needsDraw=true;
}
canvas.onlostpointercapture=()=>drag=null;
canvas.onwheel=e=>{if(mode==='inspect'){e.preventDefault();orbit.d=min(5,max(.7,orbit.d*Math.exp(.001*e.deltaY)));needsDraw=true}};
document.addEventListener('keydown',key);
document.addEventListener('pointermove',wake);
document.addEventListener('pointerdown',wake);
document.addEventListener('visibilitychange',()=>{if(document.hidden&&mode==='film'&&!paused)pause()});
window.addEventListener('resize',setSize);
function update(now){
 if(offline)return;
 const dt=Math.min(.1,(now-then)/1000);then=now;
 if(mode==='film'){
    let time=paused?lastTick:clock();
    if(!paused||needsDraw)render(time);
    if(!paused&&now-idleAt>1500)$('frame').classList.add('dim');
    if(!paused&&(song.ended||time>=duration-.021)){stopAtEnd();render(duration)}
    if(mode==="film"&&!paused&&dt>.04&&++slow>15&&performanceScale>.65){
       performanceScale*=.78;slow=0;setSize();render(time)
    }
 }else if(mode==='inspect'){
    if(showingMotion){shot+=dt;if(shot>12.14)shot=5.12;}
    if(now-idleAt>2400)$('hint').style.opacity=0;
    if(needsDraw||showingMotion){
      render(shot,'inspect',orbit);$('scrub').value=shot;$('stamp').textContent=shot.toFixed(2)+' s';
    }
 }else if(needsDraw){
    if(mode==='poster')render(15.58,'poster');else render(16.25);
 }
 needsDraw=false;requestAnimationFrame(update);
}
init().then(()=>{
 setSize();setMode("poster");
 if(location.hash==='#model')toggleStudio();
 const f=window.haeonSummon;
 f.offline=()=>{offline=true;song.pause()};
 f.mode=()=>mode;
 f.start=start;
 f.read=()=>({mode,paused,motion:showingMotion,shot,orbit,time:mode==='film'?clock():song.currentTime});
 requestAnimationFrame(update)
}).catch(fatal);

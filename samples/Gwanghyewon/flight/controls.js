const keys=new Set(),pads=[[0,0],[0,0]],title=['만승초등학교','운동장','광혜원 시가지','칠장천','광혜원면 전경','광혜원터미널','남쪽 진입로','동쪽 별관','본관 현관'];
let tour=false,drag=null,location=0,flash=0;
const map=$('map'),ctx=map.getContext('2d');
function hud(){
 let [x,y,z,vx,vy,vz,yaw,pitch,roll,speed,height,hit]=state;
 const dir=(Math.round(yaw/rad)+360)%360;
 $('alt').textContent=height.toFixed(1);$('speed').textContent=(speed*3.6).toFixed(0);$('heading').textContent=['N','NE','E','SE','S','SW','W','NW'][Math.round(dir/45)%8]+'   '+('00'+dir).slice(-3)+'°';
 $('homeD').textContent=(hypot(x+6,z-40)).toFixed(0)+' m';
 let msg=hit>0?'건물 근접':max(Math.abs(x),Math.abs(z))>=1549?'비행 구역 끝':tour?'자동 선회':hypot(x+5,z-44)<162?'만승초등학교':hypot(x-145,z+69)<104?'광혜원터미널':hypot(x+192,z-81)<130?'광혜원중학교':Math.abs(x-378)<115&&z>60?'칠장천':'광혜원면';
 $('place').textContent=msg;$('tour').textContent=tour?'Ⅱ  자유 비행':'↻  자동 선회';$('tour').classList.toggle('active',tour);
 $('zoomVal').textContent=(Math.tan(54*rad/2)/Math.tan(fov*rad/2)).toFixed(1)+'×';
 let span=760,s=360/span;
 ctx.drawImage(district,((x-span*.5)/3993.6+.5)*district.width,((z-span*.5)/3993.6+.5)*district.height,district.width*span/3993.6,district.height*span/3993.6,0,0,360,360);
 ctx.fillStyle='#09192356';ctx.fillRect(0,0,360,360);
 let mx=clip(180+(-6-x)*s,23,337),my=clip(180+(40-z)*s,23,337);
 ctx.fillStyle='#ffe179';ctx.beginPath();ctx.arc(mx,my,15,0,PI*2);ctx.fill();ctx.font='bold 21px Arial';ctx.fillStyle='#1d2525';ctx.textAlign='center';ctx.fillText('H',mx,my+7);
 ctx.save();ctx.translate(180,180);ctx.rotate(yaw);ctx.fillStyle='#fff5';ctx.beginPath();ctx.moveTo(0,0);ctx.arc(0,0,105,-2.21,-.94);ctx.closePath();ctx.fill();
 ctx.beginPath();ctx.moveTo(0,-21);ctx.lineTo(15,15);ctx.lineTo(0,9);ctx.lineTo(-15,15);ctx.closePath();ctx.lineWidth=4;ctx.strokeStyle='#143023';ctx.stroke();ctx.fillStyle='#74ffd3';ctx.fill();ctx.restore();
}
const go=(n)=>{tour=false;location=n;fov=n===6?36:n===1?60:54;wasm.reset(n,count);dirty=true;$('places').hidden=true};
function sunlight(){lighting(1-evening);$('sun').textContent=evening?'노을':'낮';dirty=true}
$('sun').onclick=sunlight;
function toggleTour(){tour=!tour;dirty=true}
function zoom(n){fov=clip(fov+n,21,79);dirty=true}
function photo(){
 draw();const link=document.createElement('a');link.download='Gwanghyewon-'+Date.now()+'.jpg';
 link.href=canvas.toDataURL('image/jpeg',.96);link.click();$('flash').animate([{opacity:.88},{opacity:0}],300)
}
const toggle=(id)=>{$(id).hidden=!$(id).hidden};
function keyDown(e){
 if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Space'].includes(e.code))e.preventDefault();
 keys.add(e.code);
 if(!e.repeat&&!$('guide').open){
 if(e.code==='KeyR')go(0);
 if(e.code==='KeyC')toggleTour();
 if(e.code==='KeyL')sunlight();
 if(e.code==='KeyH')document.body.classList.toggle('clean');
 if(e.code==='KeyP')photo();
 if(e.code==='KeyM')toggle('places');
 if(e.code==='Escape'){$('guide').close();$('places').hidden=true;document.body.classList.remove('clean');}
 if(/^Digit[1-9]$/.test(e.code))go(+e.code.slice(-1)-1)
 }
}
addEventListener('keydown',keyDown);addEventListener('keyup',e=>keys.delete(e.code));
function stop(){keys.clear();drag=null;for(const p of pads)p.fill(0)}
addEventListener('blur',stop);document.addEventListener('visibilitychange',stop);
addEventListener('resize',()=>dirty=true);
canvas.onpointerdown=e=>{drag=e;canvas.setPointerCapture(e.pointerId);$('places').hidden=true;tour=false};
canvas.onpointermove=e=>{
 if(!drag||drag.pointerId!==e.pointerId)return;
 state[6]+=(drag.clientX-e.clientX)*.003*fov/54;state[7]=clip(state[7]+(e.clientY-drag.clientY)*.003*fov/54,-1.561,1.32);
 drag=e;dirty=true;
};
canvas.onlostpointercapture=()=>drag=null;
canvas.onwheel=e=>{e.preventDefault();zoom(Math.sign(e.deltaY)*4)};
$('tour').onclick=toggleTour;$('home').onclick=()=>go(0);$('photo').onclick=photo;
$('fullscreen').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen?.();
$('menu').onclick=()=>toggle('places');$('help').onclick=()=>{stop();$('guide').showModal()};$('guide').onclose=()=>{stop();dirty=true};
$('quality').onclick=()=>{quality=quality===1?.67:quality===.67?1.4:1;$('quality').textContent=quality===1?'표준':quality===.67?'성능':'고화질';dirty=true};
$('zoom').onclick=()=>{fov=fov===54?30:54;dirty=true};
title.forEach((s,i)=>{let b=document.createElement('button');b.innerHTML='<b>0'+(i+1)+'</b>'+s;b.onclick=()=>go(i);$('places').append(b)});
for(let i=0;i<2;i++){
 let el=$('joy'+i),thumb=el.firstElementChild;
 const slide=e=>{if(!el.hasPointerCapture(e.pointerId))return;
 let box=el.getBoundingClientRect(),x=e.clientX-box.left-box.width*.5,y=e.clientY-box.top-box.height*.5;
 let len=max(box.width*.345,hypot(x,y));pads[i]=[x/len,-y/len];
 thumb.style.transform='translate('+pads[i][0]*34+'px,'+(-pads[i][1]*34)+'px)'};
 el.onpointerdown=e=>{el.setPointerCapture(e.pointerId);slide(e)};
 el.onpointermove=slide;el.onlostpointercapture=()=>{pads[i]=[0,0];thumb.style.transform=''};
}
$('fast').onpointerdown=e=>{$('fast').setPointerCapture(e.pointerId);keys.add("ShiftLeft")};$('fast').onlostpointercapture=()=>keys.delete("ShiftLeft");
let last=performance.now(),paused=false;
const key=(k)=>+keys.has(k),axis=(p,n)=>key(p)-key(n);
function loop(time){
 if(paused)return;
 let dt=clip((time-last)*.001,0,.12);last=time;
 const f=clip(axis('KeyW','KeyS')+pads[0][1],-1,1),r=clip(axis('KeyD','KeyA')+pads[0][0],-1,1);
 const y=clip(axis('KeyE','KeyQ')+key("Space")+pads[1][1],-1,1);
 const turn=axis('ArrowRight','ArrowLeft')+pads[1][0],tilt=axis('ArrowUp','ArrowDown');
 const active=!!(f||r||y||turn||tilt);
 if(active)tour=false;
 if(dirty||active||tour||state[9]>.025||Math.abs(state[8])>.0004||state[11]>0){
  if(!$('guide').open){
   let n=Math.max(1,Math.ceil(dt*90));
   for(let j=0;j<n;j++)wasm.tick(dt/n,f,r,y,turn*1.52,tilt*.97,key("ShiftLeft")||key("ShiftRight")?1:key("ControlLeft")?-1:0,tour?1:0);
   draw();hud();dirty=false;
  }
 }
 requestAnimationFrame(loop);
}
window.haeonFlight={state:()=>Array.from(state),go,draw,sunlight,replay:steps=>{
 paused=true;
 for(const v of steps){
   if(v.place)go(v.place-1);
   for(let i=0;i<v.frames;i++)wasm.tick(1/60,...v.controls)
 }
 draw();hud();return Array.from(state);
},step:(n,args)=>{for(let j=0;j<n;j++)wasm.tick(1/60,...args);draw();hud();return Array.from(state)},error:()=>gl.getError()};
draw();hud();$('load').hidden=true;requestAnimationFrame(loop);

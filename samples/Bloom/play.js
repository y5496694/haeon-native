const $=id=>document.getElementById(id);
const touch=navigator.maxTouchPoints>0;
const mobile=matchMedia("(pointer:coarse)").matches||touch;
function viewpoint(g,theta,pitch,d,aspect){
 const p=g.hero,c=Math.cos(theta),s=Math.sin(theta),h=Math.cos(pitch),v=Math.sin(pitch);
 const fov=aspect<.88?56:46,fy=Math.tan(fov*Math.PI/360);
 const fd=d*(aspect<.88?1.39:1);
 return {eye:[p.x-fd*h*s,1.23+fd*v,p.z+fd*h*c],forward:[s*h,-v,-c*h],right:[c,0,s],up:[s*v,h,-c*v],fov,fy,fx:fy*aspect};
}
function actorCamera(p,cam,spin){
 const yaw=p.heading+spin,c=Math.cos(yaw),s=Math.sin(yaw);
 function inv([x,y,z]){return [x*c-z*s,y,x*s+z*c]}
 return {eye:inv([cam.eye[0]-p.x,cam.eye[1],cam.eye[2]-p.z]),forward:inv(cam.forward),up:inv(cam.up),right:inv(cam.right),fov:cam.fov}
}
async function main(){
 const stage=$("stage"),fx=$("fx"),ctx=fx.getContext("2d");
 let actor=await actorLayer({canvas:stage,mobile,...await assets()});
 const gl=actor.gl;
 const landscape=renderGarden(gl,mobile);
 let g=new Garden(),theta=0,pitch=.157,zoom=4.98;
 let w,h,cam,clock=0,animation="",tick=0;
 const sockets={
    head:{joint:"Head",offset:[0,.097,.014]},
    hand:{joint:"Wrist-1"},pin:{joint:"Solstice"},
    tip:{joint:"Rib08",offset:[0,.393,0]},edge:{joint:"Rib02",offset:[0,.402,0]},
    far:{joint:"Rib14",offset:[0,.402,0]},foot:{joint:"Ankle1"}
 };
 const back=document.createElement("canvas");
 back.style.cssText="position:absolute;inset:0;width:100%;height:100%;pointer-events:none";
 stage.before(back);
 const sky=back.getContext("2d"),cinema=lanternDance(sky,ctx);
 let track=[],anchor=null,swirl=0,lastTrace=-1;
 function render(){
   w=innerWidth;h=innerHeight;
   const movie=g.reel>0,frame=VOW-g.reel;
   const scale=(movie?Math.max(perf,.89):perf)*Math.min(devicePixelRatio,Math.sqrt((mobile?890000:1870000)/(w*h)));
   const width=Math.round(w*scale),height=Math.round(h*scale);
   if(fx.width!==width||fx.height!==height){fx.width=width;fx.height=height}
   if(movie&&(back.width!==width||back.height!==height)){back.width=width;back.height=height}
   back.hidden=!movie;
   $("hud").hidden=movie;
   ctx.setTransform(scale,0,0,scale,0,0);
   ctx.clearRect(0,0,w,h);
   const p=g.hero;
   const clip=movie?"PetalVow":g.move;
   if(clip!==animation){
     const loop=clip==="Ready"||clip==="Run";
     const fade=movie?4:clip==="Bloom"?9:clip==="Mist"?3:loop?7:5;
     animation=clip;

     actor.run({op:"clip",id:"Haryeon",clip,loop,fade});
     windTick=-16;track.length=0;
   }
   if(tick-windTick>=4){
     const spin=delta(facing,p.heading);
     let side=.68+.37*Math.sin(clock*1.45)+2.3*spin;
     if(g.move==="Spin"||g.move==="Bloom")side+=2.85;
     if(movie)side=1.6+.72*Math.sin(frame*.088);
     actor.wind({wind:[side,movie?.18:0,g.move==="Run"?-3.1:g.move==="Mist"?-5.1:-.79]});
     facing=p.heading;windTick=tick;
   }
   const r=actor.scene(tick/60);

   if(movie||timeline[g.move]){
      anchor=actor.run({op:"pose",id:"Haryeon",anchors:sockets});
   }
   if(movie){
      sky.setTransform(scale,0,0,scale,0,0);
      cam=cinema.lens(frame,anchor,w,h);
      Object.assign(r,cam,{radiance:.65+.27*Math.sin(frame*.08)});
      cinema.sky(frame,w,h,screen,anchor);
      actor.paint(r,width,height);
      cinema.foreground(frame,w,h,screen,anchor);
   }else{
      const kick=shake*Math.sin(clock*121);
      cam=viewpoint(g,theta+kick*.108,pitch+shake*Math.cos(clock*103)*.105,zoom+offset-shake*1.12,w/h);
      Object.assign(r,actorCamera(p,cam,0),{radiance:g.move==="Bloom"?.54:g.move==="Gale"?.38:.08});
      if(timeline[g.move]&&g.move!=="Mist"&&tick!==lastTrace){
        const c=Math.cos(p.heading),s=Math.sin(p.heading);
        const world=([x,y,z])=>[p.x+x*c+z*s,y,p.z+z*c-x*s];
        track.push({born:clock,pin:world(anchor.pin),tip:world(anchor.tip),edge:world(anchor.far)});
        lastTrace=tick;
      }
      track=track.filter(v=>clock-v.born<.172);
      actor.paint(r,width,height,null,()=>landscape(g,cam,clock,swirl));
   }
   return r.draw.length;
 }
  const turn=Math.PI;
 let input={},keys={},pointers=new Map(),stickX=0,stickY=0,drag=0;
 let paused=false,manual=0,auto=0,flash=0,shake=0,effects=[],noteTime=0,muted=false,context,musicTime=0,beat=0;
 let facing=-2.27,windTick=0,offset=0,accumulator=0,last=0,clearAt=0,perf=1,slow=0;
 document.body.classList.toggle("touch",mobile);
 if(!document.documentElement.requestFullscreen)$("full").hidden=true;
 function unlock(){
    if(muted||!window.AudioContext)return;
    if(!context){context=new AudioContext();musicTime=context.currentTime}
    if(context.state==="suspended")context.resume().catch(()=>{});
 }
 function tone(freq,dur=.36,vol=.05,wave="sine",end=freq,delay=0){
    if(!context||muted||paused)return;
    const now=context.currentTime+delay,o=context.createOscillator(),v=context.createGain();
    o.type=wave;o.frequency.value=freq;
    o.frequency.exponentialRampToValueAtTime(end,now+dur);
    v.gain.setValueAtTime(.0001,now);v.gain.linearRampToValueAtTime(vol,now+.012);
    v.gain.exponentialRampToValueAtTime(.0001,now+dur);
    o.connect(v);v.connect(context.destination);o.start(now);o.stop(now+dur+.03);
 }
 let hiss,lastThump=-1;
 function noiseSweep(delay,length,low,high,gain,q=.9){
   if(!context||muted||paused)return;
   const t=context.currentTime+delay;
   if(!hiss){
      hiss=context.createBuffer(1,context.sampleRate*2,context.sampleRate);
      const wave=hiss.getChannelData(0);
      for(let i=0;i<wave.length;i++)wave[i]=Math.random()*2-1
   }
   const n=context.createBufferSource(),f=context.createBiquadFilter(),v=context.createGain();
   n.buffer=hiss;f.type="bandpass";f.Q.value=q;
   f.frequency.setValueAtTime(low,t);f.frequency.exponentialRampToValueAtTime(high,t+length);
   v.gain.setValueAtTime(.00001,t);v.gain.linearRampToValueAtTime(gain,t+Math.min(.034,length*.17));
   v.gain.exponentialRampToValueAtTime(.0001,t+length);
   n.connect(f);f.connect(v);v.connect(context.destination);n.start(t,Math.random()*.47,length);
 }
 function impact(e){
   if(clock-lastThump<.088)return;
   lastThump=clock;
   const big=e.big;
   tone(big?164:216,big?.34:.19,big?.26:.175,"sine",big?34:52);
   noiseSweep(0,.115,5450,410,big?.31:.22,.53);
   noiseSweep(.017,big?.42:.21,670,76,big?.28:.16);
   tone(e.action==="Reverse"?1320:880,.29,.041,"sine",470,.012);
   if(big){tone(1570,.58,.039,"sine",1520,.049);tone(68,.32,.135,"triangle",38,.058)}
 }
 function overture(){
   noiseSweep(0,1.33,550,6500,.147);
   [392,588,784,988,1175,1568,1760].forEach((f,j)=>{
      const delay=.06+j*.147;
      tone(f,1.24,.052,"sine",f*.997,delay);
      tone(f*2,.61,.013,"sine",f*2.003,delay+.024);
   });
   noiseSweep(.818,.16,5900,1720,.121);
   tone(2093,.75,.052,"sine",1976,1.45);
   noiseSweep(1.85,.54,170,3640,.17);
   tone(73,1.2,.09,"triangle",54,1.27);
 }
 function music(){
    if(g.reel||!context||muted||paused||context.currentTime<musicTime)return;
    const base=[146.83,174.61,130.81,164.81][Math.floor(beat/8)%4];
    const notes=[2,3,4,0,4.5,4,3,0,2,3,4,5,4.5,0,3,4];
    if(!(beat%4)){tone(base,1.2,.024,"triangle");tone(base/2,1.4,.042)}
    if(beat%2===0)tone(base*1.5,.7,.013);
    let n=notes[beat%16];
    if(n)tone(n*base,.54,.016,"sine",n*base*.996);
    musicTime=context.currentTime+(g.wave===3?.203:.259);beat++;
 }
 function notify(label,secs=1.45){
    $("prompt").textContent=label;$("prompt").style.opacity=1;noteTime=clock+secs;
 }
 function event(e){
    e.born=clock;
    const push=(type,dur,extra={})=>effects.push({...e,type,dur,...extra});
    if(e.kind==="cast"){
      if(e.action==="Mist"){noiseSweep(0,.33,2170,270,.21);tone(440,.29,.065,"triangle",72);push("dash",.32)}
      else if(e.action==="Bloom"){
        noteTime=0;effects=[];
        overture();

      }else{noiseSweep(.036,.27,630,e.action==="Reverse"?3650:2350,.19);tone(194,.183,.041,"triangle",480)}
    }
    if(e.kind==="release"){noiseSweep(0,.54,4160,175,.24);tone(146,.48,.143,"triangle",48);push("aura",1.12);shake=.043;swirl=1;auto=1.5}
    if(e.kind==="slash"){
      push("arc",e.action==="Bloom"?.62:e.action==="Gale"?.54:.288);
      tone(980,.22,.039,"triangle",85);
    }
    if(e.kind==="hit"){
      push("number",.79,{dx:Math.random()-.5});
      shake=Math.max(shake,e.big?.142:.067);
      impact(e);push("strike",e.big?.41:.30);
    }
    if(e.kind==="land"){push("ripple",.31);tone(118,.26,.075,"triangle",40)}
    if(e.kind==="hurt"){
      push("number",.77,{y:1.62,dx:-.6});
      flash=.61;shake=.16;tone(152,.33,.114,"sawtooth",38);
    }
    if(e.kind==="heal"){push("number",.72,{y:1.5,dx:.5,n:e.n});tone(552,.45,.052,"sine",1024)}
    if(e.kind==="spawn"||e.kind==="burst"||e.kind==="hit"||e.kind==="heal"){
       let burst=e.kind==="burst";
       const color=e.kind==="heal"?"#99ffa6":["#7bffff","#ff96b4","#b395ff","#ffce6b"][e.color];
       for(let j=0;j<(burst?28:10);j++){
         const a=Math.random()*TAU,r=Math.random()*(burst?2.5:1.57);
         push("shard",.32+.38*Math.random(),{color,dx:Math.cos(a)*r,dz:Math.sin(a)*r,dy:Math.random()*2.44});
       }
       if(burst){tone(345,.41,.085,"sine",880);tone(970,.48,.049,"sine",1100,.079)}
    }
    if(e.kind==="wave"){notify(g.wave===2?"두 번째 물결":"황금 슬라임 왕 등장",1.85);manual=0;auto=2.2}
    if(e.kind==="won"||e.kind==="lost"){
      for(let i=0;i<4;i++)tone((e.kind==="won"?[393,494,587,784]:[392,293,246,196])[i],.84,.065,"triangle",e.kind==="won"?788:110,.14*i);
      clearAt=clock+1.1;
    }
 }
 function screen(x,y,z){
    const a=x-cam.eye[0],b=y-cam.eye[1],c=z-cam.eye[2];
    const dot=v=>v[0]*a+v[1]*b+v[2]*c;
    const depth=dot(cam.forward),s=h*.5/(cam.fy*Math.max(depth,.08));
    return {x:w*.5+dot(cam.right)*s,y:h*.5-dot(cam.up)*s,s,depth}
 }
 function path(points,color,width,close=false){
    ctx.beginPath();
    for(let k=0;k<points.length;k++){
       const pt=points[k];
       if(!k||pt.depth<.35||points[k-1].depth<.35)ctx.moveTo(pt.x,pt.y);else ctx.lineTo(pt.x,pt.y)
    }
    if(close){ctx.closePath();ctx.fillStyle=color;ctx.fill()}
    else{ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke()}
 }
 // Expanding strokes follow the attack plane. The short ribbon follows
 // the pin and outer ribs sampled from the same pose as the skinned fan.
 function trail(){
    if(track.length<2)return;
    const a=g.move,tint=a==="Bloom"?"#ffb15c":a==="Reverse"?"#ff80be":"#3ae9ff";
    ctx.save();ctx.globalCompositeOperation="lighter";ctx.lineJoin="round";
    const tip=track.map(p=>screen(...p.tip)),base=track.map(p=>screen(...p.pin)),rim=track.map(p=>screen(...p.edge));
    for(let i=1;i<track.length;i++){
      const u=clamp(1-(clock-track[i].born)/.172);
      ctx.globalAlpha=u*u*.47;
      path([base[i-1],tip[i-1],tip[i],base[i]],tint,0,true);
      ctx.globalAlpha=u*u*.21;
      path([rim[i-1],tip[i-1],tip[i],rim[i]],tint,0,true);
      ctx.globalAlpha=u*.92;
      path([tip[i-1],tip[i]],"#ffedaf",1.1+u*2.2);
      path([rim[i-1],rim[i]],tint,2.8);
    }
    ctx.restore()
 }
 function glimmer(x,y,r,color,opacity){
    if(r<=0)return;
    const grad=ctx.createRadialGradient(x,y,0,x,y,r);
    grad.addColorStop(0,"#fffceb");grad.addColorStop(.14,color+"da");grad.addColorStop(.46,color+"47");grad.addColorStop(1,color+"00");
    ctx.save();ctx.globalCompositeOperation="lighter";ctx.globalAlpha=opacity;ctx.fillStyle=grad;ctx.fillRect(x-r,y-r,r*2,r*2);ctx.restore()
 }
 function flare(x,y,angle,len,breadth,color,alpha){
    ctx.save();ctx.translate(x,y);ctx.rotate(angle);ctx.globalAlpha=alpha;ctx.fillStyle=color;
    ctx.beginPath();ctx.moveTo(-len*.19,0);ctx.lineTo(0,breadth);ctx.lineTo(len,0);ctx.lineTo(0,-breadth);ctx.fill();ctx.restore()
 }
 function strikeFX(e,t){
    const at=screen(e.x,e.y*.74,e.z);
    if(at.depth<.3)return;
    const z=clamp(at.s*.88,36,h*.39)*(e.big?1.38:1);
    const color=e.action==="Bloom"?"#ffb25e":e.action==="Reverse"?"#ff85b9":"#45dfff";
    const speed=1-(1-t)**3, fade=(1-t)**1.52;
    ctx.save();ctx.globalCompositeOperation="lighter";
    glimmer(at.x,at.y,z*(.8+speed*.55),color,fade*.95);
    const reverse=e.action==="Reverse"?1:-1;
    const theta=reverse*.58+.19*Math.sin(e.x*e.z);
    if(t<.57){
       const k=clamp(1-t/.57);
       for(let j=0;j<4;j++){
         const ang=theta+j*turn*.5;
         flare(at.x,at.y,ang,z*(j%2?.57:1.59)*(.45+speed),z*k*.068,color,k*.53);
         flare(at.x,at.y,ang,z*(j%2?.55:1.69)*(.49+speed),z*k*.026,"#ffffe3",k);
       }
    }
    for(let i=0;i<(e.big?30:16);i++){
       const a=2.4*i+e.yaw,s=.57+.49*Math.sin(i*52.21);
       const r=speed*z*s*1.72, x=at.x+r*Math.cos(a),y=at.y+r*Math.sin(a)+z*(t*t*.43-.19*t);
       const tint=i%3?color:"#ffdb64";
       flare(x,y,a,z*.43*fade*(.42+s),Math.max(1,z*.035*fade),tint,fade);
       if(i%4===0)flare(x,y,a+turn*.5,z*.27*fade,z*.016*fade,"#fffad5",fade)
    }
    ctx.restore()
 }
 function wake(e,t){
    const bloom=e.action==="Bloom",gale=e.action==="Gale",ult=bloom||gale;
    const radius=e.radius,reverse=e.action==="Reverse",round=ult||e.action==="Spin";
    const dir=reverse?-1:1,color=bloom?"#ffba4b":reverse?"#f67bae":"#1eeaff";
    let amp=clamp((1-t)*1.55),ease=1-(1-t)**3;
    const R=round?radius*(.15+.85*ease):(.94+(radius-.94)*Math.pow(ease,.7));
    const point=(a,r,y)=>screen(e.x+Math.sin(a)*r,y,e.z+Math.cos(a)*r);
    ctx.save();ctx.lineJoin="round";ctx.lineCap="round";
    for(let band=0;band<(ult?4:2);band++){
      let last;
      const segments=round?44:29;
      for(let k=0;k<=segments;k++){
        const u=k/segments;
        const sweep=round?TAU*.71:2.65;
        const a=e.yaw+dir*((u-.54)*sweep+(round?band*1.67+t*2.2:t*1.61-.59));
        const width=Math.max(.0001,Math.sin(Math.PI*u))**.55;
        const r=(R-.4*band)*(round?1:1-.35*(1-u));
        const y=round?.15+.29*band+.32*Math.sin(2*a+band)+t*.66:.13+band*.15+1.48*(reverse?1-u:u)-.22*t;
        const v=point(a,r,y);
        const b=point(a,r-(.61+.18*band)*width,y-(round?.23:.39*dir)*width);
        if(last&&Math.min(v.depth,b.depth,last.v.depth,last.b.depth)>1.24){
          const power=amp*width*(1-band*.135);
          ctx.globalCompositeOperation="source-over";
          ctx.globalAlpha=.59*power;
          path([last.b,last.v,v,b],color,0,true);
          ctx.globalCompositeOperation="lighter";
          ctx.globalAlpha=.13*power;path([last.v,v],color,clamp(v.s*.16,4,19));
          ctx.globalAlpha=.87*power;path([last.v,v],"#fffac1",clamp(v.s*.026,1.2,3.8));
          ctx.globalAlpha=.47*power;path([last.b,b],color,1.68);
        }
        last={v,b}
      }
    }
    ctx.globalCompositeOperation="lighter";
    for(let j=0;j<(round?66:20);j++){
       const a=e.yaw+(round?TAU:2.88)*((j*.618034)%1-.5)+dir*t*.75;
       const r=Math.min(R,5.8)*(.29+((j*.737)%1));
       const p=point(a,r,.33+Math.sin(t*turn*.91)*(1+(j%7)*.42));
       if(p.depth<1.12)continue;
       const size=clamp(p.s*.114,3,20)*amp;
       flare(p.x,p.y,1.16*turn+a+t*3,size,size*.25,j%3===0?"#fff4ad":color,amp*.97);
       if(j%4===0)flare(p.x,p.y,.66*turn+a+t*3,size*.83,size*.095,"#fffbca",amp);
    }
    ctx.restore();
 }
 function vignette(){
    const n=swirl;
    if(n>.002){
       ctx.save();
       const k=clamp((n-.72)*3.7);
       if(k>0){ctx.fillStyle="rgba(224,254,255,"+k*.8+")";ctx.fillRect(0,0,w,h)}
       ctx.restore()
    }
    if(shake>.026){
       ctx.save();ctx.globalCompositeOperation="lighter";ctx.translate(w*.5,h*.5);
       for(let j=0;j<31;j++){
         const a=j*2.399+(clock%1)*.07,r=.43+Math.sin(j*77)*.073;
         flare(w*r*Math.cos(a),h*r*Math.sin(a),a,Math.min(w,h)*shake*2.2,1.7,"#fde7b5",shake*2.15)
       }
       ctx.restore();
    }
 }
 function overlay(){
   if(g.reel)return;
   const p=g.hero,boss=g.enemies.find(e=>e.boss);
   $("boss").hidden=!boss;
   if(boss)$("boss").querySelector("i").style.width=100*boss.hp/boss.max+"%";
   $("counter").textContent=g.kills+" / 10";
   $("hp").textContent=p.hp+" / 300";
   $("bar").firstChild.style.width=p.hp/3+"%";
   $("energy").firstChild.style.width=p.energy+"%";
   $("hint").style.opacity=g.running?"0":"1";
   if(clock>noteTime)$("prompt").style.opacity=0;
   [...$("wave").children].forEach((e,j)=>e.classList.toggle("lit",j<g.wave));
   for(let b of ["skill","dash","ult"]){
     const ok=b==="ult"?p.energy>=100:!p[b];
     $(b).classList.toggle("waiting",!ok);$(b).classList.toggle("ready",ok);
     $(b).querySelector("em").textContent=ok?"":b==="ult"?p.energy+"%":(p[b]/60).toFixed(1);
   }
   const G=ctx.createRadialGradient(w/2,h*.45,h*.29,w/2,h*.45,Math.max(w*.72,h*.7));
   G.addColorStop(0,"transparent");G.addColorStop(1,flash>0?"rgba(240,28,59,"+flash+")":"#1233583d");
   ctx.fillStyle=G;ctx.fillRect(0,0,w,h);
   vignette();trail();
   const near=g.nearest();
   for(let e of g.enemies){
     const pt=screen(e.x,e.y+e.size*(e.boss?1.51:1.39),e.z);
     if(pt.depth<1||pt.x<10||pt.x>w-10||pt.y<0){
       if(!g.running||e!==near)continue;
       let a=delta(Math.PI-theta,bearing(p,e));
       ctx.save();ctx.translate(w/2-Math.sin(a)*w*.411,h/2-Math.cos(a)*h*.314);
       ctx.rotate(-a);ctx.fillStyle="#ffeb9b";ctx.strokeStyle="#923c48";ctx.lineWidth=2;
       ctx.beginPath();ctx.moveTo(0,-14);ctx.lineTo(9,7);ctx.lineTo(0,3);ctx.lineTo(-9,7);ctx.closePath();ctx.stroke();ctx.fill();ctx.restore();
       continue;
     }
     const {x,y,s}=pt,W=clamp(s*.69*e.size,34,82),H=mobile?5:6;
     if(!e.boss){
       ctx.fillStyle="#362036c9";ctx.fillRect(x-W*.5-1,y-1,W+2,H+2);
       ctx.fillStyle="#ff6055";ctx.fillRect(x-W*.5,y,W*e.hp/e.max,H);
       ctx.fillStyle="#ffbb99";ctx.fillRect(x-W*.5,y,W*e.hp/e.max,1.2);
     }
     if(g.running&&e===near){
       ctx.fillStyle="#fff3b4";ctx.strokeStyle="#835734";ctx.lineWidth=1;
       ctx.beginPath();ctx.moveTo(x-7,y-14);ctx.lineTo(x,y-6);ctx.lineTo(x+7,y-14);ctx.lineTo(x,y-11);ctx.closePath();ctx.fill();ctx.stroke();
     }
   }
   effects=effects.filter(e=>clock<e.born+e.dur);
   for(let e of effects.sort((a,b)=>Number(a.type==="number")-Number(b.type==="number"))){
     let t=(clock-e.born)/e.dur;
     if(e.type==="arc"){wake(e,t);continue}
     if(e.type==="strike"){strikeFX(e,t);continue}
     ctx.save();ctx.globalAlpha=Math.min(1,(1-t)*2);
     if(e.type==="shard"){
       const v=screen(e.x+e.dx*t,.61+e.dy*t*2-3.15*t*t,e.z+e.dz*t);
       if(v.depth>.45){
         ctx.translate(v.x,v.y);ctx.rotate(7*t+e.dx);ctx.fillStyle=e.color;
         let d=clamp(.056*v.s,2,9)*(1-.6*t);
         ctx.beginPath();ctx.ellipse(0,0,d,d*.44,0,0,TAU);ctx.fill()
       }
     }else if(e.type==="dash"){
       let pts=[];
       for(let k=0;k<3;k++){
         const x=(k-1)*.36;
         pts=[screen(e.x+x,.3+k*.36,e.z),screen(p.x+x,.4+k*.4,p.z)];
         path(pts,"#b9ffff",3)
       }
     }else if(e.type==="number"){
       let at=screen(e.x+e.dx*.59,e.y+.64+1.35*t-.57*t*t,e.z);
       if(at.depth>.25){
         let size=(e.big?43:29)*(mobile?.73:1)*(1+.38*Math.exp(-((t-.095)**2)/.008)-.18*t);
         ctx.font="italic 900 "+size+"px Georgia,serif";ctx.textAlign="center";
         ctx.lineWidth=4.3;ctx.strokeStyle="#241735b8";ctx.shadowBlur=7;ctx.shadowColor="#31203799";
         ctx.fillStyle=e.kind==="hurt"?"#ff8b89":e.kind==="heal"?"#a5ff82":e.big?"#ffde7b":"#faffff";
         const tx=(e.kind==="hurt"?"−":e.kind==="heal"?"+":"")+e.n;
         ctx.strokeText(tx,at.x,at.y);ctx.fillText(tx,at.x,at.y);
       }
     }else{
       let pts=[];
       for(let j=0;j<=48;j++){
         let a=j/48*TAU,r=e.radius?e.radius*t:1.9;
         pts.push(screen(e.x+Math.sin(a)*r,e.radius?.12:t*2.6,e.z+Math.cos(a)*r))
       }
       path(pts,e.radius?"#fff7c9":"#ffdd7a",4);
     }
     ctx.restore()
   }
 }
 function release(){
    input={};keys={};pointers.clear();stickX=stickY=0;drag=0;$("stick").style.transform="";
    for(let k of ["attack","skill","dash","ult"])$(k).classList.remove("down")
 }
 function show(on){
    paused=on;release();$("veil").hidden=!on;
    if(!on){last=performance.now();unlock();return}
    context?.suspend();
    const won=g.end==="won",done=!!g.end,seconds=(g.time/60).toFixed(1);
    $("heading").textContent=done?won?"정원에 핀 승리":"다시 피는 꽃":"잠시 쉬어가기";
    $("resume").hidden=done;
    let best=0;
    try{
       best=Number(localStorage.getItem("bloom.time"))||0;
       if(won&&(!best||Number(seconds)<best)){best=Number(seconds);localStorage.setItem("bloom.time",seconds)}
    }catch{}
    $("report").innerHTML=done?
       "슬라임 "+g.kills+"마리 처치　·　"+seconds+"초<br>"+(won?"최고 기록　"+best.toFixed(1)+"초":"붉은 원이 차오르면 회피하세요.<br>왕의 충격파는 회피로 통과할 수 있어요."):
       (mobile?"왼쪽 스틱으로 이동 · 빈 곳을 밀어 시점 회전<br>부채를 누르고 있으면 가까운 적을 연속 공격<br>달리기로 회피 · 소용돌이로 광역 공격<br>기운이 차면 꽃 모양 궁극기를 누르세요.":"WASD 이동　·　드래그 시점　·　휠 확대<br>클릭 또는 J 연격　·　Shift / Space 회피<br>E 바람꽃　·　Q 연화난무　·　Esc 일시 정지")+"<br>붉은 원을 피하고 초록 결정을 모아 체력을 회복하세요.";
 }
 $("pause").onclick=()=>show(true);
 $("resume").onclick=()=>show(false);
 $("restart").onclick=()=>{
    g=new Garden();lastThump=-1;lastTrace=-1;track=[];anchor=null;swirl=0;theta=0;pitch=.157;zoom=4.98;clock=0;tick=0;
    windTick=0;facing=g.hero.heading;animation="";flash=shake=auto=manual=noteTime=clearAt=offset=0;
    effects=[];show(false);
 };
 $("audio").onclick=()=>{
   muted=!muted;$("audio").classList.toggle("off",muted);
   if(muted)context?.suspend();else unlock()
 };
 $("full").onclick=async()=>{
   try{
      if(document.fullscreenElement)await document.exitFullscreen();
      else await document.documentElement.requestFullscreen();
   }catch{notify("브라우저가 전체 화면을 지원하지 않습니다.")}
 };
 window.addEventListener("visibilitychange",()=>{if(document.hidden&&g.running&&!paused)show(true)});
 window.addEventListener("blur",release);
 window.addEventListener("contextmenu",e=>e.preventDefault());
 const actions={KeyJ:"attack",KeyE:"skill",KeyQ:"ult",ShiftLeft:"dash",ShiftRight:"dash",Space:"dash"};
 const held=k=>[...pointers.values()].some(p=>p.type===k)||Object.keys(keys).some(key=>keys[key]&&actions[key]===k);
 function press(k){
   input[k]=true;$(k).classList.add("down");
   if(k==="ult"&&g.hero.energy<100)notify("연화 기운  "+g.hero.energy+" / 100",.81)
 }
 window.addEventListener("keydown",e=>{
    if(e.code==="Escape"&&!g.end&&!e.repeat){show(!paused);return}
    if(paused||g.reel||e.repeat||e.ctrlKey||e.altKey||e.metaKey)return;
    unlock();keys[e.code]=true;let k=actions[e.code];
    if(k){e.preventDefault();press(k)}
 });
 window.addEventListener("keyup",e=>{
    keys[e.code]=false;let k=actions[e.code];if(k&&!held(k))$(k).classList.remove("down")
 });
 function pad(e){
    const r=$("pad").getBoundingClientRect(),radius=r.width*.333;
    const x=e.clientX-r.left-r.width*.5,y=e.clientY-r.top-r.height*.5;
    const s=Math.max(radius,Math.hypot(x,y));
    stickX=x/s;stickY=y/s;
    $("stick").style.transform="translate("+stickX*radius+"px,"+stickY*radius+"px)"
 }
 window.addEventListener("pointerdown",e=>{
    if(paused||g.end||g.reel||e.target.closest("nav"))return;
    unlock();
    let btn=e.target.closest("#buttons button");
    const type=btn?btn.id:e.target.closest("#pad")?"pad":"view";
    let entry={type,x:e.clientX,y:e.clientY,moved:0,at:clock,mouse:e.pointerType==="mouse"&&e.button===0};
    pointers.set(e.pointerId,entry);
    e.target.setPointerCapture?.(e.pointerId);
    if(type==="pad")pad(e);
    else if(btn)press(type);
 });
 window.addEventListener("pointermove",e=>{
   const ptr=pointers.get(e.pointerId);if(!ptr||g.reel)return;
   if(ptr.type==="pad")pad(e);
   if(ptr.type!=="view")return;
   const dx=e.clientX-ptr.x,dy=e.clientY-ptr.y;
   ptr.x=e.clientX;ptr.y=e.clientY;
   ptr.moved+=Math.hypot(dx,dy);
   if(ptr.moved>4){
     theta+=dx/(innerHeight*.002+1)*.009;pitch=clamp(pitch+dy*.0034,-.036,.86);
     manual=2.8;drag=1
   }
 });
 function up(e){
    const ptr=pointers.get(e.pointerId);if(!ptr)return;
    pointers.delete(e.pointerId);
    if(ptr.type==="pad"){stickX=stickY=0;$("stick").style.transform=""}
    else if(ptr.type==="view"){
      if(ptr.moved<7&&e.type==="pointerup"&&e.button===0)input.attack=true;
      drag=0;
    }else if(!held(ptr.type))$(ptr.type).classList.remove("down")
 }
 window.addEventListener("pointerup",up);window.addEventListener("pointercancel",up);
 window.addEventListener("wheel",e=>{if(!paused&&!g.reel){zoom=clamp(zoom+e.deltaY*.003,3.2,7.1);manual=2.4}});
 function advance(){
    const sx=stickX+(keys.KeyD||keys.ArrowRight?1:0)-(keys.KeyA||keys.ArrowLeft?1:0);
    const sz=stickY+(keys.KeyS||keys.ArrowDown?1:0)-(keys.KeyW||keys.ArrowUp?1:0);
    const c=Math.cos(theta),s=Math.sin(theta);
    const dx=c*sx-s*sz,dz=s*sx+c*sz;
    if(held("attack")||[...pointers.values()].some(o=>o.type==="view"&&o.mouse&&o.moved<=4&&clock-o.at>.15))input.attack=true;
    const before=g.tick;
    g.step({...input,dx,dz});
    if(g.tick!==before||g.reel)tick++;
    if(input.attack||input.skill||input.ult)auto=1.38;
    input={};clock+=1/60;
    for(const e of g.events)event(e);
    g.events.length=0;
    if(g.reel)return;
    const target=g.nearest();
    if(manual>0)manual-=1/60;
    if(auto>0)auto-=1/60;
    if(g.running&&!drag&&manual<=0){
       if(target&&auto>0&&Math.hypot(sx,sz)<.15){
          const desired=turn-bearing(g.hero,target),diff=delta(theta,desired);
          if(Math.abs(diff)>.23&&distance(g.hero,target)>1.06)theta+=clamp(diff*.068,-.055,.055)
       }
       pitch=mix(pitch,target&&distance(g.hero,target)<2.65?(target.boss?.53:.424):.322,.039);
    }
    offset=mix(offset,g.running?(g.move==="Bloom"?2.55:g.wave===3?1.85:1.24):0,.061);
    swirl*=.97;shake*=.76;flash=Math.max(0,flash-.028);
    if(clearAt&&clock>=clearAt)show(true)
 }
 function frame(now){
    try{
      const elapsed=Math.max(0,now-(last||now));last=now;
      if(!paused){
        if(g.running&&elapsed>36)slow++;else slow=Math.max(0,slow-1);
        if(slow>21&&perf>.67){perf=Math.max(.66,perf*.84);slow=0}
        accumulator+=Math.min(130,elapsed);
        while(accumulator>=1000/60&&!paused){advance();accumulator-=1000/60}
        render();overlay();music();
      }
      requestAnimationFrame(frame)
    }catch(err){$("loader").hidden=false;$("load").textContent=err.message;console.error(err.stack)}
 }
 stage.addEventListener("webglcontextlost",e=>{
    e.preventDefault();paused=true;$("loader").hidden=false;
    $("load").innerHTML="그래픽 연결이 끊겼습니다.<br><button style='margin:16px auto;padding:10px;color:#17334f'>다시 열기</button>";
    $("load").querySelector("button").onclick=()=>location.reload()
 });
 const first=actor.scene(0);
 actor.paint(first,180,180,{a:.05,b:0,d:.623,y:1.555});
 $("face").getContext("2d").drawImage(stage,0,0);
 const batches=render();overlay();$("loader").hidden=true;
 window.haeonBloom={state:()=>g.state(),error:()=>gl.getError(),batches};
 requestAnimationFrame(frame);

}

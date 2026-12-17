// The same 60 Hz simulation runs in the browser and in "haeon bloom simulate".
const TAU=2*Math.PI, clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)), mix=(x,y,t)=>x+(y-x)*t;
const delta=(a,b)=>Math.atan2(Math.sin(b-a),Math.cos(b-a));
const distance=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
const bearing=(a,b)=>Math.atan2(b.x-a.x,b.z-a.z);
const timeline={
  Flourish:[27,10,23,3.6], Reverse:[28,11,28,3.9], Spin:[39,16,42,4.35],
  Mist:[21,0,0,0], Gale:[41,15,66,6.35], Bloom:[72,24,142,9.8]
};
const arena=13.65, VOW=144;
class Garden{
  constructor(){
    this.hero={x:0,z:6.7,heading:-2.27,hp:300,energy:0,inv:0,dash:0,skill:0,vx:0,vz:0};
    this.enemies=[]; this.hearts=[];this.pulses=[];this.wave=1;this.kills=0;
    this.time=0;this.tick=0;this.reel=0;this.running=false;this.end="";this.combo=0;
    this.move="Ready";this.start=0;this.wait=0;this.freeze=0;this.events=[];
    this.spawn(1);
  }
  event(kind,o,extra={}){this.events.push({kind,x:o.x,z:o.z,...extra})}
  spawn(n){
    this.wave=n;
    const p=this.hero;
    const add=(x,z,color,size=1)=>{
      const boss=size>1.5;
      const hp=boss?1090:color===2?225:color===1?165:124;
      const e={x,z,color,size,boss,hp,max:hp,y:0,face:bearing({x,z},p),mode:"idle",delay:60+this.enemies.length*28,flash:0,stun:0,age:0,vx:0,vz:0};
      this.enemies.push(e);
      if(n>1)this.event('spawn',e,{color});
    };
    if(n===1){
      add(-2.12,2.74,0,1.07);add(2.04,1.48,1,1.15);add(-1.78,-2.1,0,.91);
    }else{
      let dir=bearing(p,{x:0,z:0});
      if(Math.hypot(p.x,p.z)<3)dir=p.heading;
      const d=Math.min(8,5.8+Math.hypot(p.x,p.z)*.33);
      for(let i of n===2?[-1.5,-.5,.5,1.5]:[0,-1,1]){
        let a=dir+i*.46;
        add(p.x+Math.sin(a)*d,p.z+Math.cos(a)*d,n===3&&i===0?3:n===3?1:i<0?2:0,n===3&&i===0?1.95:1.02);
      }
    }
  }
  nearest(){
    let best=null;
    for(const e of this.enemies)if(e.hp>0&&(!best||distance(e,this.hero)<distance(best,this.hero)))best=e;
    return best;
  }
  contain(e,r){
    const d=Math.hypot(e.x,e.z);
    if(d>r){e.x*=r/d;e.z*=r/d}
  }
  cast(a,yaw){
    let p=this.hero;
    this.move=a;this.start=this.tick;this.yaw=yaw;
    if(a==="Mist"){p.dash=68;p.inv=25}
    if(a==="Gale"){p.skill=255;p.inv=20}
    if(a==="Bloom"){this.reel=VOW;p.vx=0;p.vz=0;p.energy=0;p.inv=88;p.hp=Math.min(300,p.hp+35)}
    this.event('cast',p,{action:a,yaw});
  }
  damage(e,n,force){
    const p=this.hero,a=bearing(p,e);
    e.hp=Math.max(0,e.hp-n); e.flash=8;
    if(!e.boss&&e.mode==='idle'){e.stun=13;e.vx+=Math.sin(a)*force;e.vz+=Math.cos(a)*force}
    if(this.move!=="Bloom")p.energy=Math.min(100,p.energy+(e.hp===0?10:5));
    this.event('hit',e,{n,action:this.move,yaw:a,color:e.color,y:e.y+e.size*.94,big:n>40});
    this.freeze=Math.max(this.freeze,n>=100?6:n>=40?4:2);
    if(!e.hp){
      this.event('burst',e,{color:e.color,size:e.size});
      this.kills++;
      if(this.kills%2===0)this.hearts.push({x:e.x,z:e.z,born:this.tick});
    }
  }
  attack(){
    const a=this.move,p=this.hero,[,impact,power,radius]=timeline[a];
    const age=this.tick-this.start;
    if(age!==impact&&!(a==="Bloom"&&(age===38||age===51)))return;
    const radial=a==='Bloom'||a==='Spin'||a==='Gale';
    this.event("slash",p,{action:a,yaw:this.yaw,radius});
    for(const e of this.enemies){
      const d=distance(e,p);
      if(d<radius+e.size*.51&&(radial||d<1.4||Math.abs(delta(this.yaw,bearing(p,e)))<1.37)){
        this.damage(e,age===impact?power:46,radial?6:2.6);
      }
    }
  }
  hurt(n,e){
    const p=this.hero;
    if(p.inv>0)return;
    p.hp=Math.max(0,p.hp-n);p.inv=37;
    let a=bearing(e,p);
    p.vx+=Math.sin(a)*7;p.vz+=Math.cos(a)*7;
    this.event("hurt",p,{n});
    if(!p.hp){this.end="lost";this.event("lost",p)}
  }
  slime(e){
    const p=this.hero, d=distance(p,e), a=bearing(e,p),b=e.boss;
    const id=this.enemies.indexOf(e), reach=b?3.3:1.53;
    e.age++;e.flash=Math.max(0,e.flash-1);e.stun=Math.max(0,e.stun-1);
    if(e.mode==="idle"){
      e.face+=delta(e.face,a)*.18;
      e.y=Math.max(0,.22*Math.sin((this.tick+28*id)*.105));
      if(!this.running||e.stun)return;
      e.delay--;
      if(e.delay<=0&&d<(b?8:4.6)){
        e.tx=p.x;e.tz=p.z;e.sx=e.x;e.sz=e.z;
        e.mode="warn";e.age=0;e.reach=reach;
        this.event("warn",e);
      }else if(d>1.6){
        const v=(b?1.85:1.47)*(.38+e.y*5);
        e.x+=Math.sin(a)*v/60;e.z+=Math.cos(a)*v/60;
      }
    }else if(e.mode==="warn"){
      e.y*=.7;
      if(e.age>=(b?55:37)){e.mode="air";e.age=0}
    }else{
      const t=clamp(e.age/(b?39:31));
      e.x=mix(e.sx,e.tx,t);e.z=mix(e.sz,e.tz,t);
      e.y=4*t*(1-t)*(b?3.25:1.97);
      if(t===1){
        e.mode="idle";e.age=0;e.delay=b?62:80+id*9;
        this.event('land',e,{radius:reach});
        if(distance(e,p)<reach)this.hurt(b?56:28,e);
        if(b){
          this.pulses.push({x:e.x,z:e.z,r:reach});
          if(e.hp<640)this.pulses.push({x:e.x,z:e.z,r:.05});
        }
      }
    }
  }
  step(input={}){
    if(this.end)return;
    if(this.reel){
      this.reel--;
      if(!this.reel)this.event("release",this.hero,{yaw:this.yaw});
      return;
    }
    const p=this.hero;
    const {dx=0,dz=0,attack,skill,dash,ult}=input;
    const speed=Math.hypot(dx,dz);
    if(speed||attack||skill||dash||ult)this.running=true;
    for(let k of ['attack','skill','dash','ult'])if(input[k])this[k+'At']=this.tick+(k==="skill"||k==="ult"?31:9);
    if(this.freeze>0){this.freeze--;return}
    this.tick++;
    if(this.running)this.time++;
    for(const key of ["dash","inv","skill"])p[key]=Math.max(0,p[key]-1);
    if(timeline[this.move]&&this.tick-this.start>=timeline[this.move][0])this.move="Ready";
    const target=this.nearest(), angle=speed>.05?Math.atan2(dx,dz):p.heading;
    if(this.dashAt>=this.tick&&p.dash===0&&this.move!=="Bloom"){
      this.cast("Mist",angle);this.dashAt=0;
    }
    const cancel=["Flourish","Reverse","Spin"].includes(this.move)&&this.tick-this.start>timeline[this.move][1]+3
      &&(this.skillAt>=this.tick&&!p.skill||this.ultAt>=this.tick&&p.energy>=100);
    if(!timeline[this.move]||cancel){
      const aim=target?bearing(p,target):angle;
      if(this.ultAt>=this.tick&&p.energy>=100){this.cast("Bloom",aim);this.ultAt=0}
      else if(this.skillAt>=this.tick&&!p.skill){this.cast("Gale",aim);this.skillAt=0}
      else if(this.attackAt>=this.tick){
        if(this.tick-this.last>65)this.combo=0;
        this.cast(["Flourish","Reverse","Spin"][this.combo],aim);
        this.combo=(this.combo+1)%3;this.last=this.tick;this.attackAt=0;
      }else this.move=speed>.05?"Run":"Ready";
    }
    if(this.reel)return;
    const a=this.move,age=this.tick-this.start;
    let v=clamp(speed)*5.12, dir=angle;
    if(timeline[a]){
      dir=this.yaw;
      if(a==="Mist")v=18*(1-age/23);
      else{
        const dist=target?distance(p,target):0;
        const beat=age/timeline[a][1],power=clamp((beat-.08)/.84);
        const surge=a==="Bloom"?0:Math.sin(Math.PI*power)**1.38;
        v=beat<1&&dist>1.58?Math.min(15,(dist-1.55)*17)*(.17+1.17*surge):0;
        this.attack();
      }
    }
    if(v>0||timeline[a]){
      const step=delta(p.heading,dir)*(timeline[a]?.38:.235);
      p.heading+=clamp(step,-.39,.39);
    }
    p.vx=mix(p.vx,Math.sin(dir)*v,.33);p.vz=mix(p.vz,Math.cos(dir)*v,.33);
    p.x+=p.vx/60;p.z+=p.vz/60;
    this.contain(p,arena);
    this.enemies=this.enemies.filter(e=>e.hp>0);
    for(let e of this.enemies){
      this.slime(e);
      if(e.mode==="idle"){
        for(let q of [p,...this.enemies]){
          if(q===e||q.y>.5)continue;
          const sep=(q===p?.38:q.size*.54)+.58*e.size, d=distance(e,q);
          if(d<sep){let a=bearing(q,e);e.x+=Math.sin(a)*(sep-d)*.25;e.z+=Math.cos(a)*(sep-d)*.25}
        }
        e.x+=e.vx/60;e.z+=e.vz/60;e.vx*=.87;e.vz*=.87;
        this.contain(e,arena+.35);
      }
    }
    this.pulses=this.pulses.filter(q=>{
      q.r+=.146;
      if(Math.abs(distance(q,p)-q.r)<.32)this.hurt(39,q);
      return q.r<11;
    });
    this.hearts=this.hearts.filter(q=>{
      const d=distance(p,q);
      if(d<2.95){q.x=mix(q.x,p.x,.13);q.z=mix(q.z,p.z,.13)}
      if(d>.7)return true;
      const n=Math.min(32,300-p.hp);p.hp+=n;if(n)this.event("heal",p,{n});return false;
    });
    if(!this.enemies.length&&!this.end){
      if(++this.wait>79){
        if(this.wave===3){this.end="won";this.event("won",p)}
        else{this.spawn(this.wave+1);this.event("wave",p)}
        this.wait=0;
      }
    }
  }
  state(){
    return {time:this.time,cinematic:this.reel?{name:"PetalVow",frame:VOW-this.reel,frames:VOW}:null,hero:this.hero,wave:this.wave,kills:this.kills,move:this.move,
      enemies:this.enemies.map(({x,z,hp,mode,boss})=>({x,z,hp,mode,boss})),end:this.end};
  }
}
if(typeof module!=="undefined")module.exports={Garden};

// One tile is 16 pixels. Columns on the right are exclusive. Positive Y is up.
const TAU=Math.PI*2, clamp=(n,a,b)=>Math.max(a,Math.min(b,n)), lerp=(a,b,t)=>a+(b-a)*t;
const maps=[
 {
 name:"꽃등 나루",length:124,
 ground:[[0,16,4],[19,28,4],[28,34,5],[38,48,4],[51,58,6],[61,74,4],[78,86,5],[89,94,6],[99,110,4],[114,124,5]],
 ledges:[[10,14,7],[16,20,9],[25,29,8],[33,37,10],[43,47,8],[56,61,9],[67,71,7],[73,77,9],[83,87,9],[95,99,8],[103,108,7],[110,114,9]],
 spikes:[[30,32,5],[69,71,4],[102,104,4]],
 springs:[[45,4],[85,5]],flags:[[41,4],[80,5]],
 flowers:[[18,10.1],[75,10.1],[112,10.1]],
 enemies:[[11.7,4,0],[24,4,0],[35,8,2],[46.5,4,1],[55,6,0],[64,4,0],[73,7,2],[91,6,1],[100,4,1],[108,4,0],[116,5,0]],
 pots:[[8.4,4],[32.8,5],[52,6],[65.5,4],[93,6],[115,5]],
 shards:[[6,5,3],[11,8,3],[19.9,5,3],[26,9,3],[34,11,3],[39,5,2],[52,7,3],[57,10,4],[68,8,3],[81,6,3],[90,7,3],[95.5,9,3],[104,8,4],[115.5,6,4]]
 },
 {
 name:"구름 수로",length:146,
 ground:[[0,11,4],[15,20,5],[25,32,4],[37,44,7],[48,59,4],[64,69,5],[75,80,7],[86,98,4],[102,108,5],[112,118,7],[124,133,4],[138,146,5]],
 ledges:[[7,11,7],[12,15,9],[20,23,8],[30,35,8],[35,39,11],[44,48,9],[52,55,8],[59,63,8],[69,72,8],[72,76,11],[81,84,6],[90,94,8],[98,102,7],[108,111,9],[118,121,10],[127,130,7],[133,136,9]],
 spikes:[[27,29,4],[53,55,4],[92,95,4],[104,106,5],[129,131,4]],
 springs:[[30.3,4],[57.8,4],[67.9,5],[97,4],[132,4]],flags:[[50,4],[88,4],[125,4]],
 flowers:[[36.6,12],[74.4,12],[120,11]],
 enemies:[[8,4,1],[17,5,0],[22,8,2],[39,7,3],[47,7,2],[56,4,1],[65,5,0],[78,7,1],[82.5,8,2],[91,4,3],[101,9,2],[115,7,3],[122,7,2],[127,4,0],[140,5,1]],
 pots:[[16,5],[42,7],[51.5,4],[77,7],[96,4],[113,7],[139,5]],
 shards:[[5,5,3],[8,8,3],[12.5,10,3],[17.5,6,2],[20.5,9,3],[31,9,3],[40,8,3],[44.5,10,3],[52.5,9,3],[60,9,3],[70,9,3],[76,8,3],[81.5,7,3],[90.5,9,3],[98.5,8,3],[108.5,10,3],[115,8,3],[127,8,3],[133.5,10,3],[139,6,3]]
 },
 {
 name:"달빛 궁터",length:132,
 ground:[[0,12,4],[16,21,6],[25,33,4],[38,43,5],[47,56,4],[62,69,6],[74,79,5],[84,91,7],[96,105,4],[105,132,4]],
 ledges:[[6,10,8],[12,16,10],[21,24,8],[28,32,8],[34,38,10],[43,47,8],[51,54,8],[57,60,6],[65,69,10],[70,73,8],[79,83,9],[91,95,8],[99,103,7]],
 spikes:[[7,10,4],[27,30,4],[51,54,4],[64,66,6],[86,88,7]],
 springs:[[11,4],[32,4],[55,4],[78,5],[90,7]],flags:[[48,4],[76,5],[102,4]],
 flowers:[[14.5,11],[36.5,11],[67,11]],
 enemies:[[6,4,1],[18,6,3],[23,7,2],[31,4,1],[41,5,3],[46,8,2],[50,4,0],[58,8,2],[67,6,1],[72,8,2],[85,7,1],[89,7,3],[97.7,4,1]],
 pots:[[10.4,4],[26,4],[39,5],[63,6],[75,5],[98.8,4]],
 shards:[[4.6,5,2],[7,9,3],[17,7,3],[21.5,9,3],[29,9,3],[39,6,3],[43.5,9,3],[51.5,9,3],[57.5,7,3],[62.5,7,2],[70,9,3],[80,10,3],[84.5,8,2],[91.5,9,4],[99.5,8,3]]
 }];
const BLOCK=160;
function projectMoon(){
 const map=Array.from({length:22},()=>Array(BLOCK*maps.length).fill("."));
 maps.forEach((m,i)=>{
   for(let [a,b,y] of m.ground)for(let x=a;x<b;x++)for(let j=0;j<y;j++)map[21-j][x+i*BLOCK]="#";
   for(let [a,b,y] of m.ledges)for(let x=a;x<b;x++)map[22-y][x+i*BLOCK]="=";
 });
 return {format:1,title:"하련 · 달빛고개",world:{spawn:[4,4,0],gravity:39,jump:15.4,speed:8.3,sprint:2.8},assets:{},hud:{},entities:{},rules:{},state:{},
   plane:{mode:"platform",size:[30,17],ppu:16,body:[1.03,2.06],hero:"mask",palette:{A:"#ffffff"},sprites:{mask:{frames:[["A"]]}},actors:{},
   tiles:{"#":{kind:"solid",sprite:"mask"},"=":{kind:"platform",sprite:"mask"}},map:map.map(r=>r.join(""))}};
}
function newRoad(run,save){
 const g=new Road(run);
 g.load(save);return g
}
class Road{
 constructor(run){this.run=run;this.events=[];this.frame=0;this.ticks=0;this.lock=0;this.closed=false}
 load(save){
   const valid=save&&Number.isInteger(save.index)&&maps[save.index];
   this.level=valid?save.index:0;this.hp=5;this.coins=valid?(save.coins|0):0;this.falls=valid?(save.falls|0):0;
   this.ticks=valid?(save.ticks|0):0;this.kills=valid?(save.kills|0):0;
   this.flowers=valid?(save.flowers|0):0;this.check=valid&&Number.isInteger(save.check)?save.check:-1;
   this.collected=new Set(valid&&Array.isArray(save.collected)?save.collected:[]);
   this.begin();
 }
 save(){return {index:this.level,coins:this.coins,flowers:this.flowers,kills:this.kills,falls:this.falls,ticks:this.ticks,check:this.check,collected:[...this.collected]}}
 begin(){
   this.map=maps[this.level];this.offset=BLOCK*this.level;
   this.check=clamp(this.check,-1,this.map.flags.length-1);
   this.items=[];this.shots=[];this.lock=0;this.hitstop=0;this.end=false;this.transition=0;
   this.boss=null;this.victory=false;this.ending=0;this.combat=0;
   const item=(x,y,type,idx)=>{let id=this.items.length;this.items.push({x,y,type,id,idx,alive:!this.collected.has(id)})};
   for(let [x,y,n] of this.map.shards)for(let i=0;i<n;i++)item(x+i,y+.31*Math.sin(i/(n-1)*Math.PI),"shard");
   for(let [x,y] of this.map.pots)item(x,y+.65,"pot");
   this.map.flowers.forEach(([x,y],i)=>item(x,y,"flower",3*this.level+i));
   this.enemies=this.map.enemies.map(([x,y,type],i)=>{
     const pad=this.map.ground.find(([l,r,h])=>h===y&&l<=x&&r>x);
     let hp=[2,3,2,4][type];
     return {x,y,type,home:x,base:y,l:pad?pad[0]+.7:x-2,r:pad?pad[1]-.7:x+2,dir:-1,hp,max:hp,flash:0,cool:66+i*11%63,phase:i*17,dead:false};
   });
   this.revive();
 }
 emit(kind,o,props={}){this.events.push({kind,x:o.x,y:o.y,...props})}
 warp(x,y){
   this.run({op:"warp",at:[x+this.offset,y,0]});
   Object.assign(this.p,{x,y,vx:0,vy:0,ground:false})
 }
 revive(){
   const [x,y]=this.map.flags[this.check]||[4,4];
   this.p={x,y,vx:0,vy:0,face:1,ground:true,coyote:6,air:1,buffer:0,attack:0,swing:0,dash:0,cool:0,immune:0,stagger:0,chain:0,bounce:0,ascend:false};
   this.warp(x,y);
   // Warp clears native ground contact. Resolve it before accepting the first jump.
   this.run({op:"step",move:[0,0]});
   this.p.ground=true;this.p.immune=this.check>=0||this.falls>0?55:0;this.shots=[];this.boss=null;this.lock=0;
   this.jumpHeld=this.dashHeld=false;this.swingId=0;this.enemies.forEach(e=>e.struck=-1);
 }
 hurt(dir,fall=false){
   const p=this.p;
   if(this.ending||this.transition||(!fall&&(p.immune||p.dash)))return;
   this.hp--;this.emit("hurt",p);
   if(this.hp<=0){
     this.falls++;this.hp=5;this.emit("down",p);this.revive();this.hitstop=13;
   }else if(fall){
     this.falls++;this.revive();this.emit("return",this.p);this.hitstop=7;
   }else{
     p.immune=83;p.stagger=12;p.vx=dir*7.5;p.attack=0;p.ascend=false;this.launch(8.5);this.hitstop=4;
   }
 }
 launch(v){this.run({op:"launch2d",speed:v});this.p.vy=v;this.p.ground=false;this.p.coyote=0}
 damage(e,n,dir){
   e.hp=Math.max(0,e.hp-n);e.flash=9;e.struck=this.swingId;
   if(e.type!==4){e.x=clamp(e.x+dir*.32,e.l,e.r);e.dir=dir}
   this.emit("hit",e,{n});this.hitstop=n>1?4:2;
   if(e.hp===0){
     e.dead=true;this.emit("poof",e,{big:e.type===4});this.kills++;
     if(e.type===4){this.victory=true;this.shots=[];this.hitstop=13;this.emit("crown",e)}
   }
 }
 collect(it){
    it.alive=false;this.collected.add(it.id);
    if(it.type==="shard")this.coins++;
    if(it.type==="flower"){this.flowers|=1<<it.idx;this.hp=Math.min(5,this.hp+1)}
    if(it.type==="pot")this.hp=Math.min(5,this.hp+1);
    this.emit(it.type,it)
 }
 cast(e,angle,v){
   this.shots.push({x:e.x,y:e.y+(e.type===4?1.5:1),vx:Math.cos(angle)*v,vy:Math.sin(angle)*v,age:0});
   this.emit("shoot",e)
 }
 king(){
   const e=this.boss,p=this.p;
   if(!e||e.dead)return;
   e.flash=Math.max(0,e.flash-1);e.age++;e.phase++;
   const fierce=e.hp<=12;
   if(e.mode==="rest"){
     if(e.age>(fierce?48:65)){
       e.mode=e.round%3===2?"cast":"warn";e.round++;e.age=0;
       e.target=clamp(p.x,107.6,128.7);e.from=e.x;
       this.emit("warn",e);
     }
   }else if(e.mode==="warn"&&e.age>=37){e.mode="leap";e.age=0}
   else if(e.mode==="leap"){
     let t=clamp(e.age/52,0,1);e.x=lerp(e.from,e.target,t);e.y=4+5.9*4*t*(1-t);
     if(t>=1){
       e.age=0;e.mode="rest";this.emit("land",e);
       for(let s of [-1,1])this.shots.push({x:e.x,y:4.41,vx:6.25*s,vy:0,age:0,wave:true});
     }
   }else if(e.mode==="cast"){
      if(e.age===30||fierce&&e.age===52){
        for(let i=-2;i<=2;i++)this.cast(e,Math.atan2(p.y-e.y-.5,p.x-e.x)+.31*i,5.8);
      }
      if(e.age>=71){e.mode="rest";e.age=0}
   }
 }
 enemy(e){
   if(e.dead||e.type===4)return;
   const p=this.p; e.phase++;if(e.flash>0){e.flash--;return}
   const near=Math.abs(p.x-e.x)<10;
   if(e.type===2){
      e.x=e.home+Math.sin(e.phase*.034)*1.97;e.y=e.base+Math.sin(e.phase*.068)*.84;
   }else{
      const v=e.type===1?1.71:e.type===0?1.03:.67;
      e.x+=e.dir*v/60;
      if(e.x<=e.l||e.x>=e.r)e.dir*=-1;
      e.x=clamp(e.x,e.l,e.r);
      e.y=e.base+Math.max(0,Math.sin(e.phase*(e.type===1?.082:.055)))*(e.type===1?1.14:.31);
   }
   if(e.type===3&&near&&--e.cool<=0){
     this.cast(e,Math.atan2(p.y-e.y,p.x-e.x),4.9);e.cool=132
   }
 }
 step(key={}){
   if(this.end)return;
   this.frame++;
   if(this.transition>0){
     if(--this.transition===0){this.level++;this.check=-1;this.hp=5;this.collected.clear();this.begin();this.emit("stage",this.p)}
     return;
   }
   if(this.ending){if(--this.ending===0){this.end=true;this.emit("win",this.p)}return}
   let p=this.p;
   if(key.jump&&!this.jumpHeld)p.buffer=8;
   this.jumpHeld=!!key.jump;
   const tapDash=key.dash&&!this.dashHeld;
   if(this.hitstop){this.hitstop--;return}
   this.dashHeld=!!key.dash;
   this.ticks++;
   for(const k of ["attack","dash","cool","immune","stagger","chain","bounce"])p[k]=Math.max(0,p[k]-1);
   let dir=(key.right?1:0)-(key.left?1:0);
   if(!p.stagger){
     if(dir&&!p.dash&&p.attack<8)p.face=dir;
     if(tapDash&&!p.cool){
       p.dash=10;p.cool=46;p.immune=Math.max(16,p.immune);p.attack=0;p.face=dir||p.face;
       p.ascend=false;this.emit("dash",p);
     }
     if(key.attack&&!p.attack&&!p.dash){
       p.swing=p.chain?(p.swing+1)%3:0;p.chain=40;p.attack=p.swing===2?26:19;this.swingId++;
       this.emit("slash",p,{dir:p.face,swing:p.swing});
     }
   }
   if(p.ground){p.coyote=6;p.air=1;p.ascend=false}else p.coyote=Math.max(0,p.coyote-1);
   let jump=false;
   if(p.buffer&&!p.stagger&&!p.dash){
     if(p.coyote||p.air>0){
        const double=!p.coyote;
        if(p.ground)jump=true;else this.launch(double?13.99:15.4);
        if(double)p.air--;
        p.coyote=0;p.buffer=0;p.ascend=true;this.emit(double?"double":"jump",p)
     }else p.buffer--;
   }
   if(!key.jump&&p.ascend&&p.vy>5&&!p.bounce){this.launch(p.vy*.48);p.ascend=false}
   if(!p.stagger)p.vx=lerp(p.vx,dir*8.3,p.ground?.37:.26);
   if(Math.abs(p.vx)<.07)p.vx=0;
   if(p.dash)this.launch(.65);
   const old=p.y, grounded=p.ground;
   this.run({op:"step",move:[p.dash?p.face:clamp(p.vx/8.3,-1,1),0],sprint:!!p.dash,jump});
   const snap=this.run({op:"state"}).snapshot;
   p.x=snap.at[0]-this.offset;p.y=snap.at[1];p.vy=snap.velocity[1];p.ground=snap.grounded;
   if(p.x<.55||p.x>this.map.length-.55)this.warp(clamp(p.x,.55,this.map.length-.55),p.y);
   if(p.y<-.5){this.hurt(0,true);return}
   if(!grounded&&p.ground&&old-p.y>.12)this.emit("foot",p);
   for(let [x,y] of this.map.springs)if(Math.abs(p.x-x)<.78&&p.y>=y-.04&&p.y<y+.45&&p.vy<=0){
     this.launch(22.8);p.bounce=20;p.air=1;p.ascend=false;p.dash=0;this.emit("spring",p)
   }
   for(let [x,r,y] of this.map.spikes)if(p.x>x-.22&&p.x<r+.22&&p.y<y+.58&&p.y>y-.15)this.hurt(-p.face);
   if(this.p!==p)return;
   for(let i=0;i<this.map.flags.length;i++){
      const [x,y]=this.map.flags[i];
      if(i>this.check&&p.x>=x-.3&&p.y>y-1.5){this.check=i;this.hp=5;this.emit("flag",{x,y})}
   }
   const inBlade=(x,y)=>{
     let dx=(x-p.x)*p.face;
     return p.attack>4&&dx>=-.97&&dx<(p.swing===2?4.1:3.15)&&Math.abs(y-p.y-1)<1.86
   };
   for(let it of this.items)if(it.alive){
      if(it.type==="pot"?inBlade(it.x,it.y):Math.abs(it.x-p.x)<.89&&Math.abs(it.y-p.y-1)<1.34)this.collect(it)
   }
   if(this.level===2&&p.x>106&&!this.boss&&!this.victory){
     this.boss={x:121,y:4,age:0,round:0,phase:0,hp:24,max:24,mode:"rest",type:4,flash:0};
     this.hp=5;this.emit("boss",this.boss)
   }
   if(this.boss&&!this.victory&&p.x<105.6)this.warp(105.62,p.y);
   this.king();
   for(const e of this.boss?[...this.enemies,this.boss]:this.enemies){
     if(e.dead||Math.abs(e.x-p.x)>24)continue;
     this.enemy(e);
     const big=e.type===4,dx=p.x-e.x,dy=p.y-e.y;
     const top=big?2.6:1.14;
     if(inBlade(e.x-(big?p.face*.98:0),e.y+top*.54)&&e.struck!==this.swingId){
        this.damage(e,p.swing===2?3:2,p.face)
     }else if(!e.flash&&Math.abs(dx)<(big?1.95:.98)&&dy<top&&dy>-1.8&&!p.dash){
       if(p.vy<0&&old>=e.y+top-.53){
         this.damage(e,2,p.face);this.launch(14.8);p.ascend=false;p.air=1;this.emit("double",p);
       }else this.hurt(dx>=0?1:-1)
     }
   }
   if(this.p!==p)return;
   this.shots=this.shots.filter(b=>{
      b.x+=b.vx/60;b.y+=b.vy/60;b.age++;
      if(!b.wave&&inBlade(b.x,b.y)){this.emit("parry",b);return false}
      if(Math.abs(p.x-b.x)<.73&&b.y>p.y-.1&&b.y<p.y+2.09){this.hurt(Math.sign(b.vx));return false}
      return b.age<194&&b.y>0
   });
   if(this.p!==p){this.shots=[];return}
   if(p.x>this.map.length-3&&p.y>=3.86&&(this.level<2||this.victory)){
      if(this.level===2){this.ending=95;this.emit("finish",p)}
      else{this.transition=69;this.emit("gate",p)}
   }
 }
 state(){
   const p=this.p;return {...this.save(),at:[p.x,p.y],vy:p.vy,ground:p.ground,air:p.air,health:this.hp,frame:this.frame,cleared:this.end,boss:this.boss?.hp??null,gateOpen:this.level<2||this.victory};
 }
}

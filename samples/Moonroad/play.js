const $=id=>document.getElementById(id);
const heartPic=[" rr  rr ","rhhrrhhr","rwhhhhhr","rhhhhhhr"," rhhhhr ","  rhhr  ","   rr   "];
const nums=["75557","26227","71747","71717","55711","74717","74757","71111","75757","75717"];
function hud(){
 const c=$("status").getContext("2d"),{sprite,box,oval,dot,line}=pens(c);
 function icon(id,on=true){
    const d=$(id).querySelector("canvas").getContext("2d"),{box,line,poly,oval}=pens(d);
    d.clearRect(0,0,16,16);
    const gold=dyes.g,w=dyes.w;
    if(id==="sound"){
       box(2,6,4,5,w);poly([[3,8],[8,3],[8,14]],w);box(7,3,1,11,w);
       if(on){box(9,6,1,5,gold);box(11,4,1,2,gold);box(12,6,1,5,gold);box(11,11,1,2,gold)}
       else{line(9,6,14,11,dyes.h);line(14,6,9,11,dyes.h)}
    }
    if(id==="pause"){for(let x of [4,9]){box(x,3,3,10,w);box(x,11,3,2,gold)}}
    if(id==="left"||id==="right"){
       const L=id==="left";
       for(let j=-5;j<=5;j++)box(L?3+abs(j):6-abs(j),8+j,7,1,w)
    }
    if(id==="jump"){
       for(let j=-5;j<=5;j++){box(8+j,2+abs(j),1,4,w);box(8+j,8+abs(j),1,2,dyes.a)}
    }
    if(id==="dash"){
       for(let k of [1,7])for(let i=-5;i<=5;i++)box(k+5-abs(i),8+i,3,1,dyes.a)
    }
    if(id==="attack"){
       poly([[1,8],[2,4],[5,2],[10,1],[14,3],[15,7],[9,13]],w);
       for(let i=0;i<=4;i++)line(9,13,8+R(cos(3.76+.38*i)*6),12+R(sin(3.76+.38*i)*8),i%2?gold:"#fb7372");
       box(8,12,3,3,gold);box(9,13,1,1,w)
    }
 }
 for(let id of ["sound","pause","left","right","jump","attack","dash"])icon(id);
 function plate(x,y,w,h){
    for(let [q,color] of [[0,dyes.o],[1,"#f7b976"],[2,"#2b1c45"]]){
      box(x+q,y+q+2,w-q*2,h-q*2-4,color);
      box(x+q+2,y+q,w-q*2-4,h-q*2,color)
    }
 }
 let last="",zone="",fraction=-1;
 function paint(g){
   const key=[g.hp,g.level,g.flowers,g.coins,g.p.cool].join();
   if(last!==key){
     last=key;c.clearRect(0,0,121,45);
     plate(11,1,95,23);plate(24,22,77,17);
     plate(0,0,30,31);box(3,3,24,24,"#84609c");oval(15,15,11,11,"#cc8593");
     sprite(4,19,robe.slice(0,9),dyes);sprite(5,4,head,dyes);sprite(1,5,flowerPic,dyes);
     for(let i=0;i<5;i++){
        c.save();c.translate(33+i*14.2,5);c.scale(1.5,1.45);
        sprite(0,0,heartPic,i<g.hp?{...dyes,r:"#d93658",h:"#ff5c6e"}:{h:"#554062",r:"#95647e"});c.restore()
     }
     box(33,17,69,4,dyes.o);const n=R(67*(46-g.p.cool)/46);
     box(34,18,n,2,dyes.c);box(34,18,n,1,dyes.a);
     for(let i=1;i<4;i++)box(33+17*i,18,1,2,dyes.o);
     sprite(30,25,["   y   ","  ygg  "," ygwwg "," ygwgg "," ygggg "," ygggg ","  ggr  ","   r   "],dyes);
     const count=String(g.coins).padStart(3,"0");
     for(let i=0;i<count.length;i++)for(let j=0;j<5;j++){
       let bits=Number(nums[+count[i]][j]);
       for(let k=0;k<3;k++)if(bits&(4>>k))box(38+i*7+k*2,25+j*2,2,2,dyes.w);
     }
     box(60,25,1,9,"#b48783");
     for(let j=0;j<3;j++)sprite(64+j*11,25,flowerPic,g.flowers&(1<<(g.level*3+j))?dyes:
        {o:"#201536",r:"#876585",h:"#61476d",g:"#a57798",y:"#f5bcab"});
     $("dash").classList.toggle("cool",g.p.cool>0)
   }
   const fight=g.boss&&!g.victory,target=fight?"왕관 슬라임":"<b>0"+(g.level+1)+"</b>　"+g.map.name;
   if(zone!==target){$("zone").innerHTML=zone=target;$("meter").classList.toggle("danger",!!fight)}
   const percent=R(1000*(fight?g.boss.hp/g.boss.max:clamp((g.p.x-4)/(g.map.length-7),0,1)));
   if(fraction!==percent){fraction=percent;$("bar").style.width=percent/10+"%"}
 }
 return {paint,icon}
}
function play(run){
 const storage="haeon.moonroad.1";
 // A sandboxed Narae address has an opaque origin. Its fragment can carry a
 // checkpoint without cookies, a backend or broader origin permissions.
 const fields=["index","check","flowers","coins","kills","falls","ticks"];
 function encode(record){
   if(!record)return "";
   const bits=[0,0,0,0];
   for(let id of record.collected)if(id>=0&&id<96)bits[F(id/24)]|=1<<(id%24);
   return "#m1."+[...fields.map(k=>record[k]+1),...bits].map(x=>x.toString(36)).join(".")
 }
 function decode(hash){
   if(!/^#m1(?:\.[a-z0-9]{1,6}){11}$/.test(hash))return null;
   const v=hash.slice(4).split(".").map(s=>parseInt(s,36));
   const state={collected:[]};
   for(const [i,k] of fields.entries()){
     state[k]=v[i]-1;
     if(state[k]<(k==="check"?-1:0)||state[k]>[2,2,511,999,99999,99999,99999999][i])return null
   }
   if(state.check>=maps[state.index].flags.length)return null;
   for(let i=0;i<96;i++)if(v[7+F(i/24)]&(1<<(i%24)))state.collected.push(i);
   return state
 }
 function read(k){
   if(k===".run"&&location.hash.startsWith("#m1."))return decode(location.hash);
   try{return JSON.parse(localStorage.getItem(storage+k))}catch{return null}
 }
 function write(k,v){
   let stored=false;
   try{localStorage.setItem(storage+k,JSON.stringify(v));stored=true}catch{}
   if(k===".run"&&(!stored||location.hash.startsWith("#m1."))){
      const hash=encode(v);
      try{
         if(location.hash!==hash)history.replaceState(null,"",hash||"#");
         stored=location.hash===hash
      }catch{}
   }
   return stored
 }
 let muted=read(".mute")===true,paused=false,active=false,notice=0,confirm=false;
 const g=newRoad(run,read(".run")),view=gallery($("field")),info=hud(),audio=score();
 const keys=new Set(),touches=new Map(),edge=new Set();
 const mapping={KeyA:"left",ArrowLeft:"left",KeyD:"right",ArrowRight:"right",KeyW:"jump",ArrowUp:"jump",Space:"jump",KeyZ:"jump",KeyJ:"attack",KeyX:"attack",KeyK:"dash",KeyC:"dash",ShiftLeft:"dash",ShiftRight:"dash"};
 const mobile=navigator.maxTouchPoints>0||matchMedia("(pointer:coarse)").matches;
 document.body.classList.toggle("mobile",mobile);
 const save=()=>write(".run",g.end?null:g.save());
 const clock=t=>String(F(t/3600)).padStart(2,"0")+"분 "+String(F(t/60)%60).padStart(2,"0")+"초";
 const flowers=()=>g.flowers.toString(2).split("1").length-1;
 function toast(text,t=102){
   $("toast").textContent=text;notice=t;$("toast").style.opacity=1
 }
 function clear(){
   keys.clear();touches.clear();edge.clear();
   for(let b of document.querySelectorAll(".held"))b.classList.remove("held")
 }
 function button(id,cb){$(id).onclick=e=>{e.currentTarget.blur();cb()}}
 function sound(){
   muted=!muted;write(".mute",muted);info.icon("sound",!muted);audio.set(!muted);
   if(!muted)audio.effect("shard");
   $("sound").setAttribute("aria-pressed",String(!muted))
 }
 if(muted){audio.set(false);info.icon("sound",false)}
 button("sound",sound);
 function menu(show){
    paused=show;clear();confirm=false;
    $("veil").hidden=!show;$("reset").textContent=g.end?"한 번 더 달리기":"새로 시작";
    audio.mute(show&&!g.end);
    if(!show){audio.open();return}
    const count=flowers();
    $("sub").textContent=g.end?(count===9?"달빛꽃 아홉 송이 · 완전 정복":"왕관 슬라임 격파 · 완주!"):"0"+(g.level+1)+"　"+g.map.name+"　·　잠시 멈춤";
    $("report").textContent="꽃 "+count+" / 9　 빛 조각 "+g.coins+"　 처치 "+g.kills+"　 "+clock(g.ticks);
    $("guide").innerHTML=(g.end?(count===9?"모든 꽃이 피어났습니다.":"다음에는 숨은 꽃 아홉 송이를 찾아보세요."):(mobile?"◀ ▶ 이동　↑ 두 번 점프　부채로 공격　» 대시":"← → 이동　Space 2단 점프　X 부채　C 대시")+"<br>적을 밟거나 부채로 쳐서 물리치세요.<br>등불은 체력을 채우고 진행 지점을 저장해요.");
    $("resume").hidden=g.end;$("retry").hidden=g.end||!!g.ending;
    $("toolbar").inert=show;
    save()
 }
 function resume(){if(!g.end){$("toolbar").inert=false;menu(false)}}
 function pause(){if(!g.end){if(paused)resume();else menu(true)}}
 function start(){
   if(active)return;
   active=true;audio.mute(false);audio.open();$("hint").style.opacity=0;
   if(mobile)$("toast").style.opacity=0;
 }
 function reset(fresh){
    if(fresh)g.load(null);else{g.hp=5;g.falls++;g.revive();g.ending=0;g.transition=0;g.hitstop=0}
    g.events.length=0;view.reset();resume();start();save();
    toast(fresh?"꽃등 나루":"다시 출발!",72)
 }
 button("pause",pause);button("resume",resume);
 button("retry",()=>{if(!g.end)reset(false)});
 button("reset",()=>{
   if(!g.end&&!confirm){confirm=true;$("reset").textContent="기록을 지우고 시작할까요?";return}
   reset(true)
 });
 addEventListener("keydown",e=>{
   if(e.ctrlKey||e.metaKey||e.altKey)return;
   if(e.code==="Escape"||e.code==="KeyP"){if(!e.repeat)pause();return}
   if(e.code==="KeyM"&&!paused){if(!e.repeat)sound();return}
   if(paused||!mapping[e.code])return;
   if(e.target instanceof HTMLButtonElement&&e.code==="Space")return;
   e.preventDefault();
   if(!e.repeat){keys.add(e.code);edge.add(mapping[e.code]);start()}
 });
 addEventListener("keyup",e=>keys.delete(e.code));
 function sync(){
    const held=new Set(touches.values());
    for(let b of document.querySelectorAll(".pad button"))b.classList.toggle("held",held.has(b.id))
 }
 for(let b of document.querySelectorAll(".pad button")){
    b.onpointerdown=e=>{
       e.preventDefault();if(paused)return;
       start();b.setPointerCapture(e.pointerId);touches.set(e.pointerId,b.id);edge.add(b.id);sync()
    };
    b.onpointermove=e=>{
       if(!touches.has(e.pointerId)||!["left","right"].includes(b.id))return;
       const other=document.elementFromPoint(e.clientX,e.clientY)?.id;
       if(other==="left"||other==="right"){touches.set(e.pointerId,other);sync()}
    };
    b.onpointerup=b.onpointercancel=b.onlostpointercapture=e=>{touches.delete(e.pointerId);sync()}
 }
 addEventListener("contextmenu",e=>e.preventDefault());
 function suspend(){
    if(!paused&&active&&!g.end)menu(true);
    clear();audio.mute(true)
 }
 addEventListener("blur",suspend);
 addEventListener("pagehide",()=>{if(active)save()});
 document.addEventListener("visibilitychange",()=>{if(document.hidden)suspend()});
 function input(){
   let r={};for(let code of keys)r[mapping[code]]=true;
   for(let b of touches.values())r[b]=true;
   for(let b of edge)r[b]=true;edge.clear();return r
 }
 function tick(){
   if(paused)return;
   if(active)g.step(input());
   if(notice>0&&--notice===0)$("toast").style.opacity=0;
   for(const e of g.events){
      view.event(e);audio.effect(e.kind);
      switch(e.kind){
        case "flag":toast(save()?(location.hash.startsWith("#m1.")?"등불 저장　·　이 주소로 이어하기":"등불을 밝혔습니다　·　저장 완료"):"등불을 밝혔습니다");break;
        case "flower":toast("달빛꽃　"+flowers()+" / 9");save();break;
        case "stage":toast(g.map.name);save();break;
        case "return":case "down":toast(g.check>=0?"등불에서 다시 출발!":"다시 도전!",75);break;
        case "boss":toast("왕관 슬라임이 나타났다!");break;
        case "crown":toast("왕관 슬라임 격파!　→",165);break;
        case "win":menu(true);break;
      }
   }
   g.events.length=0;view.update(g);
 }
 let last=performance.now(),acc=0;
 function draw(t){
   acc+=clamp(t-last,0,100);last=t;
   const dt=1000/60;
   let dirty=false;
   while(acc>=dt){tick();acc-=dt;dirty=true}
   if(dirty&&!paused){view.paint(g);info.paint(g);if(active)audio.play(g)}
   requestAnimationFrame(draw);
 }
 view.update(g);view.paint(g);info.paint(g);$("load").hidden=true;
 if(mobile)toast("← → 이동　·　↑ 두 번 점프　·　부채 공격",3600);
 window.haeonMoon=Object.freeze({state:()=>({...g.state(),paused,active})});
 requestAnimationFrame(draw)
}

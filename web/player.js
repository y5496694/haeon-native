import {prepare} from "./core.js";
import {raceOverlay} from "./race.js";
import {graphics} from "./gl.js";
const $=s=>document.getElementById(s);
const canvas=$("world"),touch=matchMedia("(pointer:coarse)").matches||navigator.maxTouchPoints>0;
function fail(e){
    $("error").hidden=false;$("error").textContent=String(e.stack||e);
    console.error(e);
}
window.addEventListener("unhandledrejection",e=>fail(e.reason));
window.addEventListener("error",e=>fail(e.error||e.message));
const wholeFiles=new Map();
const transfer={requests:0,bytes:0,whole:0};
// Bound the initial burst of large model and texture downloads through the tunnel.
// Retry only reads, never race results or other state-changing requests.
const waiting=[];
let slots=4;
async function fetchAsset(path,opts){
    if(slots>0)slots--;
    else await new Promise(resolve=>waiting.push(resolve));
    try{
        for(let attempt=0;;attempt++){
            let resp;
            try{
                resp=await fetch(path,opts);
                if(resp.ok)return {status:resp.status,raw:new Uint8Array(await resp.arrayBuffer())};
            }catch(error){
                if(attempt>=2||error.name==="AbortError")throw error;
            }
            if(resp&&!resp.ok){
                await resp.body?.cancel();
                if(attempt>=2||!(resp.status===408||resp.status===429||resp.status>=500))
                    throw Error(path+" "+resp.status);
            }
            await new Promise(resolve=>setTimeout(resolve,250*2**attempt));
        }
    }finally{
        if(waiting.length)waiting.shift()();
        else slots++;
    }
}
async function bytes(path,start,len){
    if(wholeFiles.has(path)){
        const source=wholeFiles.get(path);
        return len?source.subarray(start,start+len):source;
    }
    if(window.localGame){
        const data=atob(window.localGame[path]);const bytes=new Uint8Array(data.length);
        for(let i=0;i<data.length;i++)bytes[i]=data.charCodeAt(i);
        if(len)wholeFiles.set(path,bytes);
        return len?bytes.subarray(start,start+len):bytes;
    }
    const opts=start===undefined?{}:{headers:{Range:"bytes="+start+"-"+(start+len-1)}};
    const {status,raw}=await fetchAsset(path,opts);
    if(len&&path.toLowerCase().endsWith(".hvg")){
        transfer.requests++;transfer.bytes+=raw.length;
        if(status===200){
            // Static hosts without byte ranges must download this file only once.
            wholeFiles.set(path,raw);transfer.whole++;
            return raw.subarray(start,start+len);
        }
        if(status!==206 || raw.length!==len)throw Error("Wrong geometry range");
    }
    return raw;
}
const mod=await window.Haeon(window.localGame?{wasmBinary:await bytes("haeon.wasm")}:{});
const {run,fill,game,files,init,geometry,settle}=await prepare(mod,bytes);
function sprites(){
    const screen=canvas.getContext("2d"),source=document.createElement("canvas"),ctx=source.getContext("2d");
    return {clear(){},error(){return 0},render(s){
        const [ptr,w,h]=s.flat;
        if(source.width!==w||source.height!==h){source.width=w;source.height=h;}
        const rgba=new Uint8ClampedArray(mod.HEAPU8.buffer,ptr,w*h*4);
        ctx.putImageData(new ImageData(rgba,w,h),0,0);
        const scale=Math.min(canvas.width/w,canvas.height/h);
        screen.imageSmoothingEnabled=false;
        screen.fillStyle="#0c1019";screen.fillRect(0,0,canvas.width,canvas.height);
        screen.drawImage(source,(canvas.width-w*scale)/2,(canvas.height-h*scale)/2,w*scale,h*scale);
    }};
}
if(game.circuit){
    $("title").textContent="HORIZON";$("label").textContent="N A R A E";
    $("subtitle").textContent="코스타 벨라 준비 중";
}
const gpu=game.plane?sprites():await graphics(canvas,mod,game,init,files);
const online=JSON.parse(new TextDecoder().decode(await bytes("room.json"))).players;
const preset=game.world.look||[0,0], hud=game.hud||{};
let look=[...preset],last=0,acc=0,playing=false,overlay=true,keys=new Set(),pressed=new Set(),axis=[0,0],drag=null,paused=false;
let audio,clips=new Map(),loops=new Map(),sounds=[],ws,ident,seq=0,lastSend=0,prev,packet,arrival=0,period=50;
document.title=game.title;
$("title").textContent=game.title.split("/")[0].trim().toUpperCase();
$("subtitle").textContent=game.title.split("/").slice(1).join(" / ").trim()||hud.location||hud.objective||"";
$("mode").textContent=online?"CO-OP   /   "+online:"SINGLE PLAYER";
$("instructions").textContent=touch?"왼쪽 이동  ·  오른쪽 시점 조절  ·  버튼으로 상호작용":"WASD 이동     ·     마우스 시점     ·     Space 점프     ·     E 사용";
if(game.gallery){
    $("instructions").textContent=touch?"오른쪽 시점 조절   ·   스캔   ·   Q 장비   ·   T 전원 팩":hud.help;
    document.querySelector('[data-key="KeyE"]').textContent="스캔";
}else if(game.plane){
    $("instructions").textContent=touch?"왼쪽 이동   ·   오른쪽 버튼으로 점프와 사용":hud.help;
}
$("label").textContent=hud.chapter||"HAEON    /    EXPLORER";
$("chapter").textContent=hud.location||hud.chapter||game.title;
const race=game.circuit?raceOverlay(game,$,touch):null;
if(touch)$("touch").style.display="block";
async function audioStart(){
    if(!window.AudioContext)return;
    audio=new AudioContext();await audio.resume();
    for(const [id,path] of Object.entries(game.assets)){
        if(path.endsWith(".wav"))clips.set(id,await audio.decodeAudioData(files.get(id).slice().buffer));
    }
}
function mix(events){
    sounds.push(...events);
    if(!audio)return;
    sounds=sounds.filter(([key,db,loop])=>{
        if(!clips.has(key))return true;
        if(loop&&loops.has(key))return false;
        const node=audio.createBufferSource(),gain=audio.createGain();
        node.buffer=clips.get(key);node.loop=loop;gain.gain.value=Math.min(1,10**(db/20));
        node.connect(gain).connect(audio.destination);node.start();
        if(loop){
            node.level=gain.gain;node.base=gain.gain.value;
            loops.set(key,node);
        }
        return false;
    });
}
function resize(){
    const maxPixels=game.quality==="low"?580000:game.quality==="high"?3000000:1500000;
    const resolution=Math.min(devicePixelRatio,Math.sqrt(maxPixels/(innerWidth*innerHeight)));
    canvas.width=Math.floor(innerWidth*resolution);canvas.height=Math.floor(innerHeight*resolution);
}
resize();
const view=()=>({aspect:canvas.width/canvas.height,height:canvas.height});
async function readyView(){
    if(Object.keys(game.virtualFiles||{}).length)await settle(view());
    render();
}
window.addEventListener("resize",()=>{resize();if(!playing)readyView().catch(fail)});
let stats;
function render(){
    const s=run({op:"draw",...view()});
    gpu.render(s);mix(s.sounds);
    if(race){
        race.update(s);
        const a=s.state;
        for(const [key,node] of loops){
            let gain=node.base*(s.won ? .075 : 1);
            if(key==="motor"){
                node.playbackRate.setTargetAtTime(Math.min(2.9,Math.max(.31,(a.rpm||950)/3000)),audio.currentTime,.026);
                gain*=.48+.52*Math.max(0,a.load||0);
            }else if(key==="air")gain*=Math.min(1,(a.speed||0)/172);
            else if(key==="skid")gain*=a.scrub||0;
            node.level.setTargetAtTime(gain,audio.currentTime,.033);
        }
    }
    if(s.stream.requests.length)fill(s.stream);
    if(s.geometry.ready===false)geometry(s.geometry).catch(fail);
    $("goal").textContent=s.won?(hud.ending||"완료")+(game.gallery?"   /   "+s.state.score+" PTS":""):s.objective;
    $("count").textContent=hud.counter?(s.state[hud.counter]||0)+"  /  "+hud.count:"";
    $("toast").textContent=s.message;
    $("hint").textContent=s.prompt;
    $("aim").hidden=hud.reticle===false||s.won||s.cinematic;
    stats={race:race?s.state:null,geometry:s.geometry,meshTransfer:{...transfer},frame:s.frame,draws:s.draw.length,eye:s.eye,stream:s.stream,players:packet?Object.keys(packet.players).length:0,zone:packet?.zone??null};
}
function resetInput(){keys.clear();pressed.clear();drag=null;axis=[0,0];$("stick").firstElementChild.style.transform=""}
function turn(x,y){
    if(game.plane||race)return;
    look[0]=Math.max(-89,Math.min(89,look[0]-y*.16));look[1]=(look[1]-x*.16)%360;
}
function grab(){
    if(!race&&!game.plane&&!touch&&document.pointerLockElement!==canvas)canvas.requestPointerLock?.()?.catch(()=>{});
}
canvas.onpointerdown=e=>{
    if(e.pointerType==="mouse"){if(game.gallery&&e.button===0)pressed.add("KeyE");grab();}
    else{canvas.setPointerCapture(e.pointerId);drag=e;}
};
canvas.onpointermove=e=>{
    if(document.pointerLockElement===canvas)turn(e.movementX,e.movementY);
    else if(drag&&drag.pointerId===e.pointerId){turn((e.clientX-drag.clientX)*1.8,(e.clientY-drag.clientY)*1.8);drag=e;}
};
canvas.onlostpointercapture=()=>{drag=null};
const stick=$("stick");
function steer(e){
    if(!stick.hasPointerCapture(e.pointerId))return;
    const b=stick.getBoundingClientRect(),dx=e.clientX-b.left-b.width*.5,dy=e.clientY-b.top-b.height*.5;
    const k=Math.max(38,Math.hypot(dx,dy));
    axis=[dx/k,-dy/k];stick.firstElementChild.style.transform="translate("+axis[0]*34+"px,"+(-axis[1]*34)+"px)";
}
stick.onpointerdown=e=>{stick.setPointerCapture(e.pointerId);steer(e);};
stick.onpointermove=steer;
stick.onlostpointercapture=()=>{axis=[0,0];stick.firstElementChild.style.transform=""};
for(const name of Object.keys(game.bindings||{})){
    const el=document.createElement("button");el.textContent=name;el.dataset.key="Key"+name;$("buttons").append(el);
}
for(const el of $("buttons").children){
    const code=el.dataset.key;
    el.onpointerdown=e=>{el.setPointerCapture(e.pointerId);keys.add(code);pressed.add(code)};
    el.onlostpointercapture=()=>keys.delete(code);
}
function toggle(){
    if(!playing)return;
    paused=!paused;resetInput();
    if(race&&audio)(paused?audio.suspend():audio.resume()).catch(console.warn);
    if(paused){document.exitPointerLock?.();$("menu").showModal();}
    else{$("menu").close();grab();}
}
window.onkeydown=e=>{
    if(!playing||e.repeat)return;
    if(race&&e.code.startsWith("Shift")){pressed.add("KeyN");return;}
    if(race&&e.code.startsWith("Arrow"))e.preventDefault();
    if(["F1","Space","F5","F9"].includes(e.code))e.preventDefault();
    if(e.code==="KeyP"){toggle();return}
    if(e.code==="F1"){overlay=!overlay;$("hud").hidden=!overlay;return}
    if(paused)return;
    if(!online&&e.code==="KeyR")$("reset").click();
    if(!online&&e.code==="F5")$("save").click();
    if(!online&&e.code==="F9")$("load").click();
    keys.add(e.code);pressed.add(e.code);
};
window.onkeyup=e=>keys.delete(e.code);
window.onblur=()=>{
    resetInput();
    if(race&&playing&&!paused&&!online)toggle();
};
$("pause").onclick=$("resume").onclick=toggle;
$("menu").oncancel=e=>{e.preventDefault();toggle()};
const saveKey="haeon:"+game.revision;
$("save").onclick=()=>{localStorage.setItem(saveKey,JSON.stringify(run({op:"state"}).snapshot));if(paused)toggle()};
async function restart(snapshot){
    if(online)return;
    for(const node of loops.values())node.stop();
    loops.clear();gpu.clear();resetInput();
    run(snapshot?{op:"restore",snapshot}:{op:"reset"});
    if(playing&&race)race.begin(run,false,!!snapshot);
    look=[...(snapshot?.look||preset)];
    if(paused)toggle();
    await fill();await readyView();
}
$("load").onclick=()=>{const state=localStorage.getItem(saveKey);if(state)restart(JSON.parse(state))};
$("reset").onclick=async()=>{
    await restart();
    if(race&&playing)pressed.add("KeyE");
};
if(online){
    $("heading").textContent="연결 중  ·  게임 진행 중";
    for(const k of ["save","load","reset"])$(k).hidden=true;
}
function controls(){
    const held=code=>keys.has(code)||pressed.has(code);
    const clamp=x=>Math.max(-1,Math.min(1,x));
    const move=[clamp(axis[0]+Number(keys.has("KeyD"))-Number(keys.has("KeyA"))),
                clamp(axis[1]+Number(keys.has("KeyW"))-Number(keys.has("KeyS")))];
    if(race){
        move[0]=clamp(axis[0]+Number(held("KeyD")||held("ArrowRight"))-Number(held("KeyA")||held("ArrowLeft")));
        move[1]=Number(held("KeyW")||held("ArrowUp"))-Number(held("KeyS")||held("ArrowDown"));
    }
    const drifting=race&&race.controller(move,pressed);
    const buttons=Object.keys(game.bindings||{}).filter(k=>pressed.has("Key"+k));
    const input={move,look,buttons,use:game.gallery||race?pressed.has("KeyE"):held("KeyE"),jump:held("Space")||!!drifting,sprint:keys.has("ShiftLeft")||Math.hypot(...axis)>.92};
    pressed.clear();return input;
}
async function unpackGrid(raw){
    const h=new DataView(raw);
    const end=12+h.getUint32(4,true),count=h.getUint16(8,true),flags=h.getUint16(10,true);
    if(h.getUint32(0)!==0x484e5032||end>=raw.byteLength||flags>1||count>512)throw Error("Invalid player block");
    const inflate=bytes=>new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate")));
    const [data,peers]=await Promise.all([inflate(raw.slice(12,end)).json(),
        flags?inflate(raw.slice(end)).arrayBuffer():raw.slice(end)]);
    if(peers.byteLength!==count*51)throw Error("Mismatched player count");
    const v=new DataView(peers);
    data.players={};
    for(let k=0;k<count;k++){
        const o=k*51;
        let id="";
        for(let n=0;n<12;n++)id+=v.getUint8(o+n).toString(16).padStart(2,"0");
        const f=n=>v.getFloat32(o+16+4*n,true);
        data.players[id]={ack:v.getUint32(o+12,true),at:[f(0),f(1),f(2)],look:[f(3),f(4)],
            velocity:[f(5),f(6),f(7)],grounded:!!v.getUint8(o+48),prompt:data.prompts[v.getUint16(o+49,true)]};
    }
    delete data.prompts;
    return data;
}
function connect(){
    const key="haeon.resume."+game.revision;
    let shard=new URLSearchParams(location.search).get("shard");
    const proto=["DecompressionStream" in window?"haeon.grid.v2":"haeon.delta.v1"];
    try {
        let token=sessionStorage.getItem(key);
        if(!token){
            token=Array.from(crypto.getRandomValues(new Uint8Array(32)),n=>n.toString(16).padStart(2,"0")).join("");
            sessionStorage.setItem(key,token);
        }
        proto.push("session."+token);
        shard??=sessionStorage.getItem(key+".shard");
    } catch {}
    const suffix=shard===null?"":"?shard="+encodeURIComponent(shard);
    ws=new WebSocket((location.protocol==="https:"?"wss://":"ws://")+location.host+"/room"+suffix,proto);
    let receiving=Promise.resolve();
    ws.onmessage=e=>{
        receiving=receiving.then(async()=>{
            if(typeof e.data==="string")return apply(JSON.parse(e.data));
            if(ws.protocol!=="haeon.grid.v2")throw Error("Unexpected binary snapshot");
            apply(await unpackGrid(await e.data.arrayBuffer()));
        }).catch(error=>{console.error(error);ws.close()});
    };
    function apply(msg){
        if(msg.id){
            if(msg.revision!==game.revision){ws.close();throw Error("Game revision mismatch")}
            ident=msg.id;period=1000/msg.hz;
            try {sessionStorage.setItem(key+".shard",String(msg.shard))}catch {}
            return;
        }
        if(!msg.players[ident])return;
        if(msg.zone!==undefined && packet?.zone!==msg.zone){
            packet=prev=null;
            try {sessionStorage.setItem(key+".shard",String(msg.zone))}catch {}
        }
        if(msg.base!==undefined){
            if(!packet||packet.world.frame!==msg.base){ws.close();throw Error("Missing previous snapshot")}
            const bodies={...packet.world.bodies};
            for(const id of msg.drop)delete bodies[id];
            for(const [id,changes] of Object.entries(msg.changed))bodies[id]={...bodies[id],...changes};
            msg.world={...packet.world,...msg.world,bodies};
            delete msg.changed;delete msg.drop;delete msg.base;
        }
        if(!packet)look=[...msg.players[ident].look];
        prev=packet;packet=msg;arrival=performance.now();
        $("online").textContent=(msg.zone===undefined?"ONLINE":"WORLD "+(msg.zone+1))+"   •   "+Object.keys(msg.players).length+" / "+online;
        mix(msg.sounds.map(a=>[a.asset,a.db,a.loop]));
    };
    ws.onclose=()=>{$("online").textContent="연결 종료 · 새로 고침으로 재접속";resetInput()};
}
function network(now){
    if(ws.readyState===1&&packet&&now-lastSend>=period-2){
        ws.send(JSON.stringify({...controls(),seq:++seq}));lastSend=now;
    }
    if(!packet)return;
    const t=Math.max(0,Math.min(1,(now-arrival)/period));
    const players={};
    for(const [id,p] of Object.entries(packet.players)){
        const before=prev?.players[id]?.at;
        const at=before&&Math.hypot(...p.at.map((x,j)=>x-before[j]))<5?p.at.map((x,j)=>before[j]+t*(x-before[j])):p.at;
        players[id]={...p,at};
    }
    run({op:"replica",id:ident,packet:{...packet,players,sounds:[]}});
    run({op:"look",look});
}
function loop(now){
    acc+=Math.min(.12,(now-last)/1000);last=now;
    if(online)network(now);
    else if(!paused&&acc>=1/60){
        const frames=Math.floor(acc*60);acc-=frames/60;
        const input=controls();
        if(race)input.move=input.move.map(v=>Math.round(v*1000)*.001);
        // Recovery is an edge event, even when a slow display batches several ticks.
        let advanced;
        if(race&&input.use&&frames>1){
            run({op:"step",...input,frames:1});
            advanced=run({op:"step",...input,buttons:[],use:false,frames:frames-1});
        }else advanced=run({op:"step",...input,frames});
        if(race)race.record(input,Math.min(frames,advanced-(stats?.frame??0)));
    }else if(paused)acc=0;
    render();requestAnimationFrame(loop);
}
$("play").onclick=()=>{
    if(playing)return;
    if(race){
        race.begin(run,pressed.has("KeyG"),false);
        if(!pressed.has("KeyG"))pressed.add("KeyE");
    }
    playing=true;$("intro").hidden=true;$("hud").hidden=false;
    grab();audioStart().catch(console.warn);
    if(online)connect();
    last=performance.now();requestAnimationFrame(loop);
};
await readyView();
$("play").disabled=false;if(race)race.demo.onclick=()=>{pressed.add("KeyG");$("play").click();};
$("play").textContent=race?"레이스 시작":online?"함께 플레이":"플레이";
window.haeon={
    stats:()=>({...stats,glError:gpu.error()}),
    execute:async ops=>{
        if(online||playing)throw Error("Run browser automation on a local, idle single-player export");
        const results=[];
        for(const op of ops){
            if(op.op==="reset"||op.op==="restore"){await restart(op.snapshot);continue}
            if(op.op==="geometry"&&op.wait!==false)results.push(await settle(view()));
            else results.push(run(op));
            await fill();
        }
        await readyView();return results;
    }
};

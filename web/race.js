// Heads-up instruments share the solver's lap times and course samples.
export function raceOverlay(game,$,touch){
    const c=game.circuit, $body=document.body;
    $body.classList.add("circuit");
    if(touch)$body.classList.add("paddles");
    const tag=(id,element,parent,content="")=>{
        const node=document.createElement(element);node.id=id;
        node.textContent=content;parent.append(node);return node;
    };
    const nodes=$("buttons");
    nodes.replaceChildren();
    for(const [key,label] of [["KeyE","복귀"],["Space","SLIDE"],["KeyS","브레이크"],["KeyW","가속"]]){
        const b=tag("pedal"+key,"button",nodes,label);b.dataset.key=key;
    }
    const d=tag("dials","canvas",$("hud"));
    const g=d.getContext("2d");
    const title=$("title");
    title.textContent="MAREA";
    $("label").textContent="01     /     SOLO TIME ATTACK";
    $("subtitle").textContent="COSTA VELA";
    const recordId="haeon:race:"+game.revision;
    let personal=0;
    try{personal=Number(localStorage.getItem(recordId))||0}catch{}
    const format=t=>{
        const ms=Math.floor(t*1000/60);
        return t?Math.floor(ms/60000)+":"+String(Math.floor(ms/1000)%60).padStart(2,"0")+"."+String(ms%1000).padStart(3,"0"):"–:––.–––";
    };
    const info=tag("trackInfo","div",$("subtitle").parentElement,"VENTO GT     /     1.90 KM     /     "+c.laps+" LAPS");
    $("play").before(info);
    $("mode").textContent=personal?"PB   "+format(personal):"CIRCUIT SERIES    /    01";
    $("instructions").textContent=touch?"가로 화면 권장   ·   왼쪽 조향   ·   오른쪽 가속과 감속":"WASD 또는 방향키   주행       SPACE   슬라이드       C   시점       E   복귀       R   재시작";
    const demo=tag("demonstrate","button",$("play").parentElement,"시범 주행");
    const line=tag("raceGuide","div",$("intro"),"");
    const map=tag("courseMap","canvas",line);
    map.width=440;map.height=440;
    const coords=c.path.map(v=>[v[0],v[2]]),lengths=[0];
    const xs=coords.map(a=>a[0]),zs=coords.map(a=>a[1]);
    const x0=Math.min(...xs),x1=Math.max(...xs),z0=Math.min(...zs),z1=Math.max(...zs);
    const norm=Math.max(x1-x0,z1-z0);
    for(let i=0;i<coords.length;i++){
        const [a,b]=coords[i], [x,y]=coords[(i+1)%coords.length];
        lengths.push(lengths[i]+Math.hypot(x-a,y-b));
    }
    const mint="#76ffdc",lime="#e5fc59",snow="#fff",dark="#0c1824",coral="#ff6541";
    function drawMap(ctx,x,y,r,state){
        const pts=coords.map(([a,b])=>[x+(a-(x0+x1)/2)*r/norm,y+(b-(z0+z1)/2)*r/norm]);
        const loc=state?.progress||0;
        let index=0;
        while(index+1<pts.length&&lengths[index+1]<loc)++index;
        ctx.save();ctx.lineJoin="round";ctx.lineCap="round";
        function lap(stroke,width,end){
            ctx.beginPath();ctx.moveTo(...pts[0]);
            for(let i=1;i<end;i++)ctx.lineTo(...pts[i]);
            if(end===pts.length)ctx.closePath();
            ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke();
        }
        lap("#08131dba",r*.049,pts.length);lap("#fff",r*.024,pts.length);
        if(index)lap(mint,r*.027,index+1);
        ctx.translate(...pts[index]);ctx.rotate(state?.heading||0);
        ctx.beginPath();ctx.moveTo(0,-r*.077);ctx.lineTo(-r*.051,r*.054);ctx.lineTo(0,r*.032);ctx.lineTo(r*.051,r*.054);ctx.closePath();
        ctx.strokeStyle=dark;ctx.lineWidth=r*.017;ctx.stroke();ctx.fillStyle=lime;ctx.fill();ctx.restore();
    }
    drawMap(map.getContext("2d"),220,220,360);
    let lastSave=0;
    function update(s){
        const a=s.state;
        if(!a||!a.phase)return;
        if(a.best&&!a.demo&&a.best!==lastSave){
            lastSave=a.best;
            if(!personal||personal>a.best){personal=a.best;try{localStorage.setItem(recordId,String(personal))}catch{}}
        }
        const dpi=Math.min(devicePixelRatio,2);
        const size=Math.max(0.48,Math.min(innerWidth/1100,innerHeight/760));
        const W=innerWidth/size,H=innerHeight/size;
        if(d.width!==Math.round(innerWidth*dpi)||d.height!==Math.round(innerHeight*dpi)){
            d.width=Math.round(innerWidth*dpi);d.height=Math.round(innerHeight*dpi);
        }
        g.setTransform(dpi*size,0,0,dpi*size,0,0);
        g.clearRect(0,0,W,H);
        const mid=W/2;
        function label(text,x,y,px,ink=snow,align="left",italic=false){
            g.save();g.font=(italic?"italic ":"")+"800 "+px+"px Arial, sans-serif";
            g.textAlign=align;g.fillStyle=ink;
            g.shadowBlur=5;g.shadowColor="#000a";g.shadowOffsetY=2;
            g.fillText(text,x,y);g.restore();
        }
        function rect(x,y,w,h,ink){g.fillStyle=ink;g.fillRect(x,y,w,h);}
        const end=s.won;
        $body.classList.toggle("finished",end);
        $("playAgain").hidden=!end;
        if(end){
            const haze=g.createLinearGradient(0,0,W*.62,0);
            haze.addColorStop(0,"#071017ef");haze.addColorStop(1,"#07101700");rect(0,0,W,H,haze);
            label(a.demo?"DEMO    /    COSTA VELA":"COSTA VELA    /    TIME ATTACK",60,H*.21,19,mint);
            label("FINISH",52,H*.36,96,snow,"left",true);
            label("TOTAL    "+format(a.elapsed),58,H*.45,33);
            for(let i=1;i<=Math.min(c.laps,6);i++){
                let t=a["lap"+i];
                label("0"+i+"     "+format(t)+(t===a.best?"    BEST":""),62,H*.51+i*37,22,t===a.best?lime:snow);
            }
            return;
        }
        const haze=g.createLinearGradient(0,0,0,H);
        haze.addColorStop(0,"#0314239c");haze.addColorStop(.27,"#06101c00");
        haze.addColorStop(.66,"#06101c00");haze.addColorStop(1,"#00071384");rect(0,0,W,H,haze);
        rect(39,30,5,81,mint);
        label("L A P",59,46,15,mint);
        label(String(a.lap).padStart(2,"0"),56,99,56,snow,"left",true);
        label("/  "+String(c.laps).padStart(2,"0"),137,95,24,snow,"left",true);
        label("COSTA VELA",58,131,14);
        const right=W-50;
        label(format(a.current),right,62,37,snow,"right",true);
        label("BEST    "+format(personal&& !a.demo?personal:a.best),right,94,18,mint,"right");
        label("TOTAL   "+format(a.elapsed),right,120,15,snow,"right");
        rect(mid-165,40,330,5,dark);rect(mid-165,40,330*(a.progress||0)/a.length,5,mint);
        for(let j=1;j<3;++j)rect(mid-166+j*110,37,2,11,snow);
        label(a.auto?(touch?"D E M O   /   G 로 운전":"D E M O   /   G  TO DRIVE"):"S E C T O R     0"+(a.sector+1),mid,76,15,snow,"center");
        const lift=touch?Math.min(H*.31,(H>W?166:118)/size):0;
        const radius=touch?81:110,x=W-54-radius,y=H-radius-35-lift;
        drawMap(g,touch?132:150,H-145-lift,touch?131:171,a);
        g.save();g.translate(x,y);g.scale(radius/110,radius/110);
        for(let j=0;j<46;j++){
            g.save();g.rotate((-214+5.65*j)*Math.PI/180);
            rect(j%5===0?91:99,-2,j%5===0?19:11,4,j*185<a.rpm?(j>=38?coral:mint):"#c5d1d466");
            g.restore();
        }
        label(String(a.speed||0),0,13,73,snow,"center",true);
        label("K M / H",0,43,14,snow,"center");
        g.save();g.transform(1,0,-.19,1,12,0);rect(-20,58,40,37,lime);g.restore();
        label(a.gear<0?"R":a.gear,0,86,27,dark,"center",true);g.restore();
        if(a.phase==="count"||a.phase==="running"&&s.frame-a.start<49){
            label(a.phase==="count"?Math.ceil(a.count/50):"GO",mid,H*.365,105,lime,"center",true);
        }else if(a.phase==="ready")label(touch?"가속을 누르세요":"W   /   START",mid,H*.28,30,mint,"center");
        else if(a.wrong)label("WRONG WAY    /    E",mid,161,29,lime,"center",true);
        else if(s.frame-a.lapFrame<148)label("LAP    "+format(a.last),mid,159,32,mint,"center",true);
        else if(s.frame-a.splitFrame<88)label("SPLIT    "+format(a.split),mid,159,28,mint,"center",true);
        if(a.speed>a.guide+6)label("BRAKE    "+a.guide,mid,202,22,lime,"center",true);
    }
    // Poll once per simulation batch. Trigger values are analogue.
    let previous=0;
    function controller(move,pressed){
        const pad=Array.from(navigator.getGamepads?.()||[]).find(p=>p?.mapping==="standard");
        if(!pad){previous=0;return false;}
        const held=n=>pad.buttons[n]?.pressed;
        const stick=pad.axes[0]||0;
        const input=Math.sign(stick)*Math.min(1,Math.max(0,(Math.abs(stick)-.13)/.87));
        const gas=(pad.buttons[7]?.value||0)-(pad.buttons[6]?.value||0);
        if(Math.abs(input)>Math.abs(move[0]))move[0]=input;
        if(Math.abs(gas)>.05&&!move[1])move[1]=gas;
        let mask=0;
        for(const [button,code] of [[1,"KeyE"],[3,"KeyC"],[2,"KeyG"]]){
            if(held(button)){
                mask|=1<<button;
                if(!(previous&1<<button))pressed.add(code);
            }
        }
        previous=mask;
        return !!held(0);
    }
    const again=tag("playAgain","button",$("hud"),"다시 달리기    ↗");
    again.hidden=true;again.onclick=()=>$("reset").click();
    return {update,demo,controller};
}

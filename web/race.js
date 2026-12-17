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
    for(const [key,label] of [["KeyE","복귀"],["Space","드리프트"],["KeyS","브레이크"],["KeyW","가속"]]){
        const b=tag("pedal"+key,"button",nodes,label);b.dataset.key=key;
    }
    const d=tag("dials","canvas",$("hud"));
    const g=d.getContext("2d");
    const title=$("title");
    title.textContent="HORIZON";
    title.setAttribute("aria-label","나래 호라이즌");
    $("intro").querySelector("header").lastChild.textContent=" HAEON";
    document.title="나래 호라이즌  /  COSTA VELA";
    $("label").textContent="N A R A E";
    $("subtitle").textContent="COSTA VELA";
    let recordId="haeon:race:"+game.revision;
    let personal=0;
    try{personal=Number(localStorage.getItem(recordId))||0}catch{}
    const format=t=>{
        const ms=Math.floor(t*1000/60);
        return t?Math.floor(ms/60000)+":"+String(Math.floor(ms/1000)%60).padStart(2,"0")+"."+String(ms%1000).padStart(3,"0"):"–:––.–––";
    };
    const info=tag("trackInfo","div",$("subtitle").parentElement,"VENTO GT     /     1.90 KM     /     "+c.laps+" LAPS");
    $("play").before(info);
    $("mode").textContent=personal?"PB   "+format(personal):"CIRCUIT SERIES    /    01";
    $("instructions").textContent=touch?"가로 화면 권장   ·   왼쪽 조향   ·   오른쪽 가속과 감속":"WASD 또는 방향키   주행       SPACE   드리프트       N   니트로       C   시점       E   복귀       R   재시작";
    const demo=tag("demonstrate","button",$("play").parentElement,"시범 주행");

    // The website and the standalone file share the same event recorder.
    const article=title.parentElement;
    const form=tag("driverForm","form",article);
    $("play").before(form);
    const driver=tag("driverName","input",form);
    driver.placeholder="드라이버 이름";driver.maxLength=16;driver.autocomplete="off";
    driver.setAttribute("aria-label","드라이버 이름");
    const sign=tag("signIn","button",form,"이름 로그인");
    const notice=tag("driverStatus","div",article);
    $("play").before(notice);
    const ranking=tag("ranking","button",article,"랭킹  /  고스트");
    const board=tag("board","dialog",$body);
    const top=tag("boardTop","div",board);
    tag("boardTitle","strong",top,"COSTA VELA   /   랭킹");
    tag("closeBoard","button",top,"닫기").onclick=()=>board.close();
    const subtitle=tag("boardHint","p",board);
    const rows=tag("raceRows","div",board);
    const vs=tag("rivalName","button",article);
    vs.hidden=true;
    const home=tag("returnHome","button",$("hud"),"메인 메뉴");
    home.hidden=true;home.onclick=()=>location.reload();
    const feedback=tag("rankResult","div",$("hud"));
    const menuHome=tag("raceHome","button",$("menu"),"메인 메뉴");
    menuHome.onclick=()=>location.reload();
    const nickname="haeon.horizon.name";
    try{driver.value=localStorage.getItem(nickname)||""}catch{}
    let identity=null,challenger=null,server=false,neon=false;
    let raceNo=0,ticket=null,rowsIn=[],eligible=false,sent=false;
    const ask=async(path,body)=>{
        const resp=await fetch("./api/"+path,body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body),credentials:"omit"}:{cache:"no-store",credentials:"omit"});
        if(!resp.headers.get("content-type")?.includes("json"))throw Error("기록 서버에 연결할 수 없습니다.");
        const r=await resp.json();
        if(!resp.ok||r.ok===false)throw Error(r.error||"서버 연결을 확인하세요.");
        return r;
    };
    const ready=(async()=>{
        if(!window.localGame){
            try{
                const meta=await ask("status");
                server=meta.racing&&meta.revision===game.revision;neon=server&&meta.neon;
            }catch{}
        }
        notice.textContent=server?(neon?"네온 슈터 연동  ·  이름, 완주 기록, 승수와 클리어 수 공개":"이름으로 로그인하면 완주 기록이 공개됩니다."):"오프라인 연습  ·  기록은 이 브라우저에 저장됩니다.";
        if(neon)sign.textContent="이름 로그인";
        if(!server)ranking.hidden=true;
    })();
    form.onsubmit=async e=>{
        e.preventDefault();
        await ready;
        if(identity){
            identity=null;driver.disabled=false;driver.focus();
            sign.textContent="이름 로그인";
            notice.textContent="새 드라이버 이름을 입력하세요.";
            return;
        }
        const name=driver.value.normalize("NFKC").trim();
        if(!/^[가-힣ㄱ-ㅎㅏ-ㅣa-zA-Z0-9_]{1,16}$/.test(name)){
            notice.textContent="한글, 영문, 숫자, _ 로 1~16자를 입력하세요.";return;
        }
        sign.disabled=true;
        notice.textContent="프로필 확인 중…";
        try{
            identity=server?await ask("login",{name}):{name};
            driver.value=identity.name;driver.disabled=true;
            recordId="haeon:race:"+game.revision+":"+identity.name.toLowerCase();
            personal=0;
            try{personal=Number(localStorage.getItem(recordId))||0}catch{}
            try{localStorage.setItem(nickname,identity.name)}catch{}
            sign.textContent="이름 변경";
            notice.textContent=neon?"NEON   /   "+identity.neon.wins+"승    ·    "+identity.neon.clears+"회 클리어    /    랭킹전 준비 완료":name+" 님  ·  "+(server?"랭킹전 준비 완료":"로컬 연습");
            if(neon){
                const a=tag("neonSite","a",notice,"네온 슈터 ↗");
                a.href="../neon-shooter/";a.target="_blank";a.rel="noopener";
            }
        }catch(err){notice.textContent=err.message}
        sign.disabled=false;
    };
    function showRival(){
        vs.hidden=!challenger;
        if(challenger)vs.textContent="VS   "+challenger.name+"    /    "+format(challenger.elapsed)+"    ×";
    }
    vs.onclick=()=>{challenger=null;showRival()};
    function row(item,pos){
        const el=tag("ghost-"+item.id,"button",rows);
        tag("pos"+pos,"span",el,pos);
        const pilot=tag("pilot"+pos,"b",el,item.name);
        if(item.wins!=null)tag("neon"+pos,"small",pilot,"NEON   "+item.wins+"승  ·  "+item.clears+" 클리어");
        tag("time"+pos,"span",el,format(item.elapsed));
        tag("duel"+pos,"b",el,"대결 ↗");
        el.onclick=async()=>{
            el.disabled=true;
            try{
                const trace=await ask("ghost/"+item.id);
                if(!Array.isArray(trace.samples))throw Error("고스트 데이터가 없습니다.");
                challenger=trace;showRival();board.close();
            }catch(e){subtitle.textContent=e.message}
            el.disabled=false;
        };
    }
    ranking.onclick=async()=>{
        await ready;
        rows.replaceChildren();board.showModal();
        subtitle.textContent="기록 불러오는 중…";
        try{
            const data=await ask("ranking");
            subtitle.textContent="3랩 합산 기록  ·  상대를 선택한 뒤 레이스를 시작하세요.";
            row({id:"pace",name:"HORIZON GT",elapsed:data.pace},"기준");
            data.ranking.forEach((item,i)=>row(item,String(i+1).padStart(2,"0")));
            if(!data.ranking.length)tag("firstClear","p",rows,"아직 등록된 기록이 없습니다. 첫 완주에 도전하세요.");
        }catch(e){subtitle.textContent=e.message;}
    };
    function begin(run,demoRun,restored){
        const seq=++raceNo;
        rowsIn=[];ticket=null;sent=false;feedback.textContent="";
        eligible=!!(identity?.session&&!demoRun&&!restored);
        if(challenger&&!demoRun)run({op:"rival",samples:challenger.samples});
        if(eligible)ticket=ask("start",{session:identity.session}).catch(()=>{
            if(raceNo===seq)eligible=false;
            return null;
        });
    }
    function append(n,x,y,b){
        const tail=rowsIn.at(-1);
        if(tail&&!(b&2)&&tail[1]===x&&tail[2]===y&&tail[3]===b)tail[0]+=n;
        else rowsIn.push([n,x,y,b]);
    }
    function record(a,count){
        const [x,y]=a.move.map(k=>Math.round(k*1000));
        a.move=[x*.001,y*.001];
        if(a.buttons.includes("G"))eligible=false;
        if(!eligible||sent||count<1)return;
        const flags=(a.buttons.includes("N")?2:0)|(a.use?4:0),drift=a.jump?1:0;
        if(flags){append(1,x,y,flags|drift);count--}
        if(count)append(count,x,y,drift);
    }
    async function finish(s){
        if(sent)return;
        sent=true;
        const seq=raceNo,session=identity?.session,inputs=rowsIn,challenge=challenger;
        const versus=challenge&&!s.state.demo?(s.state.elapsed<challenge.elapsed?"고스트 승리   /   ":s.state.elapsed===challenge.elapsed?"동점   /   ":"고스트 패배   /   "):"";
        if(!eligible||s.state.demo||s.frame>36000){
            feedback.textContent=versus+(s.state.demo?"시범 주행":"연습 기록  ·  랭킹 제외");
            return;
        }
        feedback.textContent=versus+"서버가 완주 기록을 검증 중입니다…";
        try{
            const t=await ticket;
            if(!t)throw Error("랭킹 서버 연결 실패");
            const result=await ask("finish",{session,ticket:t.ticket,inputs});
            if(seq===raceNo)feedback.textContent=versus+"전체 "+result.rank+"위    /    최고 "+format(result.personal);
        }catch(e){if(seq===raceNo)feedback.textContent=versus+e.message;}
    }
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
        home.hidden=!end;feedback.hidden=!end;
        if(end)finish(s);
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
        if(challenger&&!a.demo&&a.phase==="running")label("VS  "+challenger.name+"     "+(a.gap>=0?"+":"")+Math.round(a.gap||0)+" M",mid,111,18,mint,"center");
        const boost=Number(a.boost||0);
        const by=touch?H-(H>W?160:91)/size:H-69;
        if(boost){
            const streak=g.createLinearGradient(0,0,W,0);
            streak.addColorStop(0,"#17e8ff5a");streak.addColorStop(.2,"#00ffff00");streak.addColorStop(.8,"#00ffff00");streak.addColorStop(1,"#17e8ff5a");
            rect(0,0,W,H,streak);
        }
        const bx=mid;
        label(boost?"BOOST":a.drifting?"DRIFT":"NITRO   "+(a.nitro||0)+" / 3",bx,by-19,20,boost||a.drifting?lime:snow,"center",true);
        rect(bx-103,by-7,206,7,"#101925ca");
        rect(bx-103,by-7,206*(boost?boost/132:(a.charge||0)),7,mint);
        for(let j=0;j<3;j++)rect(bx-103+70*j,by+7,65,9,a.nitro>j?lime:"#d2e5ee48");
        const nitro=document.querySelector('[data-key="KeyN"]');
        if(nitro){nitro.textContent="니트로 "+(a.nitro||0);nitro.classList.toggle("charged",!!a.nitro);}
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
        for(const [button,code] of [[1,"KeyE"],[3,"KeyC"],[2,"KeyG"],[5,"KeyN"]]){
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
    return {update,demo,controller,record,begin};
}

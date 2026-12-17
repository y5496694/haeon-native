function gallery(canvas){
 const c=canvas.getContext("2d",{alpha:false}),{box,line,poly,dot,oval,sprite}=pens(c);
 let scroll=0,rise=0,scene=-1,level,art,trees,textures,wiggle=0,particles=[],echoes=[],time=0,w=480,h=270,baseline=251;
 function resize(){
   const ratio=innerWidth/innerHeight;
   h=R(clamp(ratio<1.14?310/ratio:270,270,714));
   w=R(h*ratio);
   if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;c.imageSmoothingEnabled=false}
 }
 const X=x=>R(x*16-scroll),Y=y=>R(baseline-16*y+rise);
 function event(e){
    const kind=e.kind;
    if(["hurt","down","land","crown","hit"].includes(kind))wiggle=kind==="hit"?2.1:4;
    const amount={jump:6,double:15,dash:11,slash:6,hit:13,hurt:17,poof:22,spring:17,flower:30,shard:7,flag:20,pot:13,foot:4,crown:68,land:28,finish:72,parry:9}[kind]||0;
    const colors=["#fff0a7","#ffaf60","#fffad8"];
    if(kind==="hit"||kind==="poof"||kind==="parry")colors.push("#61fcef","#f980bb");
    if(["dash","double","spring","slash"].includes(kind))colors.splice(0,3,"#56eaec","#aafffa","#fff8cd");
    if(kind==="hurt"||kind==="down")colors.splice(0,3,"#ff6564","#ffad8a","#ffe8c2");
    for(let j=0;j<amount;j++){
       const a=TAU*j/Math.max(amount,1),v=(.3+Math.random()*1.45)*(kind==="crown"||kind==="finish"?2.9:1.21);
       particles.push({x:e.x*16,y:e.y*16+(kind==="hit"||kind==="poof"||kind==="dash"?14:1),dx:cos(a)*v,dy:sin(a)*v+.64,t:0,max:11+Math.random()*(amount>25?41:18),color:colors[j%colors.length],line:j%3===0})
    }
    if(kind==="double"||kind==="spring"||kind==="dash")particles.push({x:e.x*16,y:e.y*16,t:0,max:16,ring:true})
 }
 function update(g){
   resize();time++;
   const p=g.p;
   let focus=clamp(p.x*16-w*.365+clamp(p.vx*3,-18,22),0,g.map.length*16-w);
   if(g.boss&&!g.victory)focus=clamp(p.x*16-w*.5+(g.boss.x-p.x)*2.6,Math.min(104*16,g.map.length*16-w),g.map.length*16-w);
   const high=Math.max(0,p.y-7.4)*9;
   if(scene!==g.level){
     scene=g.level;level=g.level;art=sceneAtlas(level);
     textures=Array.from({length:9},(_,i)=>rockArt(i,level,i===8));
     trees=[cherryArt(level,183),cherryArt(level,683),cherryArt(level,441)];
     scroll=focus;rise=high;particles=[];echoes=[]
   }
   if(abs(scroll-focus)>w*.88)scroll=focus;
   scroll=lerp(scroll,focus,.108);
   rise=lerp(rise,high,.109);
   baseline=Math.max(254,h*.672+Math.min(22,Math.max(0,(h-320)*.09)));
   wiggle*=.72;
   particles=particles.filter(pt=>{
      if(!pt.ring){pt.x+=pt.dx;pt.y+=pt.dy;pt.dy-=.080;pt.dx*=.947}
      return ++pt.t<pt.max
   });
   if(p.dash>0&&time%2===0)echoes.push({x:p.x,y:p.y,p:{...p},t:time});
   echoes=echoes.filter(e=>time-e.t<10);
 }
 function weeds(x,y,i){
    const seed=randomStream(117+i*593);let P=seasons[level];
    for(let j=0;j<11;j++){
       let a=x+F(seed()*16),h=1+F(seed()*5),k=F(seed()*10);
       line(a,y-1,a+sin(i+time*.056)*2,y-h,["#497865","#65b664","#239590"][level]);
       if(k<3)dot(a,y-h,["#d9ec79","#e4ef86","#89ffd1"][level]);
       if(k===1){
          let Y=y-h-2;
          box(a-1,Y,4,1,j%2?"#ff7a90":"#ffeca5");box(a,Y-1,2,3,j%2?"#ff8587":"#ffe7bc");dot(a,Y,"#ffffa1")
       }
    }
 }
 function platform(g,left,right,top,wood=false){
    const y=Y(top),a=X(left),b=X(right);
    if(b<-32||a>w+32)return;
    if(wood){
      for(let j=left;j<right;j++)c.drawImage(textures[8],X(j),y-1);
      for(let x of [a+1,b-5]){box(x,y-5,4,12,"#63284c");box(x,y-5,4,2,"#ffc262");box(x-1,y-6,6,1,"#512348")}
      line(a+3,y+7,a+14,y+14,"#301635",2);line(b-4,y+7,b-16,y+14,"#301635",2);
      if(left%2===0)lantern(c,a+14,y+21,time);
      return
    }
    for(let j=left;j<right;j++){
       let x=X(j);
       if(x<-18||x>w)continue;
       for(let k=1;y+k*16<h;k++)c.drawImage(textures[4+(j*43+k*13+F(j*k*.7))%4],x,y+k*16);
       c.drawImage(textures[(j*97+F(j*.43))%4],x,y);
       weeds(x,y,j);
       const seed=randomStream(j*27+123);
       if(j%3===0||j===left||j===right-1){
         for(let m=0;m<3;m++){
           const len=F(seed()*26+11),base=x+seed()*14;
           for(let l=0;l<len;l+=2){
             let k=base+sin(l*.33+time*.035)*1.2;
             box(k,y+l+4,1,3,"#28565b");
             box(k+(l%4?-2:0),y+l+4,3,2,l<9?"#76aa58":"#428267");
             if(m===2&&l%6===0)dot(k+1,y+l+3,"#ffba75")
           }
         }
       }
    }
    if(left!==0){
      box(a-1,y+3,2,h-y,"#201733");box(a,y+3,1,12,"#a95767");box(a-2,y,5,4,"#a1bc68")
    }
    box(b-1,y+3,2,h-y,"#17132f");box(b-3,y,4,4,"#83ad6f")
 }
 function decor(g){
   const x0=F(-scroll*.75),base=R(baseline-64+rise*.74);
   for(let i=0;i<6;i++){
     let x=x0+i*480-67;
     if(x>w+98||x<-328)continue;
     c.save();c.translate(x,base-215);
     if(i%2){c.translate(227,0);c.scale(-1,1)}
     c.drawImage(trees[i%3],-84,-78);c.restore();
     for(let j=0;j<3;j++){
        let d=x+(i%2?80-j*21:124+19*j),Y=base-103-(j*36)%57+R(sin(i+tide(i)+j)*2);
        box(d,Y-53,1,54,"#4c2748");lantern(c,d,Y,time+j)
     }
   }
   function tide(i){return time*.033+i*.42}
   for(let [a,b,top] of g.map.ground){
      if(b-a<7||X(a)>w+50||X(b)<-50)continue;
      const y=Y(top);
      for(let i=a+1;i<b;i++){
         let x=X(i);
         box(x,y-13,16,2,"#673550");box(x,y-12,16,1,"#a14d50");
         box(x,y-5,16,2,"#452541");box(x,y-5,16,1,"#ac5657");
         if((i-a)%2===1){
           box(x-2,y-18,5,19,"#492542");box(x-1,y-17,2,16,"#a14b49");
           box(x-3,y-18,7,2,"#ffb861");box(x-2,y-20,5,2,"#633048")
         }
      }
   }
   for(let [x,y] of g.map.flags){
     const a=X(x),b=Y(y);
     const active=g.map.flags[g.check]?.[0]>=x;
     box(a-2,b-46,4,46,"#311936");box(a-1,b-46,2,46,"#ba6048");box(a-4,b-47,9,3,"#ffb756");
     box(a-5,b-2,10,3,"#563752");
     for(let i=0;i<18;i++){
        const r=F(1.8*sin(i*.27-time*.093));
        box(a+2+i,b-41+r,1,13-(i>12?5-abs(15-i):0),active?"#20bbb8":"#bd2751");
        box(a+2+i,b-41+r,1,1,"#ffb34c");
        if(i>=5&&i<=11)box(a+2+i,b-37+r+abs(8-i),1,7-abs(8-i)*2,"#fff1ab");
     }
     if(active)glow(c,a,b-42,18,"#54dffa",.56);
   }
   const tx=X(g.map.length-2.4),ty=Y(g.map.ground.at(-1)[2]);
   if(tx<w+80){
     const open=g.level!==2||g.victory;
     for(let s of [-1,1]){
        const X=tx+s*19;
        box(X-4,ty-58,8,58,"#482040");box(X-2,ty-58,4,58,"#cc4345");box(X-2,ty-54,1,45,"#ff9355");
        for(let j of [8,41,52])box(X-5,ty-j,10,3,"#ffbc55");
        lantern(c,X+s*10,ty-38,time,open);
     }
     box(tx-33,ty-48,66,4,"#a9354b");
     poly([[-38,-66],[-31,-60],[-14,-63],[0,-72],[14,-63],[31,-60],[38,-66],[31,-53],[-31,-53]].map(([x,y])=>[x+tx,y+ty]),"#222042");
     box(tx-32,ty-57,65,2,"#4c5879");box(tx-29,ty-53,59,2,"#ffb669");
     if(open){
       glow(c,tx,ty-27,44,"#ffc769",.56);jewel(c,tx,ty-30+sin(.05*time)*3,time,true)
     }else{
       for(let j=-14;j<16;j+=5)box(tx+j,ty-51,2,51,"#4d3253")
     }
   }
 }
 function objects(g){
    for(let [a,r,y] of g.map.spikes){
       for(let i=a;i<r;i+=.5){
         const x=X(i),b=Y(y);
         poly([[x,b],[x+4,b-12],[x+8,b]],"#451736");poly([[x+1,b-1],[x+4,b-10],[x+6,b-1]],"#ff4e63");
         line(x+3,b-7,x+4,b-10,"#fff7c8")
       }
    }
    for(let [x,y] of g.map.springs){
       let a=X(x),b=Y(y);
       box(a-10,b-5,20,6,dyes.o);box(a-10,b-6,20,3,dyes.c);box(a-8,b-6,16,1,dyes.a);
       for(let j=0;j<2;j++){let q=b-11-j*5+sin(time*.12);line(a-4,q+2,a,q-1,dyes.a,2);line(a,q-1,a+4,q+2,dyes.a,2)}
       glow(c,a,b-9,17,"#32ffe0",.4)
    }
    for(let it of g.items){
       if(!it.alive)continue;
       const x=X(it.x),y=Y(it.y);
       if(x<-16||x>w+16)continue;
       if(it.type==="pot"){
          box(x-5,y-3,11,4,"#461d44");oval(x,y+5,7,6,"#682847");oval(x-1,y+4,5,5,"#d94b54");
          box(x-5,y-2,11,2,"#ffb561");box(x-6,y+3,13,1,"#ffbc6a");box(x,y+2,1,5,dyes.w);box(x-2,y+4,5,1,dyes.w)
       }else jewel(c,x,y+sin(time*.066+it.id*.7)*2,time+it.id*4,it.type==="flower")
    }
 }
 function aura(g){
    const p=g.p,x=X(p.x),y=Y(p.y)-15;
    if(p.attack<=1)return;
    const a=(p.swing===2?26:19)-p.attack,dir=p.swing===1?-1:1;
    const k=clamp(a/14,0,1),S=p.swing===2?1.27:1;
    c.save();c.translate(x,y);c.scale(p.face,1);c.globalAlpha=clamp(1-(a-8)/9,0,1);
    for(let i=0;i<55;i++){
      let u=i/55,A=dir*(k*3.14-1.8-1.87*(1-u)),r=(40+7*sin(u*3))*S;
      const X=cos(A)*r,Y=sin(A)*r*.69;
      let m=sin(Math.PI*u)*10*S;
      line(X,Y,X-cos(A)*m,Y-sin(A)*m*.67,p.swing===2?"#ffae44":dir===1?"#15ccd2":"#ed6998",2);
      line(X,Y,X-cos(A)*m*.38,Y-sin(A)*m*.27,"#fff8b3",2);
      if(i%6===0)dot(X*1.13,Y*1.17,"#f5ffff")
    }
    c.restore()
 }
 function paint(g){
   const p=g.p,hue=seasons[level];
   c.save();c.translate(R(sin(time*3)*wiggle),R(cos(time*2.55)*wiggle));
   art(c,w,h,baseline+rise*.35,scroll,time);
   decor(g);
   for(let pl of g.map.ground)platform(g,...pl);
   for(let pl of g.map.ledges)platform(g,...pl,true);
   objects(g);
   for(let e of g.enemies)if(!e.dead&&X(e.x)>-32&&X(e.x)<w+32)slimeArt(c,e,X(e.x),Y(e.y),time);
   const boss=g.boss;
   if(boss&&!boss.dead){
     if(boss.mode==="warn"||boss.mode==="leap"){
       let x=X(boss.target),y=Y(4);
       box(x-35,y-2,70,2,"#e23558");box(x-29,y-3,58,1,"#ffce7b");
       line(x-6,y-17,x,y-11,dyes.h,2);line(x,y-11,x+6,y-17,dyes.h,2);
       glow(c,x,y-2,34,"#ff3138",.42)
     }
     slimeArt(c,boss,X(boss.x),Y(boss.y),time)
   }
   for(let e of g.shots){
     let x=X(e.x),y=Y(e.y);
     glow(c,x,y,17,"#ff5384",.78);
     if(e.wave)poly([[x-8,y+5],[x,y-13],[x+8,y+5]],"#ff794b");
     oval(x,y,5,5,dyes.h);oval(x,y,3,3,dyes.y);dot(x,y,dyes.w)
   }
   if(p.ground)oval(X(p.x),Y(p.y),10,2,"#362645a1");
   for(let e of echoes)heroArt(c,X(e.x),Y(e.y),e.p,e.t,1);
   heroArt(c,X(p.x),Y(p.y),p,time);
   aura(g);
   if(h>339){
     const shade=c.createLinearGradient(0,h*.69,0,h);
     shade.addColorStop(0,"#17133400");shade.addColorStop(1,"#130f31ef");
     box(0,h*.69,w,h*.31,shade)
   }
   for(let j=0;j<58;j++){
      let x=F(((j*131.16+time*(.21+(j%3)*.1)-scroll*.68)%w+w)%w),y=R((j*29.9+time*.42)%h+sin(j+time*.031)*5);
      if(j%4===0){box(x,y,3,1,hue[11]);box(x,y+1,2,1,hue[10])}
      else if(j%3===0){dot(x,y,dyes.y);glow(c,x,y,4,"#ffd24a",.34)}
      else dot(x,y,hue[11])
   }
   for(let e of particles){
      let x=R(e.x-scroll),y=R(baseline+rise-e.y);
      c.globalAlpha=clamp(2-e.t*2/e.max,0,1);
      if(e.ring){let r=5+e.t*1.45;for(let i=0;i<54;i++)box(x+r*cos(i*.118),y+sin(i*.118)*r*.23,2,1,dyes.a)}
      else if(e.line)line(x,y,x-e.dx*2,y+e.dy*2,e.color,2);
      else box(x,y,2,2,e.color)
   }
   c.restore();
   if(g.transition||g.ending){
     let n=g.transition?clamp(1-g.transition/46,0,1):clamp(1-g.ending/31,0,1);
     box(0,0,w,h,"rgba(18,12,49,"+n+")")
   }
 }
 return {paint,update,event,reset(){scene=-1}}
}

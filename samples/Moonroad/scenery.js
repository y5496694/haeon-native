// Hand-built pixel scenery. Draw entirely on the 1:1 pixel grid.
const {floor:F,round:R,abs:abs,sin:sin,cos:cos}=Math;
function randomStream(seed){
 return ()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
}
function surface(w,h){let s=document.createElement("canvas");s.width=w;s.height=h;return s}
function pens(c){
 function box(x,y,w,h,col){
    c.fillStyle=col;c.fillRect(R(x),R(y),R(w),R(h))
 }
 function dot(x,y,col){box(x,y,1,1,col)}
 function oval(x,y,w,h,col){
    w=Math.max(1,R(w));h=Math.max(1,R(h));
    for(let j=-h;j<=h;j++){let a=Math.round(w*Math.sqrt(1-j*j/(h*h)));box(x-a,y+j,1+a*2,1,col)}
 }
 function line(x,y,x1,y1,col,s=1){
    const len=Math.max(1,Math.ceil(Math.max(abs(x1-x),abs(y1-y))));
    for(let i=0;i<=len;i++)box(lerp(x,x1,i/len),lerp(y,y1,i/len),s,s,col)
 }
 function poly(points,col){
    const py=points.map(q=>q[1]);
    for(let y=Math.ceil(Math.min(...py));y<=Math.max(...py);y++){
      let pts=[];
      for(let k=0;k<points.length;k++){
        let p=points[k],q=points[(k+1)%points.length];
        if((p[1]<=y&&q[1]>y)||(p[1]>y&&q[1]<=y))pts.push(R(lerp(p[0],q[0],(y-p[1])/(q[1]-p[1]))))
      }
      pts.sort((a,b)=>a-b);
      for(let i=1;i<pts.length;i+=2)box(pts[i-1],y,1+pts[i]-pts[i-1],1,col)
    }
 }
 function sprite(x,y,rows,pal,flip=false){
    for(let j=0;j<rows.length;j++)for(let i=0;i<rows[j].length;i++){
      let p=pal[rows[j][i]];if(p)dot(x+(flip?rows[j].length-1-i:i),y+j,p)
    }
 }
 return {box,dot,line,oval,poly,sprite}
}
function tint(a,b,t){
 const val=v=>parseInt(v.slice(1),16);
 const x=val(a),y=val(b);
 return "#"+[16,8,0].map(i=>R(lerp(x>>i&255,y>>i&255,clamp(t,0,1))).toString(16).padStart(2,"0")).join("")
}
const seasons=[
 ["#413978","#ad5a9b","#ff8a83","#ffd596","#fff7c1","#da7f91","#985888","#603c79","#432d65","#f56988","#fa93b4","#ffbfd2","#faeac4","#b94475","#762b66"],
 ["#23589a","#4d99c9","#92ded9","#fff3cb","#fffee0","#82baca","#557fa5","#375282","#263964","#4fbbac","#75d3ae","#b8f2bd","#fff7b8","#357f95","#354c79"],
 ["#131640","#2e3077","#7060ac","#ef8eac","#ffe5c5","#5b5491","#433c7b","#33285e","#242048","#bc467a","#ed6296","#ff9bbd","#ffd1b0","#823475","#54225c"]
];
function tower(c,x,y,scale,levels,shade,lit){
 const {box,poly,dot,line}=pens(c),dark=shade,mid=tint(shade,"#e87577",.32),warm=lit?"#ffbc73":tint(mid,"#feb783",.41);
 let X=q=>R(x+q*scale),Y=q=>R(y-q*scale);
 function bar(a,b,w,h,color){box(X(a),Y(b+h),Math.max(1,w*scale),Math.max(1,h*scale),color)}
 let floor=0;
 for(let l=0;l<levels;l++){
    const r=(levels-l)*2+10;
    bar(-r,floor,r*2+1,14,dark);bar(-r+2,floor+2,2*r-3,8,mid);
    for(let j=-r+3;j<r-2;j+=4){
      bar(j,floor+4,2,4,warm);bar(j,floor+6,2,.65,mid)
    }
    for(let a of [-1,1]){
      bar(a*(r+2),floor+1,1,4,dark);
      line(X(a*(r-4)),Y(floor+8),X(a*(r+4)),Y(floor+13),dark);
    }
    bar(-r-4,floor,2*r+9,2,dark);bar(-r-3,floor+3,2*r+7,1,dark);
    const e=r+8,b=floor+12;
    const pts=[[-e,b+5],[-e+3,b+1],[-e+8,b+1],[-5,b+6],[-2,b+9],[2,b+9],[6,b+6],[e-8,b+1],[e-3,b+1],[e,b+5],[e-2,b-1],[e-7,b-3],[-e+7,b-3],[-e+2,b-1]];
    poly(pts.map(([a,d])=>[X(a),Y(d)]),dark);
    for(let a of [-1,1]){
       line(X(a*(e-3)),Y(b+1),X(a*(e-9)),Y(b+1),mid);
       line(X(a*(e-8)),Y(b+1),X(3*a),Y(b+8),mid);
       dot(X(e*a),Y(b+5),warm);
    }
    bar(-e+8,b-3,2*e-15,1,warm);
    floor+=17;
 }
 bar(-.65,floor,1.4,17,dark);
 for(let b=4;b<14;b+=3)bar(-2,floor+b,5,1,dark);
 dot(x,Y(floor+18),warm)
}
function pine(c,x,y,h,col){
 const {box,poly}=pens(c);
 box(x-1,y-h,2,h,col);
 for(let i=0;i<4;i++){
   let up=y-h+h*.169*i,k=R(h*(.135+i*.037));
   poly([[x,up],[x-k*.61,up+k],[x-k,up+k*1.15],[x-2,up+k*1.22],[x+k+1,up+k*.92],[x+k*.4,up+k*.76]],col)
 }
}
function sceneAtlas(level){
 const pal=seasons[level],random=randomStream(14281+level*13);
 const wide=1270,high=410,base=315;
 function layer(f){
    const s=surface(wide,high),c=s.getContext("2d");
    f(c,pens(c));return s;
 }
 const cloud=layer((c,{box,oval})=>{
    for(let j=0;j<83;j++){
       let x=F(random()*wide),y=base-61-F(random()*153),w=F(20+random()*55);
       let bright=tint(pal[2],pal[4],.38+random()*.44);
       let col=tint(pal[1],pal[3],.15+random()*.45);
       for(let q=0;q<6;q++){
          let W=F(w*(.19+random()*.36)),Y=y+q*2,X=x+F(random()*w*.97);
          oval(X,Y,W,F(1+random()*3.45),col);
          box(X-W-7,Y+1,W*2+14,1,col);
          if(q>3)box(X-W-4,Y+2,2*W+3,1,bright);
       }
       box(x-w*.63,y+14,w*.58,1,bright);box(x-5,y+16,w*.38,1,bright)
    }
 });
 const far=layer((c,{box,poly})=>{
   for(let k=0;k<2;k++){
    const col=pal[5+k],light=tint(col,pal[3],.34);
    for(let j=-2;j<35;j++){
       let x=j*43+random()*27,H=(.37+random()*.62)*(k?77:108);
       if(x>192&&x<333)H*=.57;
       const y=base+1,side=[];
       for(let s of [-1,1]){
         let prev=0;
         for(let i=0;i<=36;i++){
            let v=i/36,d=Math.pow(v,.92)*(52+k*11)+sin(v*14)*6+random()*4;
            const u=R(x+s*d),Y=R(y-H+H*v);
            box(s<0?u:x,Y,d+2,y-Y,col);
            if(s===1&&i>2&&i<28)box(u-3,Y,2+random()*5,(d-prev)+2,light);
            prev=d
         }
       }
    }
   }
 });
 const ridge=layer((c,{box,line,oval,poly})=>{
    for(let [x,s] of [[-20,.9],[91,.69],[363,1.17],[537,.62],[681,1],[892,.81],[1120,1.14],[1239,.53]]){
      const y=base-F(23*s);
      let col=pal[7];
      for(let j=-74;j<=74;j++){
         let v=1-Math.abs(j)/74,h=R((14+v*22+random()*4)*s);
         box(x+j,base-h,1,h+1,col)
      }
      for(let j=0;j<54;j++){
         const a=R(x+random()*136-68);
         pine(c,a,base-9,9+F(random()*28*s),col)
      }
      if(x===363||x===1120||x===681){
         tower(c,x,y-9,s,4,col,true);
         tower(c,x-42,y-3,.51*s,2,col,true);
         tower(c,x+38,y-1,.63*s,2,col,true);
         for(let j=0;j<22;j++){
            let a=x-60+random()*116;
            box(a,base-random()*17-4,1+random()*3,1,pal[3])
         }
      }else tower(c,x,y-4,s,2,col,false)
    }
    for(let x=0;x<wide;x++){
       let f=11+7*cos((x-41)/180*TAU);
       box(x,base-f,1,3,pal[7]);
       if(x%14===0)box(x,base-f-2,2,f+2,pal[7]);
       if(x%5===0)box(x,base-f-3,1,4,pal[7]);
       if(x%28===0)box(x+2,base-f+1,2,2,pal[3])
    }
    for(let i=0;i<32;i++){
      const x=F(random()*wide);
      oval(x,base-1,F(random()*29+4),3,pal[8]);
      pine(c,x,base-1,5+F(random()*17),pal[8]);
    }
 });
 const grove=layer((c,{box,oval,line})=>{
    for(let k=0;k<15;k++){
       let x=R(k*96+random()*41-40);
       if(x>143&&x<389)continue;
       let h=R(15+random()*47);
       for(let j=0;j<15;j++){
         let X=R(x-35+random()*70);
         pine(c,X,base+20,23+random()*h,pal[8])
       }
       for(let j=0;j<45;j++)oval(x+random()*78-40,base-random()*16+9,5+random()*8,5+random()*13,pal[8])
    }
    for(let i=0;i<wide;i++){
       let y=base+16+13*sin(i*.092)+random()*6;
       box(i,y,1,95,pal[8])
    }
 });
 return function paint(c,W,H,Y,scroll,clock){
   const {box,oval,dot,line}=pens(c);
   const horizon=R(Y-87),top=horizon-base,span=Math.max(183,horizon);
   const sun=R(Math.min(W*.601,274)-scroll*.013),sy=R(horizon-Math.min(124,span*.59));
   const rad=level===2?34:29;
   for(let i=0;i<horizon;i+=2){
      let u=clamp((i-horizon+span)/span,0,.999)*3,j=F(u);
      box(0,i,W,2,tint(pal[j],pal[j+1],u-j));
   }
   for(let j=0;j<114;j++){
      const x=R(((37.72*j-scroll*.038)%W+W)%W),y=R(horizon-65-((j*73.751)%Math.max(120,horizon-58)));
      let alpha=.58+.42*sin(clock*.047+j);
      c.globalAlpha=alpha*(level===2?1:.58);
      if(j%6===0){box(x-1,y,3,1,pal[3]);box(x,y-1,1,3,pal[3])}
      dot(x,y,pal[4])
   }
   c.globalAlpha=1;
   let grad=c.createRadialGradient(sun,sy,rad*.6,sun,sy,rad*3.34);
   grad.addColorStop(0,pal[4]+"be");grad.addColorStop(.55,pal[3]+"35");grad.addColorStop(1,pal[3]+"00");
   box(0,0,W,horizon,grad);
   oval(sun,sy,rad+2,rad+2,pal[3]);oval(sun,sy,rad,rad,pal[4]);
   for(let j=0;j<9;j++)box(sun-27+j*3,sy+11+2*j,54-j*6,1,tint(pal[4],pal[3],.41));
   if(level===2){oval(sun-12,sy-7,rad-4,rad-4,pal[1]);oval(sun+16,sy+4,4,3,"#ffd3ad")}
   function draw(s,speed,offset=0,dy=0){
     let x=-F((scroll*speed+offset)%wide);
     if(x>0)x-=wide;
     c.drawImage(s,x,top+dy);
     if(wide+x<W)c.drawImage(s,wide+x,top+dy)
   }
   if(horizon>230){
      for(let j=1;j<=14;j++){
        let h=horizon-108,x=R(((j*63+sin(j+clock*.009)*13+scroll*.026)%W+W)%W);
        let y=R(((j*112.3+j*j*7.29-clock*(.12+.035*(j%4)))%h+h)%h);
        let n=j%4===1?2:1;
        glow(c,x,y,11*n,"#ff8854",.19);
        box(x-2*n,y-3*n,4*n,6*n,"#e76c66");box(x-n,y-4*n,2*n,8*n,"#ffaf69");
        box(x-n,y-n,2*n,3*n,"#fff8b1");dot(x,y+6*n,pal[4])
      }
   }
   c.globalAlpha=.72;draw(cloud,.075,Math.max(0,clock)*.042);
   c.globalAlpha=1;draw(far,.105);draw(ridge,.188);
   for(let y=0;y<H-horizon;y+=2)box(0,horizon+y,W,2,tint(pal[5],pal[8],y/83));
   for(let j=0;j<560;j++){
     const y=F(j*5.153%83),x=R((j*53.77+sin(y*2+clock*.039)*5-scroll*.19)%W);
     const light=abs(x-sun)<11+y*.48+sin(y+clock*.07)*13;
     box(x,horizon+y,light?3+sin(j)*2:6+4*sin(j),1,light?pal[4]:j%3===0?pal[6]:pal[7])
   }
   draw(grove,.39);
   if(level===1){
      for(let j=0;j<6;j++){
        const x=F(((343*j-scroll*.26+156)%1800+1800)%1800);
        if(x>W+48)continue;
        const rim=horizon-58-F(13*sin(j+1)),span=horizon-rim+6;
        for(let d=-40;d<=40;d++){
          const u=abs(d)/40,H=F((.94-u)*(22+7*sin(d*.62)+3*cos(d*3)));
          box(x+d,rim,1,Math.max(0,H),pal[7]);
          if(d%5===0)box(x+d,rim,1,H*.62,pal[6]);
        }
        for(let d=-29;d<32;d+=6)pine(c,x+d,rim+2,6+F(13*abs(sin(d*.71))),pal[7]);
        oval(x,rim,41,4,pal[7]);oval(x,rim-1,39,3,"#438297");
        box(x-37,rim-3,74,2,"#83c7b5");
        for(let q=-8;q<=8;q++){
           box(x+q,rim-1,1,span,abs(q)>5?"#70b9ce":q%3===0?"#e3fff2":"#a8e7e9");
           box(x+q,rim+((clock*(q%2?1.03:.88)+q*23+span*6)%(span-14)),1,9,"#fff9d8")
        }
        for(let k=-14;k<15;k+=3){
           const H=2+abs(4*cos(k+clock*.047));
           oval(x+k,horizon+4,5,H,"#a5dada");oval(x+k,horizon+3,4,H*.63,"#e5fff1")
        }
        for(let k=0;k<6;k++)box(x-12+8*sin(k*7+clock*.026),horizon+9+k*2,24,1,"#8fdadd")
      }
   }
 };
}
// Branch silhouettes, separate blossom clusters and hanging lanterns.
function cherryArt(level,seed){
 const s=surface(380,320),c=s.getContext("2d"),{poly,line,box,oval,dot}=pens(c),r=randomStream(seed);
 c.translate(84,78);
 const pal=seasons[level],bark="#331d41",bark2=level===2?"#452450":"#64324e";
 const points=[];
 function limb(x,y,a,len,w,n){
   let X=R(x+cos(a)*len),Y=R(y+sin(a)*len);
   let dx=-sin(a)*w,dy=cos(a)*w;
   poly([[x+dx,y+dy],[X+dx*.61,Y+dy*.61],[X-dx*.61,Y-dy*.61],[x-dx,y-dy]],bark);
   line(x+dx*.62,y+dy*.62,X+dx*.42,Y+dy*.42,bark2,Math.max(1,R(w*.23)));
   if(n>0){
      limb(X,Y,a+.1+r()*.71,len*.8,w*.66,n-1);
      limb(X,Y,a-.12-r()*.78,len*.81,w*.6,n-1);
   }else points.push([X,Y]);
   if(n<3)points.push([X,Y])
 }
 limb(87,221,-1.75,52,11,4);
 limb(80,183,-.84,51,6,3);
 limb(78,151,-2.74,33,4,3);
 for(let j=0;j<points.length;j++){
    const [x,y]=points[j];if(y>163)continue;
    let w=R(10+16*r());
    for(let i=0;i<18;i++){
       let X=x+(r()-.5)*w*1.75,Y=y+(r()-.5)*19;
       oval(X,Y,r()*7+3,r()*6+2,pal[14]);
       oval(X,Y-3,6,4,pal[13]);
    }
 }
 for(let j=0;j<points.length;j++){
    const [x,y]=points[j];if(y>152)continue;
    for(let k=0;k<17;k++){
       const X=R(x+r()*38-19),Y=R(y+r()*22-12);
       const fill=k>10?pal[10]:pal[9];
       oval(X,Y-7,3+r()*6,2+r()*4,fill);
       for(let i=0;i<8;i++){
          let a=R(X+r()*14-7),b=R(Y+r()*9-14);
          box(a,b,2+r()*2,1+r()*2,i<5?pal[11]:pal[10]);
          if(i%4===0)dot(a-1,b,pal[12])
       }
    }
    if(j%3===0)for(let i=0;i<9;i++)box(x+sin(i),y+i*2,1+r()*2,2,pal[9]);
 }
 return s
}

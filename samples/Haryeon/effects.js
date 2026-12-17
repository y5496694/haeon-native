// Deterministic, resolution-independent FX layers for the 60 Hz cinematic.
const W=1920,H=1080,X=W/2,Y=H/2,pi=Math.PI,tau=2*pi;
const {cos,sin,pow,min,max,exp,sqrt,abs}=Math;
const clamp=v=>min(1,max(0,v)),lerp=(a,b,t)=>a+(b-a)*t,frac=x=>x-Math.floor(x);
const ease=(a,b,v)=>{let t=clamp((v-a)/(b-a));return t*t*(3-2*t)};
const out=(a,b,v)=>1-pow(1-clamp((v-a)/(b-a)),4);
const pulse=(t,w)=>exp(-t*t/(w*w));
const canvas=document.getElementById("screen"),q=canvas.getContext('2d',{alpha:false,willReadFrequently:true});
let actor,sky,art,seed=7487;
const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
const stars=Array.from({length:520},()=>[rand(),rand(),rand(),rand(),rand()]);
const absGold="#ffdfa0",silk="#fff5d6",ice="#8efbff";
function group(x,y,r,sx,sy=sx){q.save();q.translate(x,y);q.rotate(r);q.scale(sx,sy)}
function alpha(a){q.globalAlpha=clamp(q.globalAlpha*a)}
function end(){q.restore()}
function over(a=1){q.save();q.globalCompositeOperation="lighter";alpha(a)}
function fill(color,amt=1){q.save();alpha(amt);q.fillStyle=color;q.fillRect(0,0,W,H);end()}
function grad(g,stops){for(let [k,c] of stops)g.addColorStop(k,c);return g}
function glow(x,y,r,tone,o=1,ry=r){
 if(o<.001||r<1||ry<.2)return;
 group(x,y,0,r,ry);alpha(o);
 const g=grad(q.createRadialGradient(0,0,0,0,0,1),[[0,tone],[.16,tone+'c2'],[.49,tone+'44'],[1,tone+'00']]);
 q.fillStyle=g;q.fillRect(-1,-1,2,2);end();
}
function path(p,c,w=0,close=true){
 q.beginPath();q.moveTo(p[0],p[1]);for(let i=2;i<p.length;i+=2)q.lineTo(p[i],p[i+1]);
 if(close)q.closePath();
 if(w){q.lineWidth=w;q.strokeStyle=c;q.stroke()}else{q.fillStyle=c;q.fill()}
}
function arc(x,y,r,c,w=1,a=0,b=tau){q.beginPath();q.arc(x,y,r,a,b);q.strokeStyle=c;q.lineWidth=w;q.stroke()}
function gem(x,y,u,v,c,w=0){path([x,y-v,x+u,y,x,y+v,x-u,y],c,w)}
function gleam(x,y,r,c="#ffffff",angle=0,k=.68){
 if(r<.5)return;
 group(x,y,angle,r*k,r);
 q.fillStyle=c;q.beginPath();q.moveTo(-1,0);
 q.bezierCurveTo(-.11,-.064,-.065,-.12,0,-1);
 q.bezierCurveTo(.065,-.12,.11,-.064,1,0);
 q.bezierCurveTo(.11,.064,.065,.12,0,1);
 q.bezierCurveTo(-.065,.12,-.11,.064,-1,0);q.fill();end()
}
function sun(x,y,r,c,spin=0){
 over();glow(x,y,r*3,c,.21);glow(x,y,r*1.44,c,.64);glow(x,y,r*.43,"#fff6da");
 glow(x,y,6*r,c,.54,r*.037);
 gleam(x,y,r*1.35,c,spin,1.46);gleam(x,y,r*.86,"#fffefa",spin+.78,1);
 gleam(x,y,r*.83,"#ffffff",spin,1.37);end()
}
// Thin gold leaf, enamel compass ticks and the tide-flower rosette
function astrolabe(x,y,r,t,o,wobble=0){
 group(x,y,.04*sin(t),r/440);alpha(o);
 const gold=grad(q.createLinearGradient(-333,-270,270,310),[[0,"#b97946"],[.18,"#fff7ae"],[.46,"#eaa660"],[.6,"#fffdec"],[.8,"#ffcd69"],[1,"#b36837"]]);
 for(let k=0;k<3;k++){
    group(0,0,(k==2?-.14:.11)*t+k*.392,1,1-wobble*(.32+.28*cos(k*2+t*1.7)));
    const R=[422,342,262][k];
    arc(0,0,R,gold,k==1?6:3);
    arc(0,0,R+9,gold,1.4);
    arc(0,0,R-15,"#98f5ffab",1);
    for(let j=0;j<8;j++){
       q.rotate(tau/8);
       arc(0,0,R+23,gold,2,.054,.731);
       if(k!==1){
           for(let m=1;m<15;m++){
            const a=m*tau/120,l=m%5===0?21:9;
            path([cos(a)*(R+4),sin(a)*(R+4),cos(a)*(R+l),sin(a)*(R+l)],gold,1.45,false)
           }
       }
       gem(R,0,k===0?48:26,k===0?17:12,"#1a4b70");
       gem(R,0,k===0?48:26,k===0?17:12,gold,3);
       gem(R,0,k===0?30:17,k===0?9:6,j%2?ice:silk);
       if(k===1){
          path([R-4,15,R-19,46,R-43,64,R-53,116,R-77,132,R-62,103,R-56,60,R-33,41],gold);
          path([R-4,-15,R-19,-46,R-43,-64,R-53,-116,R-77,-132,R-62,-103,R-56,-60,R-33,-41],gold);
       }
       if(k===2){
          for(let direction of [-1,1]){
            q.beginPath();q.moveTo(14,0);q.bezierCurveTo(82,28*direction,111,103*direction,245,0);q.bezierCurveTo(90,37*direction,75,1*direction,14,0);
            q.fillStyle="#41b0cc54";q.fill();q.strokeStyle=gold;q.lineWidth=2.5;q.stroke();
          }
       }
    }
    end();
 }
 end();
}
function sparks(t,n,amt=1,scale=1){
 over(amt);
 for(let j=0;j<n;j++){
   let [a,b,c,d,e]=stars[j],x=frac(a+.009*t*(d-.3))*W,y=frac(b-(.009+.041*c)*t)*H;
   let s=.5+.5*sin(1.76*t+e*17);
   const r=(.78+pow(c,6)*4.6)*(.31+.9*s)*scale;
   if(j%10===0){gleam(x,y,r*4,j%3?ice:silk,.15*e);glow(x,y,r*7,"#8bcfff",.53)}
   else{q.fillStyle=j%3?"#fff1bdba":"#87fcffb0";q.fillRect(x,y,r,r)}
 }
 end()
}
function petals(t,n,amp,front){
 q.save();alpha(amp);
 for(let j=0;j<n;j++){
   let [a,b,c,d,e]=stars[j+193];
   let x=(frac(a+.049*t*(.53+d))-.09)*2320;
   let y=1080*frac(b+.055*t*(.72+c)) +108*sin(a*8+t*1.5);
   if(front&&x>605&&x<1330&&y<653)continue;
   const r=(5+d*d*29)*(front?1.13:.47);
   group(x,y,a*30+t*(c+.6),r,r*(.18+.57*abs(sin(d*34+t*2))));
   q.beginPath();q.moveTo(-1,0);q.bezierCurveTo(-.56,-1.1,.43,-1,1,-.49);q.bezierCurveTo(.58,.51,-.29,.97,-1,0);
   q.fillStyle=grad(q.createLinearGradient(-1,.4,.5,-.7),[[0,"#9d174d"],[.43,"#f74556"],[1,"#ffc098"]]);q.fill();
   path([-1,0,.1,-.28,.98,-.46,-.45,.03],"#ffffff73");end()
 }
 end()
}
function rays(t,x,y,n,len,opacity,hue,base=0){
 group(x,y,t*.075,1);q.globalCompositeOperation="lighter";alpha(opacity);
 const g=grad(q.createLinearGradient(0,0,len,0),[[0,hue+'00'],[.22,hue+'77'],[1,hue+'00']]);
 for(let j=0;j<n;j++){
    let [a,b,c,d]=stars[j],z=.24+.76*d;
    group(0,0,tau*a,z,.4+.6*sin(c*6+t));let w=2+pow(b,4)*112;
    path([base,0,len,-w,len,w],g);end();
 }
 end()
}
function burst(t,x,y,amount,gold){
 if(t<0||t>1.9)return;
 over(amount*(1-ease(.14,1.9,t)));
 for(let j=0;j<168;j++){
   const [a,b,c,d]=stars[j+50],R=(.14+b*b)*1540*(1-exp(-t*(1+c*3)));
   group(x,y,a*tau,1);
   let w=.8+6*d*d,dx=(.15+c*.58)*R*exp(-4*t);
   path([R,0,R-dx,-w,R-dx-30,0,R-dx,w],j%3?gold:ice);
   if(!(j%7))gleam(R,0,w*4.4,silk,-t);
   end();
 }
 for(let j=0;j<3;j++){
    const r=1550*max(0,t-.082*j);
    if(r>5){arc(x,y,r,gold,4+j*4);arc(x,y,r+12,ice,1.3)}
 }
 end()
}
function backdrop(t,f,shade,zoom=1,tilt=0){
 // A moving horizon behind the true perspective character layer.
 let z=zoom+abs(tilt)*1.58;
 group(X,Y,tilt,z);
 q.drawImage(sky,-1030+33*sin(.35*t),-586+27*cos(.5*t),2060,1160);end();
 fill(grad(q.createLinearGradient(0,0,0,H),[[0,"#09082e"],[.53,"#0b2454"],[1,"#055893"]]),shade);
}
function borderLight(t){
 let g=grad(q.createRadialGradient(X,Y,325,X,Y,1160),[[0,'#06112700'],[.73,'#07113439'],[1,'#010625cc']]);
 fill(g);
 over();glow(288,-24,527,"#fdbb75",.27+.09*sin(t*2));end()
}
// Curving ribbons integrate the phase of the orbit along the tail.
function stream(t,x,y,r,a,start,endAngle,tilt,w,col,alpha0){
 group(x,y,tilt,1);alpha(alpha0);
 let pts=[],back=[],tx,ty;
 for(let i=0;i<=80;i++){
   let p=i/80,angle=lerp(start,endAngle,p);
   let radius=r*(1+.075*sin(3*angle+t));
   let u=cos(angle),v=sin(angle),k=(.12+.88*sin(pi*p))*w;
   tx=radius*u;ty=a*radius*v+sin(t+angle*2)*22;
   pts.push(tx+u*k,ty+v*k);back.unshift(tx-u*k,ty-v*k);
 }
 const g=grad(q.createLinearGradient(-r,0,r,0),[[0,col+"18"],[.27,col+'bd'],[.71,col+'85'],[1,col+'08']]);
 path(pts.concat(back),g);path(pts,col,1.45,false);
 gleam(tx,ty,17,col,-tilt);end()
}
function windWheel(t,r,k,x=X,y=Y){
 over(k);
 for(let j=0;j<11;j++){
   let a=t*(.86+j*.061)+j*2.399;
   stream(t,x,y,r*(.68+.054*j),.92,a,a+1.1+sin(t+j)*.65,0,j%3===0?10:1.6,j%2?"#5cffff":absGold,.24+.11*(j%4));
 }
 end()
}
function compass(t,f){
 let k=ease(.02,1.46,t),v=ease(1.8,2.59,t),r=(.54+k*.22+v*1.21)*478;
 const y=490+50*v;
 backdrop(t,f,.05+.48*k,1.02+.145*k+v*.46,-.018+.044*k);
 sparks(t,420,.81);
 over();glow(X,y,r*1.46,"#245fff",.76);glow(X,y,r,"#26f0ff",.53);end();
 rays(t,X,y,95,r*2,.31+.33*v,ice);
 group(X,y,.35*t+v,1);
 q.fillStyle=grad(q.createRadialGradient(0,0,0,0,0,r),[[0,'#358cca'],[.25,'#17326c'],[.62,'#102966dd'],[1,'#1c90c300']]);
 q.fillRect(-r,-r,r*2,r*2);
 for(let j=0;j<90;j++){
    let [a,b,c,d]=stars[j];
    q.rotate(2.4);
    q.beginPath();q.moveTo(24,0);
    q.bezierCurveTo(53,-r*.32,r*(.6+c*.33),-r*.43,r*(1+d),56);
    q.bezierCurveTo(r*.67,-r*(.26+b*.24),r*.13,-r*.25,24,0);
    q.fillStyle=j%2?"#acefff16":"#baeafe22";q.fill()
 }
 end();
 astrolabe(X,y,r,t*1.29+v,.94,.52-.5*k);
 windWheel(t*1.25,r*1.18,.94,X,y);
 for(let i=0;i<4;i++){
   const ang=pi/4+i*pi/2+t*1.4;
   sun(X+cos(ang)*r*.96,y+sin(ang)*r*.96,r*.043,ice,ang)
 }
 over();glow(X,y,r*.39,"#69fcff",.64);end();
 // eight-sided compass needle
 group(X,y,.36*sin(t*2)+v*2,r/370);
 for(let j=0;j<8;j++){
    let d=j%2===0?164:75;
    path([0,0,-26,-39,0,-d,24,-37],absGold);
    path([0,0,0,-d,24,-37],"#d68342");
    path([0,0,-17,-39,0,-d+25,17,-38],silk);
    q.rotate(pi/4)
 }
 end();
 sun(X,y,51+66*k+135*v,"#77efff",t*.42);
 burst(t-2.13,X,y,.58,"#a3dfff");
 fill('#fffbe7',.93*pulse(t-2.47,.138))
}
function meteor(t,f){
 const u=clamp((t-2.5)/2.5),fire=ease(3.57,3.84,t),dash=ease(4.17,5.03,t);
 const gold=fire>.45?"#ff8313":"#58caff";
 backdrop(t,f,.23+.28*fire,1.04+.26*u+.19*dash,.13-.23*u);
 sparks(t,305,.81);
 let x=lerp(1350-896*(1-exp(-u*3.6)),X,dash),y=lerp(321+327*sin(pi*u*.84),Y,dash);
 const angle=-.66+.38*u;
 // company of blue shooting stars, farthest first
 for(let k=14;k>=0;k--){
    let [a,b,c,d]=stars[k+38];
    let head=k?x+(b-.2)*1550-410*u:x;
    let top=k?y+(c-.5)*1030+93*cos(u*2+k):y;
    let r=k?.09+.26*d:.82+.42*u+dash*1.53;
    const col=k?"#6ad7ff":gold;
    group(head,top,angle+k*.011,r);
    q.globalCompositeOperation='lighter';
    glow(496,0,1100,col,.43,169);
    if(!k&&fire>0){glow(425,0,1016,"#ff6909",.61*fire,109);glow(45,0,392,"#ff840a",.54*fire,242)}
    for(let j=0;j<12;j++){
        let wide=(j===0?45:j===1?18:1.33);
        const w=j>1?sin(j*5+t*3)*135:0;
        const g=grad(q.createLinearGradient(0,0,1840,0),[[0,j===0?col:"#ffffff"],[.35,col+"db"],[1,col+"00"]]);
        q.fillStyle=g;
        q.beginPath();q.moveTo(0,-wide*.5);
        q.bezierCurveTo(232,-wide+w,703,-wide+w+103,1920,w-55);
        q.bezierCurveTo(625,wide+w+101,211,w+wide,0,wide*.5);q.fill();
    }
    if(!k)for(let j=0;j<126;j++){
       let [a,b,c,d]=stars[j],l=frac(t*(.52+c)+a);
       const yy=(d-.5)*437*sqrt(l)+l*105;
       q.fillStyle=b>.6?col:"#fafbff";q.fillRect(1800*l,yy,6+b*63,.8+c*3);
    }
    end();
    sun(head,top,r*83,col,angle)
 }
 burst(t-3.67,x,y,.54,"#ffc666");
 over(.6*fire);
 for(let k=0;k<4;k++){
   group(x,y,-.1,tau*.16,.48);
   arc(0,0,264+k*12,["#ff6654","#ffe375","#84f0d4","#636bfb"][k],8,.74,2.99);end()
 }
 end();
 rays(t,x,y,135,1645,dash*.93,absGold,75);
 sun(x,y,91+dash*217,gold,t*1.65);
 fill("#fffcdb",.77*pulse(t-3.72,.09)+ease(4.74,5.05,t)+.96*(1-ease(2.5,2.68,t)))
}
function project(point,frame){
 const {eye,forward,right,up,fov}=frame;
 const p=point.map((k,i)=>k-eye[i]),dot=a=>a[0]*p[0]+a[1]*p[1]+a[2]*p[2];
 let f=.5*H/(dot(forward)*Math.tan(pi*fov/360));
 return [X+dot(right)*f,Y-dot(up)*f];
}
// A pair of small, faceted light swallows sweep in from the cloud bank.
function swallow(t,x,y,r,angle){
 group(x,y,angle,r/110);
 q.globalCompositeOperation="lighter";
 glow(0,0,120,"#0aceff",.55);
 const flap=.32+.66*sin(t*13.8);
 for(let k of [-1,1]){
    group(0,0,0,1,k*(k>0?flap:.62+.41*flap));
    q.beginPath();q.moveTo(6,-6);q.bezierCurveTo(-16,-56,-37,-71,-108,-89);
    q.bezierCurveTo(-79,-66,-48,-12,-12,5);
    q.fillStyle=grad(q.createLinearGradient(0,0,-68,-69),[[0,"#c8ffff"],[.56,"#46adc8"],[1,"#83eefb"]]);q.fill();
    for(let j=0;j<4;j++){
       path([-12,-3,-95+12*j,-78+16*j,-38,-16+j*2],"#a8ffff88")
    }
    end()
 }
 path([42,-3,25,-7,16,-14,-25,-1,-115,-24,-55,2,-126,22,-18,9,14,5],"#cefffe");
 gleam(4,-7,22,"#ffffff",.2);end()
}
function seas(t,front,opacity){
 over(opacity);
 for(let j=0;j<5;j++){
   const a=t*1.47+j*1.13;let lo=front?.062:pi+.04,b=front?pi-.04:2*pi-.04;
   if(front&&j>2)continue;
   const r=720+74*j+61*sin(a);
   let rot=.16*sin(1.45*t+j*.61)+.12*cos(3*t);
   stream(t,X,686+65*sin(a),r,front?.308:.48,lo,b,rot,j===0?18:j===2?8:1.4,j%2===0?ice:absGold,front?.63:.71);
 }
 end()
}
function playActor(t,f,inspect){
 const viewing=!!inspect,close=f.state.chapter=="unfold"||f.state.chapter=="closeup";
 let waltz=clamp(ease(9.18,9.88,t)-ease(10.47,11.12,t));
 backdrop(t,f,viewing?.65:.51+.25*close+.14*waltz,1.03+.042*sin(t*2),viewing?0:.07*f.right[1]+.081*sin(3.3*t)*waltz);
 let r=(close?825:514)+41*cos(2*t);
 over();glow(X,467,970,"#135875",.67);glow(1023,605,677,"#15cfef",.44);
 glow(551,102,862,"#ffc79b",.34);end();
 rays(t,1030,540,62,1490,viewing?.18:.44,"#5bdae9");
 if(!viewing){
    group(1000,509,-t*.158,1);astrolabe(0,0,r,t,.45,.35*sin(t)**2);end();
    windWheel(t,r*1.057,.72,1000,503);
    burst(t-5.02,X,Y,.95,"#e0eaff");
    seas(t,false,.8);
 }
 sparks(t,305,.89);
 petals(t,44,.82,false);
 const parts=actor.run({op:"pose",id:"Haryeon"}).joints;
 const pos=name=>project(parts.find(x=>x.name===name).world,f);
 const [hx,hy]=pos("Finger1.1"),[fx,fy]=pos("Solstice"),[xx,yy]=pos("Head");
 if(!viewing){
   if(t>7.5&&t<9.2)burst(t-7.74,fx,fy,.74,absGold);
   if(t>10.68){
     burst(t-10.71,fx,fy,.48,ice);
     burst(t-11.28,hx+90,hy-128,.33,"#fff3c3");
   }
 }
 if(inspect?.focus){
    const key=inspect.focus;
    const joint=name=>parts.find(b=>b.name===name).world;
    const [x,y,z]=key==='face'?joint('Head'):key==='fan'?joint('Solstice'):joint('Finger1.1');
    inspect={...inspect,x,y:y+(key==='face' ? .096 : 0),z};
 }
 const layer=actor.paint(f,canvas.width,canvas.height,inspect);
 if(!viewing){
    q.save();q.globalCompositeOperation='lighter';q.globalAlpha=.126+.154*waltz;
    q.drawImage(layer,-5,-4,W+10,H+8);end();
 }
 q.drawImage(layer,0,0,W,H);
 if(viewing)return;
 if(t>7.5&&t<9.2){
    let a=t-7.5;
    sun(fx,fy,94*pulse(a-.31,.19)+18,"#ffba43",a);
    for(let k=0;k<6;k++){
       let o=(k-2.6)*.28-.25;
       let d=417+122*ease(0,.65,a);
       sun(fx+sin(o)*d,fy-cos(o)*d,38*pulse(a-.31-.043*k,.111)+1,absGold,t)
    }
 }
 if(t>9.18&&t<12.3){
    let k=ease(9.18,9.62,t);
    sun(fx,fy,26+21*sin(7*t),ice,t);

    let v=ease(10.54,11.39,t),dx=hx+116;
    let dy=hy-147+14*sin(t*6);
    let seek=ease(9.27,11.28,t);
    let sx=lerp(-171,dx,seek)+255*sin(t*4)*(1-seek);
    let sy=lerp(832,dy,seek)-443*sin(pi*seek);
    swallow(t,sx,sy,95+14*cos(4*t),-.31+.2*sin(t*2));
    sun(dx,dy,5+9*v+12*pulse(t-11.29,.22),ice,t*.68);

    let trail=(t-9.16);
    over(waltz*.38);
    for(let k=0;k<9;k++){
       let a=trail*6+k*.31;
       stream(t,X,616,664+61*sin(t*4+k),.51,a,a+2.43,.29,k%2?9:2,k%3?ice:"#fdd18e",.8)
    }
    end();
 }
 seas(t,true,close?.12:.34+.28*waltz);
 if(close){
    over(.21);glow(50,290,920,"#ffe19c");glow(1740,928,630,"#13efff");end()
 }
 sparks(t,106,.93,1.66);
 petals(t,25,.89,true);
 over(.27);glow(12,859,493,"#fcc37a",.66);glow(1868,89,483,"#68edff");end();
 fill("#fffce4",1-ease(5.0,5.52,t));
 fill("#ffe7c5",.41*pulse(t-6.964,.074)+.21*pulse(t-7.82,.057));
 fill("#abfaff",.24*pulse(t-9.21,.07)+.26*pulse(t-10.74,.085));
 let climax=ease(11.93,12.267,t);
 if(climax){
    rays(t,xx,yy,182,1420,climax*.8,"#dcf9ff",91);
    sun(hx,hy,211*climax,"#fff2ce",t);fill("#fffcf4",climax);
 }
}
function bannerText(s,x,y,size,font,weight,color,align='left',tracking=0){
 q.save();q.textAlign=align;q.textBaseline="middle";q.fillStyle=color;
 q.font=weight+' '+size+'px '+font;
 q.letterSpacing=tracking+'px';q.fillText(s,x,y);end()
}
const KR='"Noto Serif KR","함초롬바탕","Batang",serif';
const ROMAN='Georgia,"Times New Roman",serif';
const UI='"Noto Sans KR","Malgun Gothic",sans-serif';
function five(x,y,r,alpha0){
 group(x,y,0,r);alpha(alpha0);
 for(let i=0;i<10;i++){
    let t=i*pi*.2-Math.PI/2,b=t+pi*.2;
    let ax=cos(t)*(i%2?.49:1),ay=sin(t)*(i%2?.49:1),bx=cos(b)*(i%2?1:.49),by=sin(b)*(i%2?1:.49);
    path([0,0,ax,ay,bx,by],["#fffcd1","#ffd35e","#ffeda0","#e99520","#ffca40","#ed9122","#ffd56c","#ffd248","#fff7b3","#ffcf42"][i]);
    path([ax,ay,bx,by],"#fff5b3",.045,false);
 }
 end()
}
function crest(x,y,r){
 group(x,y,0,r/60);
 const g=grad(q.createLinearGradient(-50,-50,50,50),[[0,"#c0fffa"],[.58,"#59fff0"],[1,"#2bbce6"]]);
 for(let s of [-1,1]){
    group(0,0,0,s,1);
    q.beginPath();q.moveTo(0,35);q.bezierCurveTo(3,-10,18,-29,66,-45);
    q.bezierCurveTo(49,-23,34,-22,26,-10);
    q.bezierCurveTo(45,-22,47,-9,56,-22);
    q.bezierCurveTo(43,9,30,-11,0,35);q.fillStyle=g;q.fill();
    path([13,7,41,-4,30,6,6,18],g);path([0,38,5,27,32,42,12,37,0,52],g);
    end();
 }
 gem(0,-18,8,25,silk);end()
}
function label(a,t){
 if(a<.24)return;
 let k=out(.24,.93,a);
 group(357-170*(1-k),488,0,1);alpha(k);
 q.shadowColor="#001536";q.shadowBlur=16;q.shadowOffsetY=4;
 crest(-198,6,56);
 bannerText("별바다의 길잡이",32,-102,35,KR,650,"#ffeac6","center",5);
 bannerText("하련",35,10,149,KR,900,"#fffbea","center",14);
 q.shadowBlur=0;q.shadowOffsetY=0;
 bannerText("H A R Y E O N",32,123,25,ROMAN,500,absGold,"center",4);
 for(let s of [-1,1]){
    path([32+s*126,122,32+s*221,122,32+s*130,124],absGold);
    gem(32+s*221,122,6,6,absGold)
 }
 end();
 for(let i=0;i<5;i++){
   const u=a-.88-i*.178;if(u<0)continue;
   const x=249+i*69,y=689;
   over();glow(x,y,68,"#ff860d",.32);end();
   five(x,y,32*(1+1.91*(1-out(0,.31,u))+.117*pulse(u-.35,.11)),ease(0,.067,u));
   sun(x+7,y-11,69*pulse(u-.19,.13)+9*pulse(u-1.54,.22),"#ffbf34",t*1.431)
 }
}
function reveal(t,poster=false){
 const a=poster?5:t-12.25;
 backdrop(t,null,.81,1.21,.011);
 fill(grad(q.createLinearGradient(22,0,1768,H),[[0,'#080f36e9'],[.34,'#0e2251b4'],[.68,'#084c71a0'],[1,'#0a21467d']]));
 over();glow(1237,459,962,"#00edff",.54);glow(1718,100,861,"#ffc570",.39);glow(199,921,603,"#0b71db",.38);end();
 rays(t,1221,423,122,1590,.36,ice);
 group(1240,527,-.23*t,1);
 astrolabe(0,0,572+10*sin(t*1.34),t*.36,.77,.07);end();
 windWheel(t*.92,669,.84,1221,460);
 sparks(t,420,1.03,1.33);petals(t,49,1,false);
 const grow=1+.39*(1-out(.20,.81,a))+.037*(1-ease(.75,4.93,a));
 const cx=1250+76*(1-out(.2,.91,a))+4.5*sin(t*1.82);
 const h=1010*grow,w=h*art.naturalWidth/art.naturalHeight;
 function splash(){q.drawImage(art,cx-w/2,540-h/2+3*cos(t*1.67),w,h)}
 if(a<.36){
    q.save();q.filter="brightness(0)";splash();end();
 }else splash();
 if(!poster){
    burst(a-.32,cx,507,1,absGold);
    fill("#fff8ec",1-ease(0,.222,a)+.96*pulse(a-.36,.07));
 }
 sparks(t,69,.8,1.24);petals(t,13,.91,true);
 over(.58);glow(1517,1097,575,"#6ef9ff");glow(842,1094,340,"#00d6ff");end();
 for(let i=0;i<9;i++){
    let [b,c,d]=stars[405+i];
    let g=.51+.49*sin(d*13+t*(1+c*2));
    if(abs(b-.53)<.166&&c<.53)continue;
    sun(cx+(b-.5)*w*.89,34+c*986,3+pow(g,5)*32,i%2?ice:absGold,.6+t*.34)
 }
 label(a,t)
}
// Resolve the WebGL-to-Canvas2D transfer before the first offline character still.
let resolvedActor=false;
function render(t,mode="film",inspect=null){
 if(offline&&!resolvedActor&&(mode==="inspect"||(mode==="film"&&t>=5&&t<12.25))){
   drawFrame(t,mode,inspect);
   resolvedActor=true;
 }
 return drawFrame(t,mode,inspect)
}
function drawFrame(t,mode,inspect){
 t=min(17.5,max(0,t));
 q.setTransform(canvas.width/W,0,0,canvas.height/H,0,0);
 q.fillStyle="#0c2246";q.fillRect(0,0,W,H);
 let f;
 if(mode==="poster")reveal(t,true);
 else if(mode==="inspect"){
    f=actor.scene(t);playActor(t,f,inspect);
 }else{
    f=actor.scene(t);
    const phase=f.state.chapter;
    if(phase==="compass")compass(t,f);
    else if(phase==="meteor"||phase==="ignite")meteor(t,f);
    else if(t<12.25)playActor(t,f,null);
    else reveal(t);
 }
 borderLight(t);
 if(mode==="film"&&t<.4)fill('#030923',1-out(0,.4,t));
 return {tick:f?.frame??0,chapter:f?.state.chapter,draws:f?.draw.length||0};
}

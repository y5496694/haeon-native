// A second camera in character space. Both the face and the fan are live bone sockets.
function lanternDance(bg,ink){
 const {sin,cos,PI}=Math;
 function tween(t,a,b){let u=clamp((t-a)/(b-a));return u*u*(3-2*u)}
 const noise=i=>{const v=sin(i*52.47+18.83)*17744.7;return v-Math.floor(v)};
 function lens(f,m,w,h){
   const portrait=w/h<.89;
   const approach=tween(f,6,43),open=tween(f,46,95),retreat=tween(f,99,143);
   const hand=(1-approach)*(portrait?.46:.59);
   const a=.74-.68*approach-.20*open+.62*retreat;
   const b=.146-.19*approach+.11*open-.205*retreat;
   const roll=-.09+.13*approach-.106*open+.25*retreat;
   let distance=1.26-.57*approach+.287*open+.84*retreat;
   if(portrait)distance*=Math.max(1.14,.685/(w/h));
   const x=mix(m.head[0],m.pin[0],hand)-(portrait?.005:.034)*open;
   const y=mix(m.head[1],m.pin[1],hand)-.005-.030*open-.161*retreat;
   const z=mix(m.head[2],m.pin[2],hand);
   const c=cos(a),s=sin(a),u=cos(b),v=sin(b),cr=cos(roll),sr=sin(roll);
   const fov=35.5,fy=Math.tan(fov*PI/360);
   const R=[c,0,-s],U=[-s*v,u,-c*v];
   return {eye:[x+distance*s*u,y+distance*v,z+distance*c*u],forward:[-s*u,-v,-c*u],
     right:R.map((r,j)=>r*cr+U[j]*sr),up:U.map((t,j)=>t*cr-R[j]*sr),fov,fy,fx:fy*w/h};
 }
 function halo(c,x,y,r,rgb,strength){
    if(r<=0)return;
    const g=c.createRadialGradient(x,y,0,x,y,r);
    g.addColorStop(0,"rgba("+rgb+","+strength+")");
    g.addColorStop(.26,"rgba("+rgb+","+strength*.49+")");
    g.addColorStop(1,"rgba("+rgb+",0)");
    c.fillStyle=g;c.fillRect(x-r,y-r,r*2,r*2)
 }
 function star(c,x,y,s,a){
   c.save();c.translate(x,y);c.rotate(a);
   c.beginPath();c.moveTo(0,-s);c.quadraticCurveTo(.03*s,0,.72*s,0);
   c.quadraticCurveTo(0,.06*s,0,s);c.quadraticCurveTo(-.02*s,0,-.72*s,0);
   c.quadraticCurveTo(0,-.03*s,0,-s);c.fill();c.restore();
 }
 function petals(c,f,w,h,count,near){
    for(let i=0;i<count;i++){
       const seed=i+(near?1001:52),speed=(.37+noise(seed+21))*(near?1.75:1);
       const drift=f*.005*speed+.17*tween(f,106,144);
       let x=w*(((noise(seed)+drift)%1.24)-.1);
       let y=h*(noise(seed+21.3)*1.3-.14+.123*sin(f*.046+seed)-.26*drift);
       if(near&&Math.abs(x-w*.5)<w*.18&&Math.abs(y-h*.46)<h*.29)continue;
       let r=h*(.003+noise(seed+4)*.012)*(near?2.04:1);
       c.save();c.translate(x,y);c.rotate(seed+f*.054);
       c.scale(r*(.37+.57*Math.abs(sin(seed+.054*f))),r*1.4);
       c.fillStyle=i%4===0?"#ffedc2":i%3===0?"#ffadcc":"#ffe2eb";
       c.globalAlpha=(near?.87:.72)*(.55+.45*Math.abs(sin(i+f*.035)));
       c.beginPath();c.moveTo(0,1);c.bezierCurveTo(-.97,-.1,-.52,-1.45,0,-.69);
       c.bezierCurveTo(.51,-1.4,.97,-.12,0,1);c.fill();c.restore()
    }
 }
 function sky(f,w,h,project,m){
   const c=bg,t=f/60,head=project(...m.head),R=h*(.45+.24*tween(f,15,67)-.17*tween(f,95,144));
   c.save();const grad=c.createLinearGradient(0,0,w*.29,h);
   for(let [u,col] of [[0,"#13254d"],[.35,"#073866"],[.73,"#147d96"],[1,"#282352"]])grad.addColorStop(u,col);
   c.fillStyle=grad;c.fillRect(0,0,w,h);
   c.globalCompositeOperation="lighter";
   halo(c,w*.88,h*.08,h*.76,"163,75,134",.58);
   halo(c,head.x,head.y,h*.69,"32,159,182",.92);
   halo(c,w*.07,h*.75,h*.65,"92,85,196",.55);
   c.save();c.translate(head.x,head.y);
   for(let i=0;i<3;i++){
     c.save();c.rotate((i%2?-1:1)*(.1*t+.2*i));
     const r=R*(.75+i*.31);
     for(let j=0;j<4;j++){
       c.strokeStyle=j===0?"#f8ac51aa":"#ffc4676b";c.lineWidth=j===0?1.7:.65;
       c.beginPath();c.arc(0,0,r+j*.009*h,0,TAU);c.stroke()
     }
     for(let j=0;j<96;j++){
       c.rotate(TAU/96);c.fillStyle=j%4?"#a5edf699":"#ffe3a9";
       c.fillRect(-.65,r+1,1.3,h*(j%4?.009:.026));
       if(j%8===0){star(c,0,r,h*.024,0);c.strokeStyle="#ffce77ad";
         c.beginPath();c.moveTo(-.035*h,r);c.lineTo(0,r+.047*h);c.lineTo(.035*h,r);c.lineTo(0,r-.047*h);c.closePath();c.stroke()}
     }
     c.restore()
   }
   for(let i=0;i<12;i++){
     c.save();c.rotate(i*TAU/12-.108*t);
     c.beginPath();c.moveTo(0,-R*1.3);
     c.bezierCurveTo(R*.48,-R*.73,R*.18,-R*.58,0,-R*.31);
     c.bezierCurveTo(-R*.18,-R*.58,-R*.48,-R*.73,0,-R*1.3);
     c.strokeStyle="#ffd69680";c.lineWidth=1;c.stroke();c.fillStyle="#3cbac81c";c.fill();c.restore()
   }
   c.restore();
   for(let j=0;j<25;j++){
     c.beginPath();
     for(let i=0;i<=48;i++){
        let x=i*w/48,y=h*(.61+.19*sin(i*.088+t*1.49+j*.032)+.13*cos(i*.175-t+j*.04)+.009*j-.22*x/w);
        if(!i)c.moveTo(x,y);else c.lineTo(x,y)
     }
     c.lineWidth=j%7===0?1.4:3;c.strokeStyle=j%7===0?"#ffefab9c":"#17cdd517";c.stroke()
   }
   for(let j=0;j<275;j++){
     const x=w*noise(j),y=h*((noise(j+.25)+1-f*.0018)%1);
     const d=(.5+.5*sin(t*3+4*j))**3;
     c.fillStyle=j%3?"#9ff3ff":"#fff1bc";
     if(j%7===0)star(c,x,y,h*(.002+d*.014),.27*sin(t+j));else c.fillRect(x,y,1.6,1.6)
   }
   c.restore();petals(c,f,w,h,78,false)
 }
 function foreground(f,w,h,project,m){
   const c=ink,q=project(...m.pin),v=project(...m.tip);
   c.save();c.globalCompositeOperation="lighter";
   const flash=Math.exp(-(((f-56)/7)**2))+.46*Math.exp(-(((f-104)/8)**2));
   if(q.depth>0){
     halo(c,q.x,q.y,h*(.137+.27*flash),"255,172,71",.76);
     c.fillStyle="#ffeec4";star(c,q.x,q.y,h*(.044+.086*flash),.14*f);
     for(let j=0;j<28;j++){
       const a=j*2.4+.025*f,r=h*(.55-.49*((noise(j+5)+f*.013)%1));
       star(c,q.x+cos(a)*r,q.y+sin(a)*r,h*.012*noise(j-2),a);
     }
   }
   if(v.depth>.13)halo(c,v.x,v.y,h*.24,"96,213,255",.48);
   c.restore();petals(c,f,w,h,14,true);
   const band=h*.054*(1-tween(f,125,144));
   c.fillStyle="#07122eef";c.fillRect(0,0,w,band);c.fillRect(0,h-band,w,band);
   c.fillStyle="#ffde9b9e";c.fillRect(0,band,w,.8);c.fillRect(0,h-band,w,.8);
   c.save();c.globalAlpha=tween(f,40,62)*(1-tween(f,111,134));
   const size=Math.min(h*.068,w*.078),x=w*.067,y=h*.856;
   const shadow=c.createRadialGradient(x+size*1.32,y-size*.28,0,x+size*1.32,y-size*.28,size*4.07);
   shadow.addColorStop(0,"#091330bb");shadow.addColorStop(1,"#0b163600");
   c.fillStyle=shadow;c.fillRect(0,y-size*4.4,x+size*6,h-y+size*4.4);
   c.translate(x-.45*size*(1-tween(f,41,75)),y);c.shadowColor="#0a223d";c.shadowBlur=size*.25;
   c.font="bold "+size+"px 'Batang','Noto Serif KR',serif";
   c.fillStyle="#fff0c8";c.fillText("연 화 난 무",0,0);
   c.fillStyle="#ffe3a2";star(c,-size*.34,-size*.34,size*.26,.07);
   const len=c.measureText("연 화 난 무").width;
   c.fillRect(0,size*.26,len,1);star(c,len,size*.26,size*.18,0);
   c.font="bold "+size*.38+"px serif";c.fillText("하  련",size*.03,-size*1.21);
   c.restore();
   c.save();c.globalCompositeOperation="lighter";
   const fade=Math.max(1-tween(f,0,13),tween(f,129,143));
   if(fade>0){c.fillStyle="rgba(209,250,255,"+fade+")";c.fillRect(0,0,w,h)}
   c.restore()
 }
 return {lens,sky,foreground};
}

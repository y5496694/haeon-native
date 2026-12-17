// Haryeon's field sprites. The ponytail, sash, fan and legs have independent cycles.
const dyes={
 o:"#1b143b",n:"#302151",p:"#493376",u:"#684d92",l:"#9683c7",b:"#232450",
 d:"#254475",t:"#178397",c:"#25d5cf",a:"#a1fff1",w:"#fff4df",m:"#e0c8e5",
 s:"#ffbd9a",f:"#ffe1bd",q:"#cc706e",r:"#b42654",h:"#ff4364",g:"#ffd067",y:"#fff4a0"
};
const head=[
"       oooooooo       ",
"     oonnpppppnoo     ",
"   oonnpppuuuupppo    ",
"  onpppuullluupuupo   ",
" onpppluuppppppupnno  ",
" onpupnppnnnppnppnno  ",
"onppnppnnnpnppnnppno  ",
"onnppnnnnpnfopnfopno  ",
"onppnnpnpnfffopfsoon  ",
"onpnnpnppsooonfffofo  ",
"onnnnnpnfswcofffwcoo  ",
" onnnnnfsfwtofffwtoo  ",
" onnnnnsfffafffffao   ",
"  onpnnsfssffffffso   ",
"   onpnnsfffffqhffo   ",
"    onpnoosffffffo    ",
"    onno  ooooooo     ",
"    oo                 "];
const flowerPic=["  oo oo  "," orhorho ","ohrhhrhro","orrgygoro"," ohgygho ","orhrgrrro"," orhohho ","  oo oo  "];
const robe=[
"      onooooono      ",
"    oonwgfffgnnoo    ",
"   onpwowngnwwonno   ",
"  onpmnwonwownodnno  ",
"  onddtnpongnpdtmo   ",
"   ooowdncycdwnoo    ",
"    orhrhgrhhrro     ",
"   ourrrnygnrrrro    ",
"  ouponpwgnptdnoo    ",
" onponnwggnptcdnoo   ",
"onptdnowmuyptwcdno   ",
"odtconwmlwfgntacdo   ",
"otcanoomnwwwonwtoo   ",
" oyggoooooooooggo    ",
"  ooo         oo     "];
function heroArt(c,x,y,p,t,mode=0){
 const {sprite,line,box,oval,poly,dot}=pens(c);
 const running=abs(p.vx)>.85&&p.ground,fly=!p.ground,run=t*.47;
 const bob=p.dash?3:fly?-1:running?-R(2*abs(sin(run))):R(sin(t*.105)*.65);
 const action=p.attack>0,total=p.swing===2?26:19,A=action?1-p.attack/total:0;
 const kick=sin(Math.PI*A),lean=p.dash?5:p.stagger?-2:R(kick*2);
 c.save();c.translate(R(x),R(y));c.scale(p.face,1);
 if(mode===1)c.globalAlpha*=.31;
 if(p.immune>0&&!mode&&F(t/4)%2===1)c.globalAlpha*=.66;
 const y0=-34+bob;
 const tail=[];
 for(let j=0;j<=24;j++){
   const v=j/24;
   const xx=-6+lean-v*(running||fly||p.dash?24:19)-sin(v*6-t*.14)*v*2;
   const yy=y0+5+(-sin(v*4.92)*4.1)+v*(p.dash?0:fly&&p.vy<0?1:running?8:13)+sin(t*.18-j*.26)*2*v;
   tail.push([R(xx),R(yy)])
 }
 for(let g=0;g<3;g++){
   const shift=[0,-1,1][g];
   for(let j=0;j<24;j++){
     let [x,y]=tail[j],r=R((1-j/26)*3+2+sin(j*.21)*1.5)-g;
     if(r<0)continue;
     let dx=shift*2,dy=shift*4*(j/24)+g*1;
     const cut=j>17;
     box(x+dx,y+dy-r,3,r*2+3,dyes.o);
     box(x+dx,y+dy-r+1,2,r*2+1,cut?dyes.t:dyes.n);
     box(x+dx,y+dy-r+1,2,2,cut?dyes.c:dyes.p);
     if(j>20)dot(x+dx,y+dy-r+1,dyes.a);
   }
 }
 for(let s of [-1,1]){
   const swing=running?sin(run)*s:fly?.7*s:0;
   const px=-1+s*3+R(swing*5.6),py=(fly?(s>0?-3:-6):0)-(running?Math.max(0,R(cos(run)*4*s)):0);
   line(-1,-11,px-2,py-3,dyes.o,4);line(-1,-11,px-1,py-4,dyes.p,2);
   box(px-2,py-3,6,3,dyes.o);box(px-1,py-4,3,1,dyes.g);box(px,py-2,3,1,dyes.c)
 }
 for(let i=0;i<2;i++){
    const pts=[];
    for(let j=0;j<23;j++){
       const X=-4-j,Y=-13+bob+sin(j*.26+t*.24+i*1.3)*j*.14+j*(running?-.11:.16)+i*2;
       box(X,Y-1,1,3,dyes.r);dot(X,Y,dyes.h);if(j>20)dot(X,Y+1,dyes.g)
    }
 }
 sprite(-11,-20+bob,robe,dyes);
 const arx=-5,ary=-19+bob;
 line(arx,ary,-13-lean,ary+3,dyes.o,5);line(arx,ary+1,-12-lean,ary+4,dyes.m,3);
 box(-13-lean,ary+4,4,3,dyes.w);box(-14-lean,ary+3,2,2,dyes.g);
 sprite(-11+lean,y0,head,dyes);
 if(t%147>140||p.stagger>0){
    box(lean-1,y0+10,4,3,dyes.f);box(lean+5,y0+10,3,3,dyes.f);
    box(lean-1,y0+11,4,1,dyes.o);box(lean+5,y0+11,3,1,dyes.o)
 }
 sprite(lean-11,y0+4,flowerPic,dyes);
 box(lean-8,y0+12,1,5,dyes.y);box(lean-9,y0+17,3,2,dyes.c);
 const fx=R(9+9*kick),fy=R(-12+bob-(action?(p.swing===1?A:1-A)*11:0));
 line(3,-18+bob,fx-2,fy-1,dyes.o,5);line(3,-17+bob,fx-2,fy,dyes.w,3);
 box(fx-1,fy-1,3,3,dyes.s);
 const center=(action?-.22+(p.swing===1?1-A:A)*2.88:1.4)+sin(.12*t)*.16, opening=action?1.24:.52;
 for(let j=0;j<16;j++){
    const a=center+opening*(2*j/15-1),px=sin(a),py=-cos(a);
    line(fx,fy,fx+11*px,fy+11*py,dyes.o,2);
    line(fx,fy,fx+10*px,fy+10*py,j%3===0?dyes.g:dyes.t);
    line(fx+7*px,fy+7*py,fx+9*px,fy+9*py,j%4?dyes.c:dyes.y);
    dot(fx+10*px,fy+10*py,dyes.g)
 }
 dot(fx,fy,dyes.y);
 c.restore()
}
function slimeArt(c,e,x,y,t){
 const {oval,box,line,poly,dot}=pens(c),boss=e.type===4;
 const color=[["#254080","#1661a4","#2daed2","#6bf5f0"],["#812659","#cf3f69","#fd6c74","#ffd890"],["#3f296c","#6559b2","#a78eee","#ffd9ff"],["#602052","#94458e","#d772cd","#ffd1ca"],["#421851","#863870","#db507b","#ff9683"]][e.type];
 const [dark,mid,bright,gloss]=e.flash>4?["#c05076","#ffb4ad","#ffdebf","#fffce4"]:color;
 let squash=e.flash?-.25:boss&&(e.mode==="warn"||e.mode==="cast")?-.29:.074*sin(e.phase*.16);
 let w=R((boss?31:11)*(1-squash*.47)),h=R((boss?22:9)*(1+squash));
 x=R(x);y=R(y);let H=y-h;
 if(boss){
    for(let s of [-1,1]){
      let d=sin(t*.084+s)*3;
      for(let i=0;i<3;i++){
        let X=x+s*12,Y=H-h+6;
        line(X-5+i,Y,X+6*s+d-5+i,Y-24,[dyes.o,"#f8cbd6","#ed7194"][i],10-i*3);
        oval(X+6*s+d,Y-21,5-i,7-i*2,[dyes.o,"#ffd8db","#e78093"][i])
      }
    }
 }else if(e.type===2){
    for(let s of [-1,1]){
       const X=x+s*25,Y=H-3+8*sin(t*.29);
       poly([[x+s*6,H-2],[X,Y-5],[X-s*2,Y+3],[X-s*6,Y+2],[x+s*14,H+6]],dark);
       line(x+s*8,H-1,X-s*3,Y-1,gloss,2)
    }
 }
 oval(x,H,w+1,h+1,dyes.o);oval(x,H,w,h,dark);
 oval(x,H-1,w-1,h-1,mid);oval(x,H-3,w-2,h-3,bright);
 oval(x,H-h*.59,w*.59,h*.35,gloss);
 box(x-w*.51,H-h*.68,boss?6:3,boss?3:2,"#fffdf1");
 dot(x-w*.57,H-h*.44,"#fffdf1");
 for(let s of [-1,1]){
   const eye=x+s*R(w*.36);
   oval(eye,H+1,boss?3:1,boss?5:2,dyes.o);
   if(boss)line(eye,H-2,eye+6*s,H-5,dyes.o,2);
   dot(eye,H,"#ffffd9");box(x+s*w*.64-1,H+3,boss?5:2,boss?2:1,"#ff97b2");
 }
 box(x-1,H+4,3,1,dyes.o);
 if(boss||e.type===3){
    const b=boss?2:1;let a=H-h+2;
    for(let k of [0,1])poly([[-6,0],[-7,-6],[-3,-3],[0,-9],[3,-3],[7,-6],[6,0]].map(([u,v])=>[x+u*b,a+v*b+k*2]),k?"#ffcb50":dark);
    box(x-5*b,a,10*b,2,"#ffec91");oval(x,a-b*2,b,b,dyes.r)
 }else if(e.type!==2){
    line(x,H-h+1,x+1,H-h-4,dark,2);
    oval(x-1,H-h-3,3,1,"#4b9164");oval(x+3,H-h-5,3,2,"#88de78");dot(x+4,H-h-6,"#ffffb8")
 }
 if(e.hp<e.max&&!boss){
    const y=H-h-10;box(x-9,y,18,3,dyes.o);box(x-8,y+1,16*e.hp/e.max,1,"#ff6d8c")
 }
}
function lantern(c,x,y,t,lit=true){
 const {oval,box,line,dot}=pens(c);
 x=R(x);y=R(y);
 const warm=lit?"#ffd27c":"#816092";
 if(lit)glow(c,x,y,18,"#ff963e",.38+.06*sin(t*.067));
 box(x-3,y-7,7,15,"#30193c");oval(x,y,5,6,"#711e48");oval(x,y,4,5,lit?"#fa5050":"#554064");
 oval(x-1,y,2,5,lit?"#ff894e":"#69517b");
 box(x-3,y-6,7,1,warm);box(x-3,y+5,7,1,warm);box(x-2,y-3,2,5,warm);
 line(x,y+7,x+sin(t*.04),y+11,"#b43252",2);dot(x,y+8,warm);
}
function glow(c,x,y,r,color,opacity){
 c.save();c.globalAlpha*=opacity;c.globalCompositeOperation="lighter";
 const a=c.createRadialGradient(x,y,0,x,y,r);
 a.addColorStop(0,color);a.addColorStop(.44,color+"70");a.addColorStop(1,color+"00");
 c.fillStyle=a;c.fillRect(R(x-r),R(y-r),R(2*r),R(2*r));c.restore()
}
function jewel(c,x,y,t,big=false){
 const {box,line,poly,oval,dot,sprite}=pens(c);
 glow(c,x,y,big?17:10,big?"#ff72ce":"#ffc431",.46+.13*sin(.1*t));
 if(big){
   for(let i=0;i<5;i++){
     let a=i*TAU/5+t*.027;
     let X=x+sin(a)*4,Y=y+cos(a)*4;
     oval(X,Y,3,3,"#aa3b76");oval(X,Y-1,2,2,"#ff9ecc");box(X,Y-2,2,1,dyes.w)
   }
   oval(x,y,2,2,dyes.g);dot(x,y,dyes.w)
 }else{
   const w=R(2+abs(cos(t*.073))*2);
   poly([[x,y-6],[x+w,y],[x,y+7],[x-w,y]],"#973e37");
   poly([[x,y-5],[x+w-1,y],[x,y+5],[x-w+1,y]],"#ffbe38");
   line(x-w+1,y,x,y-5,"#fffbb0");box(x-1,y-1,2,3,"#fff8cb");dot(x,y+3,"#ffed89");
   if(F(t/13)%3===0){box(x+1,y-5,5,1,"#ffffce");box(x+3,y-7,1,5,dyes.w)}
 }
}
function rockArt(i,level,wood){
 const s=surface(16,24),c=s.getContext("2d"),{box,line,dot}=pens(c);
 const r=randomStream(i*31+37);
 const p=[["#201935","#332044","#553054","#793e64","#a75665","#417063","#79a146","#bbd75b","#f8ec8a"],
 ["#141c38","#1a304b","#294060","#40507c","#527197","#1b7677","#3db896","#87d678","#deec82"],
 ["#16142c","#231a3c","#392653","#51305e","#704473","#15465f","#168a94","#60d1bd","#9ffbdc"]][level];
 if(wood){
    box(0,2,16,8,"#2b1735");box(0,3,15,5,"#833a51");box(0,3,15,2,"#df7952");
    box(0,1,16,2,"#ffbb69");box(1,5,12,1,"#bd5250");box(3,7,3,6,p[2]);box(3,7,3,2,p[0]);box(3,10,3,1,"#ffad65");box(13,4,1,2,"#ffe574");
    return s
 }
 if(i>=4){
    box(0,0,16,16,p[0]);let h=i%2===0?1:0;
    for(let j=0;j<7;j++){
       const x=F(r()*14),y=F(r()*15),col=p[F(r()*2)+1];
       box(x,y,2+r()*8,1+r()*4,col);
       if(h)box(x,y,2+r()*4,1,p[2]);
    }
    return s
 }
 box(0,1,16,15,p[1]);
 for(let k=0;k<7;k++){
   const X=F(r()*16),Y=F(5+r()*11);
   box(X,Y,r()*8+3,4,p[2]);box(X,Y,5,1,p[3]);box(X+1,Y+3,3,1,p[0])
 }
 box(0,0,16,5,p[6]);box(0,0,16,2,p[8]);
 for(let j=0;j<13;j++){
    let x=F(r()*16),y=F(r()*5);
    box(x,y+3,2,1+r()*4,p[5]);box(x,y+1,2,3,p[6]);box(x,y+1,2,1,p[7]);dot(x,y,p[8])
 }
 return s
}

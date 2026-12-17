// All positions are in metres. The arena and the actor share a camera and a depth buffer.
function renderGarden(gl,mobile){
 const vertex=`#version 300 es
 precision highp float;
 layout(location=0) in vec3 pos;
 layout(location=1) in vec3 col;
 layout(location=2) in vec3 normal;
 layout(location=3) in float kind;
 uniform mat3 basis;
 uniform vec3 eye;
 uniform vec2 lens;
 uniform float clock;
 out vec3 C,N,P;
 flat out int K;
 void main(){
    vec3 p=pos;
    if(kind==2.||kind==3.) p.xz+=vec2(.065,.04)*sin(2.4*clock+p.x*.78+p.z*.72)*clamp(p.y,0.,1.);
    vec3 q=basis*(p-eye);
    gl_Position=vec4(q.xy/lens,1.0004*q.z-.08,q.z);
    P=p;C=col;N=normal;K=int(kind);
 }`;
 const noise=`
 float hash(vec2 st){
    vec3 p=fract(st.xyx*.1031);
    p+=dot(p,p.yzx+33.33);
    return fract((p.x+p.y)*p.z);
 }
 float noise(vec2 p){
    vec2 i=floor(p), f=fract(p);f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1.,0)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.)),f.x),f.y);
 }`;
 const fragment=`#version 300 es
 precision highp float;
 in vec3 C,N,P;
 flat in int K;
 uniform vec3 eye;
 uniform float clock,cutaway;
 uniform vec4 auraField;
 out vec4 color;
 ${noise}
 void main(){
    vec3 n=normalize(N),v=eye-P;
    float z=length(v);v/=z;
    float d=dot(n,normalize(vec3(-.56,.79,.36)));
    vec3 c=C;
    if(K==0){
        vec2 p=P.xz;
        float grain=noise(p*5.);
        float variation=noise(p*.74)+.24*grain;
        float r=length(p);
        vec2 s=vec2(atan(p.x,p.y)*7.6394,r*1.22);
        vec2 joint=abs(fract(s+vec2(.5*mod(floor(s.y),2.),0.))-.5);
        float stone=1.-smoothstep(7.2,7.35,r+(variation-.5)*.38);
        float line=smoothstep(.478,.50,max(joint.y,joint.x*clamp(r*.34,0.,1.)));
        vec3 paving=mix(vec3(.54,.67,.68),vec3(.91,.87,.73),.29*hash(floor(s))+.65*variation);
        paving-=line*.133;
        float bands=min(abs(r-6.91),min(abs(r-6.59),abs(r-4.15)));
        paving=mix(paving,vec3(.21,.53,.54),1.-smoothstep(.04,.06,bands));
        float motif=abs(r-5.42-.86*cos(8.*atan(p.x,p.y)));
        float gold=1.-smoothstep(.025,.043,min(motif,abs(r-6.76)));
        paving=mix(paving,vec3(1.,.843,.491),gold*.82);
        vec3 meadow=mix(vec3(.095,.443,.339),vec3(.81,.914,.361),variation*.95);
        c=mix(meadow,paving,stone);
        float shade=noise(p*.26+vec2(clock*.014,0.))+.19*noise(p*1.04+clock*.04);
        c*=mix(vec3(.62,.77,.87),vec3(1.04,1.03,1.),smoothstep(.28,.52,shade));
        c*=1.-.13*smoothstep(11.,16.,r);
        c+=.28*vec3(.68,1.,.94)*(1.-smoothstep(.0,.05,abs(r-13.95)));
    }else if(K==1||K==2||K==3){
        float l=smoothstep(-.41,.78,d);
        c*=mix(vec3(.55,.61,.79),vec3(1.09,1.045,.97),l);
        c+=vec3(.13,.095,.059)*pow(max(d,0.),5.);
        if(K==3){
          float freckles=noise(P.xy*9.+P.z*5.);
          c=c*.96+vec3(.19,.08,.071)*smoothstep(-.46,.56,d+freckles*.36);
          c+=.108*smoothstep(.68,.77,freckles);
        }
    }else if(K==4){
        vec2 p=P.xz;
        float a=noise(p*vec2(1.,8.)+clock*vec2(.24,1.2));
        c=mix(vec3(.052,.656,.739),vec3(.76,.97,.96),a*.51+smoothstep(.84,.89,a)*.5);
    }else if(K==5){
        float ridge=pow(1.-clamp(dot(v,n),0.,1.),2.35);
        float gleam=dot(normalize(v+normalize(vec3(-.51,.74,.44))),n);
        c=mix(c*vec3(.56,.55,.86),c*(1.+.23*d)+.065,smoothstep(-.28,.16,d));
        c+=.24*max(0.,-n.y)*vec3(.44,1.,1.);
        c+=smoothstep(.958,.974,gleam)*.78+.16*pow(max(0.,gleam),19.);
        c+=ridge*vec3(.47,.81,.94);
        c+=vec3(.11,.15,.19)*smoothstep(.63,.66,n.y);
    }else if(K==7){
        color=vec4(C,.29);return;
    }else if(K==8){
        color=vec4(C,.21);return;
    }else if(K==9){
        float a=noise(vec2(P.x*9.+P.z*4.,P.y*.4+clock*2.));
        c+=a*.3;
    }
        if(K==10){color=vec4(C,1.);return;}
    if(cutaway>0.&&P.y>.14&&(K==1||K==3||K==6)&&z<cutaway)discard;
    if(auraField.z>.002){
      vec2 s=P.xz-auraField.xy;
      float r=length(s),a=atan(s.y,s.x)+clock*.52;
      float u=auraField.w;
      c*=mix(vec3(1.),mix(vec3(.32,.61,.77),vec3(.42,.32,.56),u),auraField.z*.88);
      vec3 glow=mix(vec3(.09,.89,1.),vec3(1.,.63,.27),u);
      if(K==0){
         float k=abs(r-2.34-1.72*cos(a*7.));
         float fold=abs(r-1.8-1.54*cos(a*7.+3.14159));
         float ring=min(min(abs(r-4.36),abs(r-4.61)),abs(r-1.67));
         float d=min(ring,min(k,fold));
         float glint=1.-smoothstep(.012,.042+fwidth(d),d);
         float shine=exp(-d*7.);
         float stars=smoothstep(.77,.98,cos(a*48.))*exp(-abs(r-4.84)*9.);
         float pulse=exp(-abs(r-mod(clock*5.,6.8))*4.);
         c+=auraField.z*(glow*(.43*shine+stars+.61*glint+.57*pulse)+vec3(.44,.41,.32)*glint);
      }else if(K==5)c+=auraField.z*.32*glow;
    }
    float fog=1.-exp(-max(z-9.,0.)*.017);
    c=mix(c,vec3(.76,.91,.993),fog);
    if(K==5&&z<1.3)discard;
    color=vec4(c,1.);
 }`;
 const skyV=`#version 300 es
 precision highp float;
 out vec2 st;
 void main(){
    st=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
    gl_Position=vec4(st,1.,1.);
 }`;
 const skyF=`#version 300 es
 precision highp float;
 in vec2 st;
 out vec4 color;
 uniform vec2 lens;uniform mat3 basis;uniform float clock;
 ${noise}
 void main(){
   vec3 r=normalize(vec3(st*lens,1.)*basis);
   float h=max(.001,r.y);
   vec3 sky=mix(vec3(.978,.964,.806),vec3(.256,.714,.982),smoothstep(-.07,.32,h));
   sky=mix(sky,vec3(.10,.37,.85),smoothstep(.26,.83,h));
   vec2 p=r.xz*2.2/(h+.14);p.x+=clock*.046;
   float a=noise(p)+.49*noise(p*2.12)+.25*noise(p*4.34)+.09*noise(p*9.3);
   float cloud=smoothstep(.82,1.08,a);
   sky=mix(sky,mix(vec3(.94,.973,1.),vec3(1.,.979,.918),smoothstep(1.,1.12,a)),cloud*.95);
   float sun=max(0.,dot(r,normalize(vec3(-.48,.31,-.87))));
   sky+=vec3(.47,.30,.097)*pow(sun,14.)+.68*pow(sun,245.);
   color=vec4(sky,1.);
 }`;
 function program(vert,frag){
    const p=gl.createProgram();
    for(const [type,code] of [[gl.VERTEX_SHADER,vert],[gl.FRAGMENT_SHADER,frag]]){
      const s=gl.createShader(type);
      gl.shaderSource(s,code);gl.compileShader(s);gl.attachShader(p,s);
      if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
    }
    gl.linkProgram(p);
    if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));
    return {p,...Object.fromEntries(["eye","basis","lens","clock","auraField","cutaway"].map(k=>[k,gl.getUniformLocation(p,k)]))};
 }
 const prog=program(vertex,fragment),sky=program(skyV,skyF);
 function batch(){
   const vao=gl.createVertexArray(),buf=gl.createBuffer();
   gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buf);
   [3,3,3,1].forEach((n,i)=>{gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,n,gl.FLOAT,false,40,i*12)});
   return {vao,buf};
 }
 const solid=batch(),live=batch(),trans=batch();
 let data=new Float32Array(1024*1024),index=0;
 function send(b,usage){
    gl.bindVertexArray(b.vao);gl.bindBuffer(gl.ARRAY_BUFFER,b.buf);
    gl.bufferData(gl.ARRAY_BUFFER,data.subarray(0,index),usage);b.count=index/10;index=0;
 }
 const colors={};
 function rgb(c){
    if(typeof c!=="number")return c;
    return colors[c]??(colors[c]=[(c>>16)/255,((c>>8)&255)/255,(c&255)/255]);
 }
 function shade(c,f){return rgb(c).map(v=>v*f)}
 function put(p,c,n,k){
    if(index+10>=data.length){let b=new Float32Array(data.length*2);b.set(data);data=b}
    c=rgb(c);
    for(let a of [p,c,n]){data[index++]=a[0];data[index++]=a[1];data[index++]=a[2]}
    data[index++]=k;
 }
 const plus=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]];
 const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
 const shift=(p,a,t)=>[p[0]+a[0]*t,p[1]+a[1]*t,p[2]+a[2]*t];
 const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
 const unit=p=>{const f=Math.hypot(...p)||1;return p.map(x=>x/f)};
 const up=[0,1,0],{cos,sin}=Math;
 function tri(a,b,c,t,k=1,n){
    n=n||unit(cross(sub(b,a),sub(c,a)));
    put(a,t,n,k);put(b,t,n,k);put(c,t,n,k)
 }
 function quad(a,b,c,d,t,k=1,n){
    n=n||unit(cross(sub(b,a),sub(c,a)));
    tri(a,b,c,t,k,n);tri(a,c,d,t,k,n);
 }
 function tube(a,b,r,R,c,n=7,k=1){
    const axis=unit(sub(b,a)), u=unit(cross(axis,Math.abs(axis[1])>.93?[1,0,0]:up)), v=cross(axis,u);
    function at(i){return plus(u.map(t=>t*cos(i)),v.map(t=>t*sin(i)))}
    let d=at(0);
    for(let j=1;j<=n;j++){
       let e=at(TAU*j/n);
       quad(shift(a,d,r),shift(a,e,r),shift(b,e,R),shift(b,d,R),c,k,unit(plus(e,d)));
       if(R>0)tri(b,shift(b,d,R),shift(b,e,R),c,k,axis);
       d=e;
    }
 }
 function ball(x,y,z,w,h,d,c,n=7,m=5,k=1,tilt=0){
    let rows=[];
    for(let i=0;i<=m;i++){
      const b=Math.PI*(i/m-.5),v=sin(b),q=cos(b),row=[];
      let scale=k===5?1-.19*v:1;
      for(let j=0;j<n;j++){
        const a=j*TAU/n+(k===3||k===1?i%2*.35:0);
        const u=q*cos(a),t=q*sin(a);
        const p=[x+w*u*scale+v*tilt,y+h*v,z+d*t*scale];
        row.push([p,[u,v,t]]);
      }
      if(i)for(let j=0;j<n;j++){
        let l=(j+1)%n;
        const p=rows[j],q=rows[l],r=row[l],s=row[j];
        if(k===1){
          const tint=shade(c,.79+.29*i/m+.035*random());
          if(i>1)tri(p[0],r[0],q[0],tint,k);
          if(i<m)tri(s[0],r[0],p[0],tint,k);
        }else{
          for(const v of [p,r,q,s,r,p])put(v[0],c,v[1],k);
        }
      }
      rows=row;
    }
 }
 let seed=129245;
 function random(){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
 function pick(arr){return arr[Math.floor(random()*arr.length)]}
 const circle=(x,y,z,r,a)=>[x+r*sin(a),y,z+r*cos(a)];
 function ring(x,z,y,r,w,c,k=6,n=56){
    for(let i=0;i<n;i++){
      let a=i*TAU/n,b=(i+1)*TAU/n;
      quad(circle(x,y,z,r,a),circle(x,y,z,r,b),circle(x,y,z,r-w,b),circle(x,y,z,r-w,a),c,k,up);
    }
 }
 function box(x,y,z,w,h,d,c,k=1){
   const points=i=>[x+(i&1?w:-w)*.5,y+(i&2?h:-h)*.5,z+(i&4?d:-d)*.5];
   for(let [a,b,u,v,n] of [[0,1,5,4,[0,-1,0]],[2,3,7,6,up],[0,2,3,1,[0,0,-1]],[4,5,7,6,[0,0,1]],[0,4,6,2,[-1,0,0]],[1,3,7,5,[1,0,0]]]){
     quad(points(a),points(b),points(u),points(v),c,k,n)
   }
 }
 // Pale stone terrace, tidewater and distant mountain ranges.
 quad([-185,-3,-185],[185,-3,-185],[185,-3,185],[-185,-3,185],0x16cbb9,4,up);
 tube([0,-4,0],[0,0,0],16.7,15.6,0x55777e,80,0);
 for(let j=0;j<36;j++){
    let a=j*2.4,d=33+random()*51, h=3+random()*11;
    let x=sin(a)*d,z=cos(a)*d;
    let w=4+random()*8;
    ball(x,-3,z,w,h,w*.81,pick([0x5983ad,0x479394,0x579b9c]),8,7,1,random()*5);
    ball(x,h*.68-3,z,w*.7,h*.326,w*.64,0x64aea3,7,5,1,random()*3);
 }
 for(let i=0;i<12;i++){
    const a=TAU*(i+.45)/12,d=22+random()*9,x=sin(a)*d,z=cos(a)*d,h=1.4+random()*3;
    tube([x,-4,z],[x,h,z],4.6,2.4,0x517081,9);
    ball(x,h,z,2.8,.9,2.9,0x8cd854,8,5);
    for(let q=0;q<4;q++){
      let X=x-1.65+random()*3.3,Z=z-1.65+random()*3.3;
      for(let k=0;k<3;k++)tube([X,h+.43+k*.68,Z],[X,h+2.3+k*.7,Z],1-k*.22,.04,0x248580,6);
    }
    if(i%3===1)quad([x-1,h,z+2.37],[x+1,h,z+2.37],[x+1,-3,z+3],[x-1,-3,z+3],0x7ed7fa,9,up)
 }
 // Raised shrine with lacquered columns, curved tile eaves and a gilded ridge.
 function pavilion(x,y,z,f){
    const pt=(a,b,d)=>[x+a*f,y+b*f,z+d*f];
    const block=(a,b,d,w,h,l,c)=>box(...pt(a,b,d),w*f,h*f,l*f,c);
    const post=(a,b,w,h,c,r=6)=>tube(pt(a,b[0],b[2]),pt(a,b[1],b[2]),w*f,h*f,c,r);
    const red=0xb33832,amber=0xffc169,blue=0x254968;
    for(let j=0;j<6;j++)block(0,.09+j*.17,0,8-j*.38,.19,5.6-j*.46,j%2?0xcbd7d4:0xa1b9c6);
    for(let i of [-1,1]){
      for(let d of [-1,1]){
        let a=i*2.5;
        post(a,[1,4.66,d],.20,.16,red,10);
        for(let b of [1,1.38,3.68,4.14])post(a,[b,b+.12,d],.25,.23,amber);
        post(a,[1.06,1.39,d],.24,.21,blue);
        tube(pt(a,3.54,d),pt(a-i*.83,4.31,d),.102*f,.11*f,red,6);
        block(0,3.94,d,7.1,.16,.23,red);
        block(0,4.45,d,7.66,.28,.32,red);
        block(0,4.27,d,7.58,.065,.36,amber)
      }
      block(3.05*i,4.63,0,.3,.23,4.45,red);
      for(let j=0;j<3;j++){
        let a=i*(2.49+j*.27);
        block(a,4.25+j*.22,0,.4,.26,2.96+j*.38,j%2?0x259589:0xde4c37)
      }
      for(let j=0;j<2;j++){
        const X=i*(3.48-.49*j),Y=3.36-.47*j;
        post(X,[Y+.23,4.6,1.1],.022,.022,amber);
        ball(...pt(X,Y,1.1),.265*f,.334*f,.265*f,0xff5745,10,6,6);
        for(let y0 of [-.29,.29])post(X,[Y+y0-.05,Y+y0+.05,1.1],.16,.16,amber);
        post(X,[Y-.77,Y-.33,1.1],.05,.02,red);
      }
    }
    block(0,4.16,1.26,1.44,.88,.2,amber);block(0,4.16,1.39,1.32,.77,.12,blue);
    for(let j=0;j<6;j++){
      let a=j*TAU/6;
      ball(...pt(sin(a)*.21,4.16+cos(a)*.21,1.48),.096*f,.096*f,.06*f,0xffed9e,5,3,6)
    }
    for(let d of [-1,1]){
      const at=(s,t)=>pt(s*(3.42+1.05*t),6.22-2*t+.64*t*t+.55*s**4*(.27+t),d*2.42*t);
      for(let j=-20;j<20;j++){
        let s=j/20,e=s+.05;
        for(let k=0;k<5;k++){
          let t=k/5,u=t+.2;
          quad(at(s,t),at(e,t),at(e,u),at(s,u),k%2?0x27617c:0x234968,1,[0,.7,d*.71]);
          tube(at(s,t),at(s,u),.049*f,.06*f,j%2?0x48889c:0x387497,4);
        }
        tube(at(s,1),at(e,1),.092*f,.092*f,amber,5);
        tube(at(s,0),at(e,0),.142*f,.142*f,blue,5);
      }
      for(let s of [-1,1]){
        let a=at(s,0);tube(a,shift(a,up,.74*f),.165*f,.01,amber,7);
        tube(at(s,1),shift(at(s,1),up,.41*f),.092*f,0,amber);
      }
    }
 }
 pavilion(0,0,-15.3,1.09);pavilion(-22,2.6,7,.93);pavilion(22,3,-9,.75);
 // Cherry trees, built from forked tapering limbs and overlapping blossom sprays.
 function cherry(x,z,f){
    const point=(a,b,d)=>[x+a*f,b*f,z+d*f];
    const wood=0x663951;
    tube(point(0,-.28,0),point(-.42,2,.18),.62*f,.38*f,wood);
    for(let j=0;j<6;j++){
      const a=j*2.4,l=1.45+random()*1.73, h=2.93+random()*1.86;
      const b=point(cos(a)*l*.365,2.3+random(),sin(a)*l*.38);
      const tip=point(cos(a)*l,h,sin(a)*l);
      tube(point(-.42,1.8,.18),b,.326*f,.21*f,wood,6);tube(b,tip,.211*f,.066*f,wood,6);
      for(let k=0;k<4;k++){
         const tx=tip[0]+(random()-.5)*2*f,ty=tip[1]+random()*1.24*f,tz=tip[2]+(random()-.5)*2*f;
         let w=(.93+random()*.97)*f;
         ball(tx,ty,tz,w,w*.63,w*.86,pick([0xff77a9,0xff94bb,0xffb5c8,0xffc9d0]),7,5,3);
         for(let q=0;q<7;q++){
           let angle=random()*TAU,r=w*(.62+random()*.47);
           let X=tx+sin(angle)*r,Z=tz+cos(angle)*r,Y=ty+(random()-.49)*w;
           const c=pick([0xffced9,0xff8dbd,0xffe6df,0xffb7cd]);
           ball(X,Y,Z,w*.31,w*.24,w*.33,c,4,3,3)
         }
      }
    }
 }
 for(let [x,z,f] of [[-10,-10,1.24],[11,-9,1.17],[15,4,1.28],[-14,2,1.05],[-7,13,1.32],[8,13,1.18]])cherry(x,z,f);
 function lantern(x,z){
    const rock=0x577083;
    tube([x,0,z],[x,.19,z],.43,.34,rock,6);
    tube([x,.16,z],[x,1,z],.214,.146,0x899ca3,6);
    tube([x,.92,z],[x,1.08,z],.33,.38,rock,6);
    tube([x,1.08,z],[x,1.54,z],.234,.245,0xffed99,6,6);
    for(let i=0;i<6;i++){
      const a=TAU*i/6;
      tube(circle(x,1,z,.24,a),circle(x,1.61,z,.24,a),.037,.037,rock,4)
    }
    tube([x,1.53,z],[x,1.84,z],.49,.13,rock,6);
    ball(x,1.92,z,.105,.165,.105,0xffc454,6,4)
 }
 for(let i=0;i<26;i++){
    const a=(i+.5)*TAU/26,x=sin(a)*14.66,z=cos(a)*14.66;
    if(z<0&&Math.abs(x)<3.0)continue;
    if(i%3===0||z<-13)lantern(x,z);
    else{
      for(let j=0;j<4;j++){
         const w=random()*.97+.37;
         ball(x+random()*2-1,.22,z+random()*1.5-.6,w,w*(.66+random()*.53),w,pick([0x788da6,0x749799,0x476988]),6,4);
         ball(x+random()*2-1,.35,z+random()*1.5-1,w,.58*w,w*.91,pick([0x54bb57,0x91ce43,0x37a964]),7,4,3)
      }
    }
 }
 // Meadow blades and flower clusters. Leave the inner inlaid stone floor clear.
 for(let j=0;j<4300;j++){
    const a=random()*TAU,r=7.18+random()*8.33,x=sin(a)*r,z=cos(a)*r;
    const c=pick([0x69bf4c,0x6ccc48,0xc3ea62,0xb2dd55,0x57c162]);
    for(let k=0;k<4;k++){
      let h=.055+random()*.21,X=x+random()*.26,Z=z+random()*.25;
      tri([X,0,Z],[X+.07,0,Z+.046],[X+.18*random()-.035,h,Z],c,2,up)
    }
    if(j%6===0){
      let color=pick([0xfffaf2,0xffa8d2,0xffcd56,0xfa74c4,0xb992ff]);
      for(let q=0;q<3;q++){
        const X=x+random()*.49,Z=z+random()*.49,h=.11+random()*.19;
        for(let k=0;k<5;k++){
          let a=TAU*k/5+q;
          const pt=[X,h,Z],p=circle(X,h+.052,Z,.058,a);
          quad(pt,circle(X,h+.052,Z,.046,a-.56),p,circle(X,h+.049,Z,.046,a+.56),color,6,up);
        }
        tri([X-.022,h+.036,Z],[X+.022,h+.036,Z],[X,h+.057,Z+.02],0xffdb74,6,up)
      }
    }
 }
 for(let j=0;j<1200;j++){
    let a=random()*TAU,r=Math.sqrt(random())*14,x=r*sin(a),z=r*cos(a);
    tri([x,.009,z],[x+.064,.01,z+.045],[x+.016,.009,z+.096],pick([0xffc0d4,0xffeef1,0xff94b1]),6,up)
 }
 send(solid,gl.STATIC_DRAW);
 const jelly=[0x28c7f1,0xff637a,0x9371ff,0xff9e30];
 function slime(e,t,id){
    const f=e.size,x=e.x,z=e.z,a=e.face;
    const recoil=e.flash?Math.sin((9-e.flash)*.74)*e.flash/8:0;
    const squash=-.22*recoil+(e.mode==="warn"?-.29:e.mode==="air"?.19:e.stun?-.17:.067*sin(6*t+id));
    const w=f*.59*(1-squash*.54),h=.51*f*(1+squash),y=.962*h+e.y;
    let c=e.flash>4?0xffedd1:jelly[e.color];
    ball(x,y,z,w,h,w,c,mobile?14:20,mobile?10:14,5);
    const pt=(r,b,d)=>[x+cos(a)*r*w+sin(a)*d*w,y+b*h,z-sin(a)*r*w+cos(a)*d*w];
    for(let s of [-1,1]){
      const v=e.mode==="warn"||e.stun?.045:.201;
      ball(...pt(s*.318,.027,.95),w*.096,v*h,w*.096,0x172650,8,6,6);
      if(v>.1)ball(...pt(s*.318,.115,1.024),w*.041,.045*h,w*.041,0xfffceb,6,4,6);
      ball(...pt(s*.49,-.155,.885),w*.111,h*.063,w*.093,0xffabb4,7,4,6);
      if(!e.boss){
        ball(...pt(.17*s,.979,0),.13*w,.237*h,.137*w,s>0?0x80f490:0xd4ff77,7,5,6,s*.118*w);
      }
    }
    ball(...pt(0,-.14,1.014),w*.078,.053*h,w*.061,0x343264,6,4,6);
    if(e.boss){
      const Y=y+.88*h;
      tube([x,Y,z],[x,Y+.27,z],w*.51,w*.61,0xffac25,10);
      for(let j=0;j<7;j++){
        const tip=circle(x,Y+.56,z,w*.58,j*TAU/7);
        tube(shift(tip,up,-.32),tip,.19,.035,0xffe479,5);
        ball(...tip,.067,.074,.067,0xff655f,6,4,6)
      }
    }
 }
 function shadow(x,z,r){
    for(let j=1;j<=3;j++)ring(x,z,.012+j*.004,r*j/3,r*j/3,0x222841,7,16)
 }
 function configure(p,cam,t){
    gl.useProgram(p.p);
    gl.uniformMatrix3fv(p.basis,false,[0,1,2].flatMap(k=>[cam.right[k],cam.up[k],cam.forward[k]]));
    gl.uniform3fv(p.eye,cam.eye);gl.uniform2f(p.lens,cam.fx,cam.fy);gl.uniform1f(p.clock,t)
 }
  // Depth-tested sheets of wind and unfurling lotus blades.
 function bloomMesh(g,t,swirl){
   const p=g.hero;
   const ultimate=g.move==="Bloom";
   if(!ultimate&&g.move!=="Gale"&&g.move!=="Spin")return;
   const u=clamp((g.tick-g.start)/timeline[g.move][0]);
   const impact=timeline[g.move][1]/timeline[g.move][0];
   const strength=clamp(u/impact)*clamp((1-u)*2.9);
   if(strength<.02)return;
   const center=(a,r,y)=>circle(p.x,y,p.z,r,a);
   const edgeColor=ultimate?0xffcb57:0x32eaff;
   const pulse=clamp((u-impact+.025)*2.3);
   if(ultimate){
      for(let j=0;j<12;j++){
        const spin=j*TAU/12+t*.48,alternate=j%2;
        const height=(alternate?1.88:3.38)*(1-.43*pulse)+.54*sin(u*15+j*.24);
        const bloom=(.71+3.82*(1-(1-pulse)**2))*(.94+.03*alternate);
        const fall=clamp((u-.61)*2.91);
        const at=(q,b)=>{
           let angle=spin+.124*sin(q*Math.PI)*b+.12*q*q;
           let r=.72+q*bloom+.17*Math.abs(b)*sin(q*Math.PI);
           const y=.03+(height*q*q+.36*Math.sin(Math.PI*q))*(1-fall)+fall*.42*q;
           return center(angle,r,y)
        };
        for(let k=0;k<9;k++){
           let q=k/9,v=q+1/9;
           for(let s of [-1,1]){
             quad(at(q,0),at(q,s),at(v,s),at(v,0),shade(alternate?0xff8eb2:0xffcb6b,strength*(.055+.285*v*v)),10,up);
             quad(at(q,s),at(q,.927*s),at(v,.927*s),at(v,s),shade(edgeColor,.68*strength),10,up);
           }
        }
      }
   }
   const n=ultimate?6:g.move==="Spin"?2:5;
   for(let j=0;j<n;j++){
      const angle=TAU*j/n+u*(ultimate?6:8);
      const width=ultimate?.19:.23;
      const at=(q,k)=>{
        const r=.73+(.82+.18*sin(angle+q))*q*(1.3+3.7*pulse);
        const a=angle+q*(ultimate?1.79:2.82);
        const lift=.09+j*.086+q*q*(.74+.53*sin(j*13.31))+.21*sin(u*8+q*2);
        return center(a,r,lift+k*width*Math.sin(q*Math.PI));
      };
      for(let i=0;i<26;i++){
         const q=i/26,v=q+1/26;
         quad(at(q,0),at(q,1),at(v,1),at(v,0),shade(edgeColor,.28*strength),10,up);
         quad(at(q,.87),at(q,1),at(v,1),at(v,.87),shade(0xfff9d9,.75*strength),10,up)
      }
   }
 }
 return function draw(g,cam,t,swirl){
    gl.disable(gl.CULL_FACE);gl.disable(gl.BLEND);
    gl.disable(gl.DEPTH_TEST);gl.depthMask(false);
    configure(sky,cam,t);gl.bindVertexArray(null);gl.drawArrays(gl.TRIANGLES,0,3);
    gl.enable(gl.DEPTH_TEST);gl.depthMask(true);
    configure(prog,cam,t);
    const p=g.hero,age=g.tick-g.start;
    const strength=g.move==="Bloom"?Math.min(1,.75+swirl)*clamp((72-age)/15):g.move==="Gale"?.74*clamp(age/11)*clamp((41-age)/12):0;
    gl.uniform4f(prog.auraField,p.x,p.z,strength,g.move==="Bloom"?1:0);
    const distance=Math.hypot(cam.eye[0]-p.x,cam.eye[1]-1.23,cam.eye[2]-p.z);
    gl.uniform1f(prog.cutaway,distance-.32);
    gl.bindVertexArray(solid.vao);gl.drawArrays(gl.TRIANGLES,0,solid.count);
    gl.uniform1f(prog.cutaway,0);
    g.enemies.forEach((e,i)=>slime(e,t,i));
    for(let e of g.hearts){
      const y=.42+sin(4*t)*.1;
      tube([e.x,y-.3,e.z],[e.x,y,e.z],.001,.166,0x00eba4,5,6);
      tube([e.x,y,e.z],[e.x,y+.24,e.z],.166,0,0xbbffac,5,6);
      ring(e.x,e.z,.046,.38,.047,0x7affab)
    }
    for(let i=1;i<230;i++){
       const x=15*sin(i*2.39996)+.76*sin(t+i),y=(i*.975-t*.68%8+8)%8,z=15*cos(i*7.333)+.9*sin(t*1.21+i);
       let r=.038+.024*cos(i);
       tri([x-r,y,z],[x+r,y+r,z+r],[x+r*cos(t*3+i),y+1.7*r*sin(t*2+i),z-r],i%5?0xffadc9:0xfffdef,6,up)
    }
    send(live,gl.DYNAMIC_DRAW);gl.drawArrays(gl.TRIANGLES,0,live.count);
    gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);gl.depthMask(false);
    shadow(p.x,p.z,.6);
    for(let e of g.enemies){
       shadow(e.x,e.z,e.size*.71);
       if(e.mode!=="idle"){
         let r=e.reach;
         ring(e.tx,e.tz,.02,r,r,0xff3134,8);
         ring(e.tx,e.tz,.034,r,.062,0xff4939);
         ring(e.tx,e.tz,.033,r*(e.mode==="warn"?e.age/(e.boss?55:37):1),.035,0xffb449)
       }
    }
    for(let e of g.pulses){
      ring(e.x,e.z,.073,e.r,.184,0xff6144);
      ring(e.x,e.z,.09,e.r+.09,.055,0xffeb8c)
    }
    send(trans,gl.DYNAMIC_DRAW);gl.drawArrays(gl.TRIANGLES,0,trans.count);
    bloomMesh(g,t,swirl);
    if(index){
       gl.blendFunc(gl.ONE,gl.ONE);
       send(trans,gl.DYNAMIC_DRAW);gl.drawArrays(gl.TRIANGLES,0,trans.count)
    }
 };
}

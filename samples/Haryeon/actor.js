// Haeon WebAssembly owns the scene, skeletal animation, cinematic cues, and camera.
// Ink and interference pass for its deformed, world-space draw lists.
async function actorLayer(){
 const mod=await Haeon({wasmBinary:raw(WASM)});
 const {game,run,init}=await prepare(mod,async name=>raw(FILES[name]));
 const surface=document.createElement('canvas');
 const gl=surface.getContext('webgl2',{antialias:true,alpha:true,premultipliedAlpha:true,preserveDrawingBuffer:true});
 if(!gl)throw Error('WebGL 2가 필요합니다.');
 const program=gl.createProgram();
 function shader(type,code){
    const sh=gl.createShader(type);gl.shaderSource(sh,code);gl.compileShader(sh);
    if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));
    gl.attachShader(program,sh)
 }
 shader(gl.VERTEX_SHADER,`#version 300 es
 precision highp float;
 layout(location=0)in vec3 p;
 layout(location=1)in vec3 norm;
 layout(location=2)in vec2 st;
 uniform vec3 eye;
 uniform mat3 axes,pose;
 uniform vec3 at;
 uniform vec2 fov;
 uniform float outline;
 out vec3 N,P;
 out vec2 uv;
 void main(){
    P=pose*p+at;
    N=normalize(pose*norm);
    uv=st;
    vec3 q=axes*(P-eye);
    float w=st.x==2.?0.0:(st.x>=5.?.00051:(st.x==4.?.00054:.00088));
    q+=outline*(axes*N)*w*min(1.75,.82+q.z*.24);
    gl_Position=vec4(q.xy/fov,1.001*q.z-.022,q.z);
 }`);
 shader(gl.FRAGMENT_SHADER,`#version 300 es
 precision highp float;
 in vec3 P,N;
 in vec2 uv;
 uniform vec3 eye,base;
 uniform sampler2D paint;
 uniform int family;
 uniform float outline,clock;
 out vec4 pixel;
 void main(){
   vec3 n=normalize(N),v=normalize(eye-P);
   if(outline>.5){if(uv.x==2.)discard;pixel=vec4(family==2?vec3(.30,.12,.18):family==1?vec3(.109,.084,.198):base*.26+vec3(.048,.019,.075),1.);return;}
   if(dot(v,n)<0.)n=-n;
   float d=dot(n,normalize(vec3(-.48,.74,.48)));
   float e=clamp(dot(n,v),0.,1.);
   float l=.57*smoothstep(-.09,.034,d)+.43*smoothstep(-.42,.68,d);
   float spec=dot(n,normalize(v+vec3(-.54,.75,.4)));
   vec3 a=pow(max(base,vec3(.0001)),vec3(.454545));
   vec3 printColor=texture(paint,uv,family==2?-1.12:-.62).rgb;
   if(family!=0)a=printColor;
   if(family==2){
     vec3 skinShadow=mix(vec3(.835,.66,.72),vec3(1.),smoothstep(-.64,-.13,d));
     vec3 c=a*mix(skinShadow,vec3(1.),smoothstep(.25,.69,e));
     vec2 q=vec2(abs(uv.x-.5),uv.y);
     vec2 cheek=(q-vec2(.334,.402))*vec2(6.7,16.);
     float flush=exp(-dot(cheek,cheek));
     c=mix(c,vec3(1.,.48,.445),flush*.238);
     float blush=sin(288.*(q.x-q.y*.46));
     c-=vec3(0.,.064,.057)*flush*pow(max(0.,blush),6.);
     float lip=length((q-vec2(0.,.77))*vec2(9.,20.));
     c=mix(c,vec3(.993,.664,.62),.14*exp(-lip*lip));
     c+=.038*vec3(.62,1.,.97)*smoothstep(.49,.69,uv.y)*smoothstep(.16,.26,q.x)*smoothstep(.36,.54,a.b);
     c+=vec3(.088,.099,.15)*pow(1.-e,4.);
     pixel=vec4(c,1.);return;
   }
   vec3 shadow=a*vec3(.644,.625,.816)+vec3(.015,.019,.049);
   vec3 c=mix(shadow,a,l)*(.962+.12*d)+.046*a*smoothstep(.72,.79,d);
   float rim=pow(1.-e,3.5)*(uv.x==4.?.31:1.);
   vec3 glint=mix(vec3(.08,.6,.97),vec3(1.,.68,.31),smoothstep(-.1,.4,-n.x));
   if(family==1){
     c*=.997+.02*sin(22.*uv.y);
     float metallic=smoothstep(.12,.36,a.r-a.b)*smoothstep(.51,.9,a.r);
     c+=metallic*vec3(.47,.29,.12)*smoothstep(.51,.93,spec);
   }else if(uv.x==4.){
     c=mix(a*vec3(.941,.632,.674),a,.47*smoothstep(-.57,.62,d)+.53*smoothstep(-.17,.015,d));
     c+=vec3(.025,.013,.005)*smoothstep(.46,.71,d);
     c=mix(c,vec3(.85,.36,.318),.159*pow(1.-e,1.4));
   } else if(uv.x>=7.){
     float strand=fract(uv.x)/.90;
     float t=uv.y;
     float ombre=smoothstep(.18,.89,t)*step(8.,uv.x);
     float line=(sin(strand*72.)+sin(strand*118.+t*3.)*.56+sin(strand*26.))*smoothstep(.001,.028,1.-fwidth(strand)*19.);
     float volume=pow(max(0.,1.-abs(2.*strand-1.)),.69);
     vec3 fibre=mix(a,vec3(.049,.61,.69)+.11*l,ombre*(uv.x>9.?.99:.87));
     c=fibre*(.59+.38*l+.17*volume+.048*line)+vec3(.012,.008,.052);
     float h=dot(n,normalize(vec3(-.12,.98,.10)))+.027*line;
     float satin=smoothstep(.24,.44,h)*(1.-smoothstep(.46,.58,h));
     c+=vec3(.108,.096,.159)*(satin+.67*smoothstep(.59,.92,spec))*(.39+.61*e);
     c+=vec3(.018,.103,.124)*ombre*(1.+l);
     c+=vec3(.037,.03,.072)*volume*max(d,0.)+.105*pow(max(0.,spec),24.);
     c+=.054*vec3(.9,.7,1.)*smoothstep(.879,.929,cos(59.*strand))*satin;
   } else if(uv.x==5.){
     float h=dot(n,normalize(vec3(.09,.97,.055)));
     c+=vec3(.092,.095,.178)*(smoothstep(.1,.39,h)-smoothstep(.42,.57,h))*(.37+.63*e);
     c+=vec3(.09,.064,.114)*smoothstep(.67,.98,spec);
     c+=vec3(.019,.024,.061)*l;
     c+=vec3(.13,.23,.33)*smoothstep(.4,.93,-n.y)*(1.-smoothstep(.7,1.6,P.y));
     c+=vec3(.079,.089,.14)*max(0.,n.y-.47);
   } else if(uv.x==1.){
     c=mix(a*vec3(.79,.57,.39),a*1.11,.5+.5*sin(11.*d+clock*.7));
     c+=.42*vec3(1.,.9,.58)*smoothstep(.79,.93,spec)+.25*rim;
   } else if(uv.x==3.){c=a*.98+vec3(.09,.16,.18)+.45*rim;}
   else if(uv.x==6.){c=mix(c,c*vec3(.56,1.03,1.15)+vec3(.04,.14,.23),uv.y*uv.y);}
   if(uv.x==2.)c=a;
   else c+=rim*glint*(uv.x>=7.?.44:.57)+.023*glint;
   pixel=vec4(c,1.);
 }`);
 gl.linkProgram(program);
 if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 gl.useProgram(program);
 let uniforms={};
 const loc=x=>uniforms[x]??(uniforms[x]=gl.getUniformLocation(program,x));
 const images=new Map();
 for(let m of init.materials){
   if(!m.albedo||images.has(m.albedo))continue;
   const [p,n]=init.embedded[m.albedo];
   const bmp=await createImageBitmap(new Blob([mod.HEAPU8.slice(p,p+n)],{type:"image/png"}),{premultiplyAlpha:"none"});
   const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);
   gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,bmp);gl.generateMipmap(gl.TEXTURE_2D);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
   images.set(m.albedo,tex);bmp.close()
 }
 gl.uniform1i(loc("paint"),0);
 let cache={},tick=0,frame=null;
 function scene(t,preview=false){
    let target=Math.round(t*60);
    if(preview)target=684;
    if(target<tick){run({op:"reset"});tick=0;frame=null;}
    if(target!==tick){run({op:"step",frames:target-tick});tick=target;frame=null;}
    if(!frame)frame=run({op:"draw",aspect:16/9,height:1080});
    return frame
 }
 function paint(r,w,h,inspect){
    if(surface.width!==w||surface.height!==h){surface.width=w;surface.height=h}
    gl.viewport(0,0,w,h);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);
    let {eye,forward,up,right,fov}=r;
    if(inspect){
      const {a,b,d,y}=inspect,c=Math.cos(a),s=Math.sin(a),v=Math.sin(b),u=Math.cos(b);
      eye=[(inspect.x||0)+d*s*u,y+d*v,(inspect.z||0)+d*c*u];forward=[-s*u,-v,-c*u];right=[c,0,-s];up=[-s*v,u,-c*v];
      fov=39;
    }
    const ty=Math.tan(fov*Math.PI/360);
    gl.uniform2f(loc('fov'),ty*w/h,ty);gl.uniform1f(loc('clock'),r.frame/60);
    gl.uniformMatrix3fv(loc('axes'),false,[0,1,2].flatMap(k=>[right[k],up[k],forward[k]]));
    gl.uniform3fv(loc('eye'),eye);
    const bytes=mod.HEAPU8;
    function bind(id){
        const [version,p,n,i,m,skinned]=r.meshes[id];
        let b=cache[id];
        if(!b){
           b=cache[id]={vao:gl.createVertexArray(),vb:gl.createBuffer()};
           gl.bindVertexArray(b.vao);
           gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,bytes.subarray(i,i+4*m),gl.STATIC_DRAW);
           gl.bindBuffer(gl.ARRAY_BUFFER,b.vb);
           [3,3,2].forEach((sz,k)=>{gl.vertexAttribPointer(k,sz,gl.FLOAT,false,32,k*12);gl.enableVertexAttribArray(k)});
        }
        gl.bindVertexArray(b.vao);
        if(b.tick!==r.frame){
           gl.bindBuffer(gl.ARRAY_BUFFER,b.vb);
           gl.bufferData(gl.ARRAY_BUFFER,bytes.subarray(p,p+32*n),gl.DYNAMIC_DRAW);
           b.tick=r.frame;
        }
        return m;
    }
    for(let outline=1;outline>=0;--outline){
      gl.uniform1f(loc('outline'),outline);
      if(outline){gl.enable(gl.CULL_FACE);gl.cullFace(gl.FRONT)}else gl.disable(gl.CULL_FACE);
      for(const [id,mat,p,count] of r.draw){
        const n=bind(id),material=init.materials[mat];gl.uniform3fv(loc('base'),material.base);
        gl.uniform1i(loc("family"),material.albedo?(material.rough>.50?2:1):0);
        if(material.albedo)gl.bindTexture(gl.TEXTURE_2D,images.get(material.albedo));
        for(let j=0;j<count;j++){
           const tx=new Float32Array(bytes.buffer,p+j*48,12);
           gl.uniformMatrix3fv(loc('pose'),false,tx.subarray(0,9));gl.uniform3fv(loc('at'),tx.subarray(9,12));
           gl.drawElements(gl.TRIANGLES,n,gl.UNSIGNED_INT,0);
        }
      }
    }
    return surface;
 }
 return {scene,paint,run,gl,game}
}

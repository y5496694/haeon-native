// Haeon WebAssembly owns the scene, skeletal animation, cinematic cues, and camera.
// Ink and interference pass for its deformed, world-space draw lists.
async function actorLayer(field){
 const mod=await Haeon({wasmBinary:field ? field.wasm : raw(WASM)});
 const {game,run,init}=await prepare(mod,field ? field.load : async name=>raw(FILES[name]));
 const surface=field?.canvas || document.createElement('canvas');
 const gl=surface.getContext('webgl2',{antialias:!field?.mobile,alpha:true,premultipliedAlpha:true,preserveDrawingBuffer:!field});
 if(!gl)throw Error('WebGL 2가 필요합니다.');
 const program=gl.createProgram();
 function shader(type,code,target=program){
    const sh=gl.createShader(type);gl.shaderSource(sh,code);gl.compileShader(sh);
    if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));
    gl.attachShader(target,sh)
 }
// Track shadows in world space. Use the same skinned vertex buffers for both passes.
 const keySpace=`
 vec3 toLight(vec3 p) {
   vec3 k=normalize(vec3(-.42,.75,.59));
   vec3 x=normalize(vec3(k.z,0.,-k.x));
   vec3 y=cross(k,x);
   vec3 r=p-vec3(.04,1.09,0.);
   return vec3(dot(x,r)/1.45,dot(y,r)/1.43,-dot(k,r)/1.86);
 }`;
 const penumbra=gl.createProgram();
 shader(gl.VERTEX_SHADER,`#version 300 es
 precision highp float;
 layout(location=0) in vec3 p;
 uniform mat3 pose;
 uniform vec3 at;
 ${keySpace}
 void main(){gl_Position=vec4(toLight(pose*p+at),1.);}
 `,penumbra);
 shader(gl.FRAGMENT_SHADER,`#version 300 es
 precision highp float;
 void main(){}
 `,penumbra);
 gl.linkProgram(penumbra);
 if(!gl.getProgramParameter(penumbra,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(penumbra));
 const lightPose=gl.getUniformLocation(penumbra,'pose'),lightAt=gl.getUniformLocation(penumbra,'at');
 const resolution=field ? (field.mobile ? 512 : 1024) : gl.getParameter(gl.MAX_TEXTURE_SIZE)>=2048 ? 2048 : 1024;
 const depthMap=gl.createTexture(), lightBuffer=gl.createFramebuffer();
 gl.activeTexture(gl.TEXTURE1);
 gl.bindTexture(gl.TEXTURE_2D,depthMap);
 gl.texStorage2D(gl.TEXTURE_2D,1,gl.DEPTH_COMPONENT24,resolution,resolution);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_MODE,gl.COMPARE_REF_TO_TEXTURE);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_COMPARE_FUNC,gl.LEQUAL);
 gl.bindFramebuffer(gl.FRAMEBUFFER,lightBuffer);
 gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.TEXTURE_2D,depthMap,0);
 gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE);
 if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('그림자 버퍼를 만들 수 없습니다.');
 gl.bindFramebuffer(gl.FRAMEBUFFER,null);
 gl.activeTexture(gl.TEXTURE0);
 let shadowFrame;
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
    gl_Position=vec4(q.xy/fov,${field?'1.0004*q.z-.08':'1.001*q.z-.022'},q.z);
 }`);
 shader(gl.FRAGMENT_SHADER,`#version 300 es
 precision highp float;
 in vec3 P,N;
 in vec2 uv;
 uniform vec3 eye,base;
 uniform sampler2D paint;
 uniform int family;
 uniform float outline,clock,radiance;
 uniform highp sampler2DShadow occlusion;
 ${keySpace}
 float shade(vec3 p,vec3 n,float d){
    vec3 s=toLight(p+n*(d>.0?.00084:-.00084))*.5+.5;
    if(any(greaterThan(abs(s-.5),vec3(.499))))return 0.;
    vec2 dd=1.16/vec2(textureSize(occlusion,0));
    float k=s.z-.00032-.00029*(1.-abs(d));
    float visible=0.;
    for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)
       visible+=texture(occlusion,vec3(s.xy+dd*vec2(i,j),k));
    return 1.-visible/9.;
 }
 out vec4 pixel;
 void main(){
   vec3 n=normalize(N),v=normalize(eye-P);
   if(outline>.5){if(uv.x==2.)discard;pixel=vec4(family==2?vec3(.30,.12,.18):family==1?vec3(.109,.084,.198):base*.26+vec3(.048,.019,.075),1.);return;}
   if(dot(v,n)<0.)n=-n;
   float d=dot(n,normalize(vec3(-.42,.75,.59)));
   float blockage=shade(P,n,d);
   float e=clamp(dot(n,v),0.,1.);
   float l=.462*smoothstep(-.096,.059,d)+.538*smoothstep(-.44,.69,d);
   float spec=dot(n,normalize(v+vec3(-.54,.75,.4)));
   vec3 a=pow(max(base,vec3(.0001)),vec3(.454545));
   vec3 printColor=texture(paint,uv,family==2?-1.12:-.62).rgb;
   if(family!=0)a=printColor;
   if(family==2){
     vec3 skinShadow=mix(vec3(.835,.66,.72),vec3(1.),smoothstep(-.64,-.13,d));
     vec3 c=a*mix(skinShadow,vec3(1.),smoothstep(.25,.69,e));
     vec2 q=vec2(abs(uv.x-.5),uv.y);
     // Tint the iris by depth below the upper lid, leaving the catchlights clear.
     vec2 iris=(q-vec2(.236,.445))*vec2(13.1,14.8);
     float radial=length(iris);
     float light=smoothstep(.82,.98,min(a.g,a.b));
     vec3 jade=mix(vec3(.10,.056,.22),vec3(.054,.396,.561),smoothstep(-.77,.35,iris.y));
     jade=mix(jade,vec3(.42,1.,.86),smoothstep(.22,.79,iris.y));
     jade*=.68+.72*a.g;
     jade*=1.-.58*(1.-smoothstep(.23,.33,length(iris*vec2(1.08,.76))))-.34*smoothstep(.83,1.01,radial);
     c=mix(c,jade,.67*(1.-smoothstep(.90,1.03,radial))*(1.-light));
     vec2 spark=(iris-vec2(.45,-.23))*vec2(1.,1.18);
     float glare=(1.-smoothstep(.081,.146,length(spark)))+.33*(1.-smoothstep(.11,.33,length(spark)));
     vec2 dew=(iris-vec2(-.38,.47))*vec2(1.,1.65);
     c+=vec3(.66,.74,.75)*glare+vec3(.32,.31,.19)*(1.-smoothstep(.088,.194,length(dew)));
     c=mix(c,vec3(.111,.042,.101),.56*(1.-smoothstep(.32,.74,a.g))*smoothstep(.08,.15,q.x));
     vec2 cheek=(q-vec2(.306,.569))*vec2(6.8,15.);
     float flush=exp(-dot(cheek,cheek));
     c=mix(c,vec3(1.,.494,.407),flush*.31);
     float blush=sin(290.*(q.x+q.y*.58));
     c-=vec3(.006,.068,.066)*flush*pow(max(0.,blush),5.);
     vec2 bridge=(q-vec2(.009,.597))*vec2(35.,57.);
     c+=vec3(.096,.133,.176)*exp(-dot(bridge,bridge));
     vec2 nostril=(uv-vec2(.488,.637))*vec2(63.,36.);
     c-=vec3(.019,.122,.096)*exp(-dot(nostril,nostril));
     c+=vec3(.018,.011,.007)*smoothstep(.3,.81,e);
     c*=vec3(.994,.987,.969);
     c-=vec3(.024,.075,.081)*smoothstep(.20,.38,q.x)*smoothstep(.42,.62,1.-q.y);
     float lip=length((q-vec2(0.,.77))*vec2(9.,20.));
     c=mix(c,vec3(.993,.664,.62),.115*exp(-lip*lip));
     c+=.027*vec3(.62,1.,.97)*smoothstep(.49,.69,uv.y)*smoothstep(.16,.26,q.x)*smoothstep(.36,.54,a.b);
     c+=vec3(.088,.099,.15)*pow(1.-e,4.);
     float skin=smoothstep(.48,.81,a.r);
     float cheekLight=1.-smoothstep(.27,.67,uv.y);
     c*=mix(vec3(1.),vec3(.94,.741,.754),blockage*(.22+.57*skin)*(.30+.70*cheekLight));
     c+=vec3(.036,.064,.041)*smoothstep(.76,.95,spec)*(1.-blockage);
     pixel=vec4(c,1.);return;
   }
   vec3 shadow=a*vec3(.638,.592,.769)+vec3(.015,.019,.049);
   vec3 c=mix(shadow,a,l)*(.962+.12*d)+.046*a*smoothstep(.72,.79,d);
   float rim=pow(1.-e,3.5)*(uv.x==4.?.31:1.);
   vec3 glint=mix(vec3(.08,.6,.97),vec3(1.,.68,.31),smoothstep(-.1,.4,-n.x));
   if(family==1){
     c*=.961+.022*sin(22.*uv.y);
     c+=vec3(.07,.081,.135)*pow(max(0.,spec),8.)*(1.-.45*blockage);
     float metallic=smoothstep(.12,.36,a.r-a.b)*smoothstep(.51,.9,a.r);
     c+=metallic*vec3(.47,.29,.12)*smoothstep(.51,.93,spec);
   }else if(uv.x==4.){
     c=mix(a*vec3(.941,.632,.674),a,.82*smoothstep(-.51,.77,d)+.18*smoothstep(-.17,.015,d));
     c+=vec3(.022,.015,.013)*smoothstep(.46,.71,d);
     c=mix(c,vec3(.85,.36,.318), .191*pow(1.-e,1.4));
   } else if(uv.x>=7.){
     float strand=fract(uv.x)/.90;
     float t=uv.y;
     float wave=strand+.021*sin(7.*t+3.*strand);
     float f=1.-smoothstep(.012,.066,fwidth(wave));
     float brush=sin(wave*67.+t*3.)*.46+sin(wave*112.)*.31+sin(wave*22.)*.34;
     float fine=sin(wave*187.+t*6.)*(1.-smoothstep(.003,.022,fwidth(wave)));
     float volume=pow(max(.0001,sin(strand*3.141593)),.7);
     float lower=step(9.,uv.x);
     float ombre=smoothstep(.418-.236*lower,.944-.195*lower,t+.066*brush*f)*step(8.,uv.x);
     ombre*=.65+.35*lower+.22*smoothstep(.84,1.,t)*(1.-lower);
     float facing=.45+.55*e;
     vec3 night=a*vec3(.90,.90,.96)+vec3(.007,.004,.023);
     vec3 teal=mix(vec3(.012,.234,.333),vec3(.20,.85,.865),smoothstep(.45,.892,t)+.11*lower);
     vec3 fibre=mix(night,teal,ombre);
     c=fibre*(.53+.42*l+.21*volume+.169*brush*f+.074*fine);
     c+=vec3(.023,.047,.095)*smoothstep(.5,.94,t)*step(8.,uv.x);
     float h=dot(n,normalize(vec3(-.12,.98,.10)))+.058*brush*f+.022*fine;
     float satin=exp(-pow(abs(h-.48)*5.7,2.))+.52*exp(-pow(abs(h-.73)*14.,2.));
     vec3 gloss=mix(vec3(.225,.175,.27),vec3(.275,.314,.31),ombre);
     float pencil=smoothstep(.926,.991,cos(47.*wave))*f;
     c+=gloss*(satin*(.63+.32*brush*f+.22*fine)+.43*smoothstep(.84,.965,spec))*facing;
     c+=gloss*(.43+.97*pencil)*pow(max(0.,spec),19.);
     c+=gloss*(.49*pencil+.15*brush*f)*smoothstep(.36,.76,d);
     c+=vec3(.125,.104,.088)*smoothstep(.84,.96,t)*ombre;
       c+=vec3(.18,.132,.244)*smoothstep(.81,.97,h)*(.46+f*(.33*brush+.27*pencil))*(1.-ombre);
       c+=vec3(.051,.087,.126)*pow(1.-e,2.2)*smoothstep(-.15,.69,d);
   } else if(uv.x==5.){
     float h=dot(n,normalize(vec3(.09,.97,.055)));
     c+=vec3(.092,.095,.178)*(smoothstep(.1,.39,h)-smoothstep(.42,.57,h))*(.37+.63*e);
     c+=vec3(.09,.064,.114)*smoothstep(.67,.98,spec);
     c+=vec3(.019,.024,.061)*l;
     c+=vec3(.13,.23,.33)*smoothstep(.4,.93,-n.y)*(1.-smoothstep(.7,1.6,P.y));
     c+=vec3(.079,.089,.14)*max(0.,n.y-.47);
   } else if(uv.x==1.){
     c=mix(a*vec3(.71,.46,.32),a*1.12,.5+.5*sin(11.*d+clock*.7));
     c+=.42*vec3(1.,.9,.58)*smoothstep(.79,.93,spec)+.25*rim;
   } else if(uv.x==3.){c=a*.98+vec3(.09,.16,.18)+.45*rim;}
   else if(uv.x==6.){c=mix(c,c*vec3(.56,1.03,1.15)+vec3(.04,.14,.23),uv.y*uv.y);}
   if(uv.x==2.)c=a;
   else {
     vec3 tint=uv.x==4.?vec3(.956,.724,.716):uv.x>=7.?vec3(.611,.628,.771):vec3(.718,.665,.812);
     c*=mix(vec3(1.),tint,blockage);
     c+=rim*glint*(uv.x>=7.?.236:.42)+.013*glint;
     c+=vec3(.081,.038,.084)*max(n.y,0.)*smoothstep(.78,1.,spec)*(1.-blockage);
   }
   float edge=pow(1.-e,2.4);
   c+=radiance*(edge*mix(vec3(.22,.69,.83),vec3(.97,.54,.24),smoothstep(-.27,.16,n.x))+
      vec3(.063,.041,.091)*max(n.y,.0));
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
 gl.uniform1i(loc("occlusion"),1);
 gl.uniform1i(loc("paint"),0);
 let cache={},tick=0,frame=null;
 const forces={enabled:true,wind:[1,0,0]};
 function wind(opts={}){
   const stats=run({...opts,op:"wind",id:"Haryeon"});
   forces.enabled=stats.enabled;forces.wind=stats.wind;
   frame=null;
   return stats;
 }
 function scene(t,preview=false){
    let target=Math.round(t*60);
    if(preview)target=684;
    if(target<tick){run({op:"reset"});tick=0;wind(forces);}
    if(target!==tick){run({op:"step",frames:target-tick});tick=target;frame=null;}
    if(!frame)frame=run({op:"draw",aspect:16/9,height:1080});
    return frame
 }
 function paint(r,w,h,inspect,scenery){
    if(surface.width!==w||surface.height!==h){surface.width=w;surface.height=h}
    gl.viewport(0,0,w,h);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);
    if(scenery){
        scenery(gl);
        gl.useProgram(program);
        gl.disable(gl.BLEND);
        gl.disable(gl.CULL_FACE);
        gl.enable(gl.DEPTH_TEST);
        gl.depthMask(true);
        gl.depthFunc(gl.LEQUAL);
    }
    let {eye,forward,up,right,fov}=r;
    if(inspect){
      const {a,b,d,y}=inspect,c=Math.cos(a),s=Math.sin(a),v=Math.sin(b),u=Math.cos(b);
      eye=[(inspect.x||0)+d*s*u,y+d*v,(inspect.z||0)+d*c*u];forward=[-s*u,-v,-c*u];right=[c,0,-s];up=[-s*v,u,-c*v];
      fov=39;
    }
    const ty=Math.tan(fov*Math.PI/360);
    gl.uniform1f(loc('radiance'),r.radiance||0);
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
        if(b.source!==r){
           gl.bindBuffer(gl.ARRAY_BUFFER,b.vb);
           // Keep one allocation per skinned primitive across frames and passes.
           if(b.size!==32*n){
             gl.bufferData(gl.ARRAY_BUFFER,32*n,gl.DYNAMIC_DRAW);
             b.size=32*n;
           }
           gl.bufferSubData(gl.ARRAY_BUFFER,0,bytes,p,b.size);
           b.source=r;
        }
        return m;
    }
    if(r!==shadowFrame){
        gl.useProgram(penumbra);
        gl.bindFramebuffer(gl.FRAMEBUFFER,lightBuffer);
        gl.viewport(0,0,resolution,resolution);
        gl.disable(gl.CULL_FACE);
        gl.clear(gl.DEPTH_BUFFER_BIT);
        gl.enable(gl.POLYGON_OFFSET_FILL);
        gl.polygonOffset(1.08,2.);
        for(const [id,,p,count] of r.draw){
           const n=bind(id);
           for(let j=0;j<count;j++){
             const tx=new Float32Array(bytes.buffer,p+48*j,12);
             gl.uniformMatrix3fv(lightPose,false,tx.subarray(0,9));
             gl.uniform3fv(lightAt,tx.subarray(9,12));
             gl.drawElements(gl.TRIANGLES,n,gl.UNSIGNED_INT,0);
           }
        }
        gl.disable(gl.POLYGON_OFFSET_FILL);
        gl.bindFramebuffer(gl.FRAMEBUFFER,null);
        gl.viewport(0,0,w,h);
        gl.useProgram(program);
        shadowFrame=r;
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
 return {scene,paint,run,gl,game,wind}
}

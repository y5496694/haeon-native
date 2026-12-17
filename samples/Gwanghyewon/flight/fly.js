'use strict';
const $=id=>document.getElementById(id),canvas=$('canvas');
const mobile=matchMedia('(pointer:coarse)').matches||navigator.maxTouchPoints>0;
document.body.classList.toggle('touch',mobile);
const gl=canvas.getContext('webgl2',{antialias:!mobile,alpha:false,preserveDrawingBuffer:true,powerPreference:'high-performance'});
if(!gl)throw Error("WebGL 2를 지원하는 브라우저가 필요합니다.");
function bytes(name){
 const raw=atob(files[name]);let a=new Uint8Array(raw.length);
 for(let i=0;i<a.length;i++)a[i]=raw.charCodeAt(i);
 delete files[name];return a;
}
async function inflate(name){
 return new Response(new Blob([bytes(name)]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
}
const wasm=(await WebAssembly.instantiate(bytes('flight.wasm'))).instance.exports;
wasm._initialize();
const state=new Float32Array(wasm.memory.buffer,wasm.aircraft(),14);
let [height,schoolmesh,townmesh,grove,bands]=await Promise.all(['relief','school','village','trees','bands'].map(x=>inflate(x+'.gz')));
const relief=new Int16Array(height);
new Uint8Array(wasm.memory.buffer,wasm.height_buffer(),height.byteLength).set(new Uint8Array(height));
const wall1=bytes('school.hit'),wall2=bytes('village.hit'),count=(wall1.length+wall2.length)/28;
if(count>4096)throw Error('Invalid obstacles');
const rawmem=new Uint8Array(wasm.memory.buffer);
rawmem.set(wall1,wasm.body_buffer());rawmem.set(wall2,wasm.body_buffer()+wall1.length);
wasm.reset(0,count);
const T=gl.TEXTURE_2D,F=gl.FLOAT;
function compile(v,f){
 const program=gl.createProgram();
 for(const [type,source] of [[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){
   const shader=gl.createShader(type);gl.shaderSource(shader,source.trimStart());gl.compileShader(shader);
   if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
   gl.attachShader(program,shader);
 }
 gl.linkProgram(program);
 if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 return program;
}
const program=compile(terrainVertex,terrainFragment);
const skyProgram=compile(`#version 300 es
out vec2 v;
void main(){
 v=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
 gl_Position=vec4(v,1.,1.);
}`,`#version 300 es
precision highp float;
uniform sampler2D sky;
uniform vec3 light;
uniform float evening;
uniform mat3 axes;
uniform vec2 tanFov;
in vec2 v;
out vec4 pixel;
void main(){
 vec3 d=normalize(transpose(axes)*vec3(tanFov*v,1.));
 vec2 uv=vec2(.18+atan(d.x,-d.z)/6.283185,.5-asin(d.y)/3.14159);
 vec3 c=texture(sky,uv).rgb;
 float glow=max(0.,dot(d,light));
 vec3 tint=mix(vec3(.84,.87,.89),c,smoothstep(.0,.22,d.y));
 tint=mix(tint,tint*vec3(1.04,.756,.644)+vec3(.139,.03,.016)*(1.-smoothstep(.0,.62,d.y)),evening);
 pixel=vec4(tint+vec3(1.,.89,.66)*(.155*pow(glow,8.)+.55*pow(glow,120.)+1.3*pow(glow,1900.)),1);
}`);
const loc=(k,p=program)=>gl.getUniformLocation(p,k);
const aniso=gl.getExtension('EXT_texture_filter_anisotropic');
gl.useProgram(program);
function bindTex(name,unit){
 gl.activeTexture(gl.TEXTURE0+unit);
 let t=gl.createTexture();gl.bindTexture(T,t);
 gl.uniform1i(loc(name),unit);return t;
}
function tex(name,unit,pixels){
 bindTex(name,unit);
 if(unit===1)gl.texImage2D(T,0,gl.RGB8,1520,1520,0,gl.RGB,gl.UNSIGNED_BYTE,new Uint8Array(pixels));
 else gl.texImage2D(T,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
 gl.generateMipmap(T);gl.texParameteri(T,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
 if(aniso&&[2,3,5,6].includes(unit))gl.texParameterf(T,aniso.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(8,gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
}
const [sky,district,campus,trees,grit]=await Promise.all(['sky.jpg','map.jpg','campus.jpg','canopy.png','grit.jpg'].map(k=>createImageBitmap(new Blob([bytes(k)]),{premultiplyAlpha:"none"})));
tex('sky',0,sky);tex('surf',1,bands);tex('ground',2,district);tex('school',3,campus);tex('leaves',4,trees);tex('soil',5,grit);
const plate=document.createElement('canvas');plate.width=1536;plate.height=220;
let label=plate.getContext('2d');
label.fillStyle='#e4dece';label.fillRect(0,0,1536,220);
label.font='bold 149px "Malgun Gothic",sans-serif';label.textAlign="center";label.textBaseline="middle";
label.fillStyle='#15344e';label.shadowColor='#898071';label.shadowBlur=4;label.shadowOffsetY=6;
label.fillText("만 승 초 등 학 교",768,113);tex("signage",6,plate);
plate.width=plate.height=512;
label.fillStyle="#a1a5a7";label.fillRect(0,0,512,512);
label.fillStyle="#fff5d4";label.strokeStyle="#494842";label.lineWidth=10;label.beginPath();label.arc(256,256,247,0,6.284);label.fill();label.stroke();
label.translate(256,256);label.fillStyle="#594133";
for(let j=0;j<60;j++){label.rotate(Math.PI/30);if(j%5===0)label.fillRect(-6,-223,12,33);else label.fillRect(-2,-223,4,10);}
label.rotate(-Math.PI/3);label.fillRect(-9,-148,18,159);label.rotate(Math.PI*2/3);label.fillRect(-6,-187,12,198);
tex("clockface",9,plate);
const buffer=(target,array)=>{const b=gl.createBuffer();gl.bindBuffer(target,b);gl.bufferData(target,array,gl.STATIC_DRAW);return b};
function attr(id,n,type,norm,stride,offset,instanced=false){
 gl.enableVertexAttribArray(id);gl.vertexAttribPointer(id,n,type,norm,stride,offset);if(instanced)gl.vertexAttribDivisor(id,1)
}
function createMesh(data){
 let vao=gl.createVertexArray();gl.bindVertexArray(vao);
 let [nv,ni]=new Uint32Array(data,0,2);
 buffer(gl.ARRAY_BUFFER,new Uint8Array(data,8,nv*24));buffer(gl.ELEMENT_ARRAY_BUFFER,new Uint32Array(data,8+nv*24,ni));
 attr(0,3,F,false,24,0);attr(1,3,gl.BYTE,true,24,12);attr(2,1,gl.UNSIGNED_BYTE,false,24,15);attr(3,4,gl.UNSIGNED_BYTE,true,24,16);attr(4,2,gl.HALF_FLOAT,false,24,20);
 return ()=>{gl.bindVertexArray(vao);gl.drawElements(gl.TRIANGLES,ni,gl.UNSIGNED_INT,0)};
}
const schoolDraw=createMesh(schoolmesh),villageDraw=createMesh(townmesh);
function makeTerrain(){
 const off=[-512,-224,-124],s=[8,4,1],points=[],indices=[];
 for(let layer=0;layer<3;layer++){
   let a=off[layer],step=s[layer],n=1-2*a/step,start=points.length/6;
   for(let j=a;j<=-a;j+=step)for(let i=a;i<=-a;i+=step){
      let index=512+i+(512+j)*1025;
      let dx=(relief[index+1]-relief[index-1])/30||0,dz=(relief[index+1025]-relief[index-1025])/30||0;
      const idx=points.length/6;
      points.push(i*14.0625,relief[index]/30,j*14.0625,-dx,28.125,-dz);
      if(i>a&&j>a){
        const q=layer<2?-off[layer+1]:0;
        if(layer<2&&i<=q&&j<=q&&i>-q&&j>-q)continue;
        indices.push(idx-n-1,idx-1,idx,idx-n-1,idx,idx-n);
      }
   }
 }
 const vao=gl.createVertexArray();gl.bindVertexArray(vao);
 buffer(gl.ARRAY_BUFFER,new Float32Array(points));buffer(gl.ELEMENT_ARRAY_BUFFER,new Uint32Array(indices));
 attr(0,3,F,false,24,0);attr(1,3,F,false,24,12);
 return ()=>{gl.bindVertexArray(vao);gl.drawElements(gl.TRIANGLES,indices.length,gl.UNSIGNED_INT,0)};
}
const terrainDraw=makeTerrain();
let vegetation=gl.createVertexArray();gl.bindVertexArray(vegetation);buffer(gl.ARRAY_BUFFER,new Float32Array(grove));
attr(5,4,F,false,28,0,true);attr(6,3,F,false,28,16,true);
function scene(skipGround=false){
 gl.uniform1i(loc('kind'),0);schoolDraw();villageDraw();
 if(!skipGround){gl.uniform1i(loc('kind'),1);terrainDraw()}
 gl.uniform1i(loc('kind'),2);gl.bindVertexArray(vegetation);gl.drawArraysInstanced(gl.TRIANGLES,0,12,grove.byteLength/28);gl.bindVertexArray(null);
}
gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);
const shadow=compile(terrainVertex,`#version 300 es
precision highp float;
flat in int type;
in vec2 st;uniform sampler2D leaves;
void main(){if(type==7||((type==21||type==22)&&texture(leaves,st).a<.6))discard;}`);
let evening=0;
const shadows=[];
function bake(name,unit,span,res){
 if(shadows[unit])gl.deleteTexture(shadows[unit]);
 gl.useProgram(program);const tex=bindTex(name,unit);shadows[unit]=tex;
 gl.texImage2D(T,0,gl.DEPTH_COMPONENT24,res,res,0,gl.DEPTH_COMPONENT,gl.UNSIGNED_INT,null);
 gl.texParameteri(T,gl.TEXTURE_COMPARE_MODE,gl.COMPARE_REF_TO_TEXTURE);
 gl.texParameteri(T,gl.TEXTURE_COMPARE_FUNC,gl.LEQUAL);
 for(let mode of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(T,mode,gl.CLAMP_TO_EDGE);
 for(let mode of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(T,mode,gl.LINEAR);
 let fb=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,fb);
 gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,T,tex,0);
 gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE);
 if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error("Shadow buffer");
 gl.viewport(0,0,res,res);gl.clear(gl.DEPTH_BUFFER_BIT);
 gl.useProgram(shadow);gl.uniform1i(loc("leaves",shadow),4);gl.uniform1f(loc("shadowScale",shadow),span);
 gl.uniform1i(loc("kind",shadow),0);schoolDraw();villageDraw();
 gl.uniform1i(loc("kind",shadow),2);gl.bindVertexArray(vegetation);gl.drawArraysInstanced(gl.TRIANGLES,0,12,grove.byteLength/28);
 gl.bindVertexArray(null);gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.deleteFramebuffer(fb);
}
function lighting(value){
 evening=value;
 const l=value?[-.832,.342,.437]:[-.56,.706,.437];
 for(const p of [program,skyProgram,shadow]){
    gl.useProgram(p);gl.uniform3fv(loc('light',p),l.map(v=>v/Math.hypot(...l)));gl.uniform1f(loc('evening',p),evening);
 }
 bake("depthNear",7,310,mobile?2048:3072);bake("depthFar",8,2000,2048);
}
lighting(0);
const {sin,cos,atan2,hypot,PI,min,max}=Math,rad=PI/180,clip=(v,l,h)=>max(l,min(h,v));
let fov=54,quality=1,dirty=true;
function draw(){
 let [x,y,z,vx,vy,vz,yaw,pitch,roll]=state;
 const w=innerWidth,h=innerHeight;
 let scale=min(devicePixelRatio*max(1,quality),quality*(mobile?1180:1780)/max(w,h),1.5);
 let W=Math.round(w*scale),H=Math.round(h*scale);
 if(canvas.width!==W||canvas.height!==H){canvas.width=W;canvas.height=H;}
 gl.viewport(0,0,W,H);gl.clear(gl.DEPTH_BUFFER_BIT);
 let r=[cos(yaw),0,sin(yaw)],u=[-sin(yaw)*sin(pitch),cos(pitch),cos(yaw)*sin(pitch)],f=[sin(yaw)*cos(pitch),sin(pitch),-cos(yaw)*cos(pitch)];
 let axes=f.flatMap((s,j)=>[r[j]*cos(roll)+u[j]*sin(roll),u[j]*cos(roll)-r[j]*sin(roll),s]);
 let t=Math.tan(fov*rad*.5)*max(.74,Math.sqrt(h/w));
 function camera(p){gl.useProgram(p);gl.uniformMatrix3fv(loc('axes',p),false,axes);gl.uniform2f(loc('tanFov',p),t*w/h,t);}
 camera(skyProgram);gl.drawArrays(gl.TRIANGLES,0,3);
 camera(program);gl.uniform3f(loc("eye"),x,y,z);scene();
}

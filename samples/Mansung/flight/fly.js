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
let [height,schoolmesh,grove]=await Promise.all(['relief','school','trees'].map(x=>inflate(x+'.gz')));
const relief=new Int16Array(height);
new Uint8Array(wasm.memory.buffer,wasm.height_buffer(),height.byteLength).set(new Uint8Array(height));
const wall1=bytes('school.hit'),count=wall1.length/28;
if(count>4096)throw Error('Invalid obstacles');
const rawmem=new Uint8Array(wasm.memory.buffer);
rawmem.set(wall1,wasm.body_buffer());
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
uniform highp int mirrorPass;
uniform vec3 light;
uniform float evening;
uniform mat3 axes;
uniform vec2 tanFov;
in vec2 v;
out vec4 pixel;
void main(){
 vec3 d=normalize(transpose(axes)*vec3(tanFov*v,1.));
 if(mirrorPass==1)d.z=-d.z;
 vec2 uv=vec2(.18+atan(d.x,-d.z)/6.283185,.5-asin(d.y)/3.14159);
 vec3 c=texture(sky,uv).rgb;
 float glow=max(0.,dot(d,light));
 vec3 tint=mix(vec3(.791,.842,.919),c,smoothstep(.015,.20,d.y));
 tint=mix(tint,tint*vec3(1.04,.756,.644)+vec3(.139,.03,.016)*(1.-smoothstep(.0,.62,d.y)),evening);
 pixel=vec4(tint+vec3(1.,.89,.66)*(.155*pow(glow,7.)+.55*pow(glow,120.)+1.3*pow(glow,1900.)),1);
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
 gl.texImage2D(T,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
 gl.generateMipmap(T);gl.texParameteri(T,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
 if(aniso&&[1,2,3,5,6,10,11,12].includes(unit))gl.texParameterf(T,aniso.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(8,gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
}
const sheets=[['sky',0,'sky.jpg'],['school',3,'campus.jpg'],['leaves',4,'canopy.png'],['soil',5,'grit.jpg'],['brickTex',1,'red_brick_03.jpg'],['brickN',2,'red_brick_03_nor.jpg'],['turfTex',10,'grass_path_2.jpg'],['concreteTex',11,'concrete_wall_004.jpg'],['asphaltTex',12,'asphalt_02.jpg']];
const textures=await Promise.all(sheets.map(([k,u,f])=>createImageBitmap(new Blob([bytes(f)]),{premultiplyAlpha:'none'})));
const campus=textures[1];
const ambientBytes=await inflate("ao.gz");
gl.activeTexture(gl.TEXTURE13);
gl.bindTexture(gl.TEXTURE_3D,gl.createTexture());
gl.uniform1i(loc("volumeAO"),13);
gl.texImage3D(gl.TEXTURE_3D,0,gl.R8,384,64,512,0,gl.RED,gl.UNSIGNED_BYTE,new Uint8Array(ambientBytes));
for(let mode of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T,gl.TEXTURE_WRAP_R])gl.texParameteri(gl.TEXTURE_3D,mode,gl.CLAMP_TO_EDGE);
for(let mode of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_3D,mode,gl.LINEAR);
sheets.forEach(([k,u],i)=>tex(k,u,textures[i]));
const plate=document.createElement("canvas"), pen=plate.getContext("2d");
plate.width=2048;plate.height=170;
pen.font="900 137px Malgun Gothic, sans-serif";pen.textAlign="center";pen.textBaseline="middle";
pen.shadowOffsetX=4;pen.shadowOffsetY=10;pen.shadowColor="#21180edf";pen.shadowBlur=4;
pen.strokeStyle='#132237';pen.lineWidth=6;pen.fillStyle="#273653";
[..."만승초등학교"].forEach((s,i)=>{pen.strokeText(s,163+i*344,78);pen.fillText(s,163+i*344,78)});
tex("signage",6,plate);
plate.width=plate.height=512;
function circle(x,y,r,c){pen.fillStyle=c;pen.beginPath();pen.arc(x,y,r,0,6.284);pen.fill();}
circle(256,256,255,'#1d3657');circle(256,256,235,'#517fa0');circle(256,256,216,'#d8e8e8');
pen.translate(256,256);pen.fillStyle='#0b3048';
for(let i=0;i<60;i++){pen.rotate(Math.PI/30);if(i%5===0)pen.fillRect(-7,-205,14,36);else pen.fillRect(-3,-205,6,11)}
pen.rotate(-1.06);pen.fillRect(-9,-125,18,137);pen.rotate(2);pen.fillRect(-6,-171,12,187);
tex("clockface",9,plate);
plate.width=plate.height=1024;
// Reconstructed relief and school flag, based on the public school symbols page.
function emblem(x,y,r,mono){
 pen.save();pen.translate(x,y);pen.scale(r/256,r/256);
 circle(0,0,253,'#986c27');circle(0,0,239,'#f1d281');circle(0,0,222,'#bb8022');
 circle(0,0,197,mono?'#caa55d':'#942732');
 for(let i=0;i<3;i++){
  pen.rotate(2*Math.PI/3);
  pen.beginPath();pen.moveTo(0,-236);pen.lineTo(132,-13);pen.lineTo(80,-13);pen.lineTo(0,-144);pen.lineTo(-77,-13);pen.lineTo(-132,-13);pen.closePath();
  pen.fillStyle=mono?'#faf1ce':'white';pen.fill();pen.strokeStyle=mono?'#7b6126':'#44242a';pen.lineWidth=7;pen.stroke()
 }
 pen.fillStyle=mono?'#f6e3aa':'#faf3dc';
 pen.beginPath();pen.moveTo(-115,-61);pen.lineTo(115,-61);pen.lineTo(0,124);pen.closePath();pen.fill();
 pen.fillStyle=mono?'#615739':'#731e24';pen.font='bold 86px Malgun Gothic, sans-serif';pen.textAlign="center";pen.fillText('만',0,31);
 pen.restore()
}
emblem(256,256,256,true);
pen.fillStyle='#59100f';pen.fillRect(512,0,512,512);pen.strokeStyle='#fbe687';pen.lineWidth=12;pen.strokeRect(519,7,498,498);
pen.save();pen.scale(1,1.5);emblem(768,141,103,false);pen.restore();
pen.fillStyle='#f3da88';pen.font='bold 39px Malgun Gothic,sans-serif';pen.textAlign='center';pen.fillText('만 승 초 등 학 교',768,423);
pen.fillStyle='#faf8ef';pen.fillRect(0,512,1024,512);
pen.save();pen.translate(256,768);pen.scale(1,1.5);pen.rotate(Math.atan2(2,3));
circle(0,0,85,'#054588');
pen.fillStyle='#c72f42';pen.beginPath();pen.arc(0,0,85,Math.PI,2*Math.PI);pen.fill();
circle(-42.5,0,42.5,'#c72f42');circle(42.5,0,42.5,'#054588');
function trigram(x,r,split){
 pen.save();pen.rotate(r);pen.translate(x,0);pen.fillStyle='#121921';
 for(let j=0;j<3;j++){let t=(j-1)*20-6;if(split[j]){pen.fillRect(t,-42,13,38);pen.fillRect(t,4,13,38)}else pen.fillRect(t,-42,13,84)}
 pen.restore()
}
trigram(-157,0,[0,0,0]);trigram(157,0,[1,1,1]);trigram(157,-2*Math.atan2(2,3),[1,0,1]);trigram(-157,-2*Math.atan2(2,3),[0,1,0]);pen.restore();
pen.fillStyle='#166578';pen.beginPath();pen.moveTo(640,737);pen.lineTo(766,788);pen.lineTo(895,737);pen.lineTo(834,812);pen.lineTo(766,850);pen.lineTo(700,812);pen.fill();
pen.fillStyle='#df8547';pen.beginPath();pen.ellipse(766,704,37,56,0,0,Math.PI*2);pen.fill();
tex("crest",14,plate);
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
const schoolDraw=createMesh(schoolmesh);
function makeTerrain(){
 const points=[],indices=[];
 function strip(a,b,c,d,step){
   const n=(b-a)/step+1;
   for(let j=c;j<=d;j+=step)for(let i=a;i<=b;i+=step){
    let ix=(j+512)*1025+i+512;
    let dx=(relief[ix+1]-relief[ix-1])*.01,dz=(relief[ix+1025]-relief[ix-1025])*.01;
    let k=points.length/6;
    points.push(i*.5,relief[ix]*.01,j*.5,-dx,1,-dz);
    if(i>a&&j>c)indices.push(k-n-1,k-1,k,k-n-1,k,k-n);
   }
 }
 strip(-270,180,-180,400,1);
 strip(-510,-270,-180,400,5);strip(180,510,-180,400,5);
 strip(-510,510,-510,-180,5);strip(-510,510,400,510,5);
 const vao=gl.createVertexArray();gl.bindVertexArray(vao);
 buffer(gl.ARRAY_BUFFER,new Float32Array(points));buffer(gl.ELEMENT_ARRAY_BUFFER,new Uint32Array(indices));
 attr(0,3,F,false,24,0);attr(1,3,F,false,24,12);
 return ()=>{gl.bindVertexArray(vao);gl.drawElements(gl.TRIANGLES,indices.length,gl.UNSIGNED_INT,0)};
}
const terrainDraw=makeTerrain();
let vegetation=gl.createVertexArray();gl.bindVertexArray(vegetation);buffer(gl.ARRAY_BUFFER,new Float32Array(grove));
attr(5,4,F,false,28,0,true);attr(6,3,F,false,28,16,true);
function scene(skipGround=false){
 gl.uniform1i(loc('kind'),0);schoolDraw();
 if(!skipGround){gl.uniform1i(loc('kind'),1);terrainDraw()}
 gl.uniform1i(loc('kind'),2);gl.bindVertexArray(vegetation);gl.drawArraysInstanced(gl.TRIANGLES,0,6,grove.byteLength/28);gl.bindVertexArray(null);
}
gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);
const shadow=compile(terrainVertex,`#version 300 es
precision highp float;
flat in int type;
in vec2 st;uniform sampler2D leaves;
void main(){if(type==7||type==8||type==9||type==14||((type==21||type==22)&&texture(leaves,st).a<.6))discard;}`);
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
 gl.uniform1i(loc("kind",shadow),1);terrainDraw();gl.uniform1i(loc("kind",shadow),0);schoolDraw();
 gl.uniform1i(loc("kind",shadow),2);gl.bindVertexArray(vegetation);gl.drawArraysInstanced(gl.TRIANGLES,0,6,grove.byteLength/28);
 gl.bindVertexArray(null);gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.deleteFramebuffer(fb);
}
function lighting(value){
 evening=value;
 const l=value?[-.832,.342,.437]:[.46,.722,.532];
 for(const p of [program,skyProgram,shadow]){
    gl.useProgram(p);gl.uniform3fv(loc('light',p),l.map(v=>v/Math.hypot(...l)));gl.uniform1f(loc('evening',p),evening);
 }
 bake("depthNear",7,79,mobile?2048:4096);bake("depthFar",8,228,mobile?1536:3072);
}
lighting(0);
const {sin,cos,atan2,hypot,PI,min,max}=Math,rad=PI/180,clip=(v,l,h)=>max(l,min(h,v));
let fov=46,quality=1,dirty=true;
// Mirrored forward scene used for glazing on the long south elevation.
gl.useProgram(program);
const reflection=bindTex("reflected",15), mirrorFB=gl.createFramebuffer(),mirrorDepth=gl.createRenderbuffer();
gl.texParameteri(T,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
gl.texParameteri(T,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
for(let mode of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(T,mode,gl.CLAMP_TO_EDGE);
let mirrorW=0,mirrorH=0;
function draw(){
 let [x,y,z,vx,vy,vz,yaw,pitch,roll]=state;
 const w=innerWidth,h=innerHeight;
 let scale=min(devicePixelRatio*max(1,quality),quality*(mobile?1180:1780)/max(w,h),1.5);
 let W=Math.round(w*scale),H=Math.round(h*scale);
 if(canvas.width!==W||canvas.height!==H){canvas.width=W;canvas.height=H;}

 let r=[cos(yaw),0,sin(yaw)],u=[-sin(yaw)*sin(pitch),cos(pitch),cos(yaw)*sin(pitch)],f=[sin(yaw)*cos(pitch),sin(pitch),-cos(yaw)*cos(pitch)];
 let axes=f.flatMap((s,j)=>[r[j]*cos(roll)+u[j]*sin(roll),u[j]*cos(roll)-r[j]*sin(roll),s]);
 let t=Math.tan(fov*rad*.5)*max(.74,Math.sqrt(h/w));
 function camera(p){gl.useProgram(p);gl.uniformMatrix3fv(loc('axes',p),false,axes);gl.uniform2f(loc('tanFov',p),t*w/h,t);}
 function pass(mirror,width,height){
    gl.viewport(0,0,width,height);gl.clear(gl.DEPTH_BUFFER_BIT);
    camera(skyProgram);gl.uniform1i(loc("mirrorPass",skyProgram),mirror);gl.drawArrays(gl.TRIANGLES,0,3);
    camera(program);gl.uniform1i(loc("mirrorPass"),mirror);
    gl.uniform2f(loc("resolution"),width,height);gl.uniform3f(loc("eye"),x,y,z);scene();
 }
 const rw=Math.ceil(W*(mobile?.365:.56)),rh=Math.ceil(H*(mobile?.365:.56));
 gl.activeTexture(gl.TEXTURE15);gl.bindTexture(T,reflection);
 if(rw!==mirrorW||rh!==mirrorH){
    mirrorW=rw;mirrorH=rh;gl.texImage2D(T,0,gl.RGBA8,rw,rh,0,gl.RGBA,gl.UNSIGNED_BYTE,null);
    gl.bindFramebuffer(gl.FRAMEBUFFER,mirrorFB);
    gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,T,reflection,0);
    gl.bindRenderbuffer(gl.RENDERBUFFER,mirrorDepth);
    gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT24,rw,rh);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,mirrorDepth);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
 }
 if(z>10){
    gl.bindFramebuffer(gl.FRAMEBUFFER,mirrorFB);
    gl.bindTexture(T,null);
    pass(1,rw,rh);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    gl.bindTexture(T,reflection);
 }
 pass(0,W,H);
}

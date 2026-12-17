// Haeon WebGL 2 forward renderer. Buffer layouts match Vertex and M in geometry.hpp.
const shared=`
precision highp float;
precision highp int;
uniform vec3 eye,forward,right,up,sun,sunlight,ambient,horizon,zenith,mist;
uniform vec2 tangent;
uniform float farClip,seconds,exposure,energy,fog,envPower;
uniform mat3 lightSpace;
uniform vec3 lightCenter;
uniform int pass,style;
uniform float accent;
uniform vec4 toon,shadeTint,inkColor,rimTint;
uniform vec2 pixelStep;
vec3 shadowPoint(vec3 p){return lightSpace*(p-lightCenter)/vec3(40.,40.,-180.);}
`;
const vertex=`#version 300 es
`+shared+`
layout(location=0)in vec3 position;
layout(location=1)in vec3 normal;
layout(location=2)in vec2 texCoord;
layout(location=3)in vec3 x;
layout(location=4)in vec3 y;
layout(location=5)in vec3 z;
layout(location=6)in vec3 t;
out vec3 pos,N;
out vec2 uv;
void main(){
    if(pass==2||pass==4){
        uv=vec2((gl_VertexID<<1)&2,gl_VertexID&2)*2.-1.;
        gl_Position=vec4(uv,1.,1.);N=pos=vec3(0.);return;
    }
    pos=mat3(x,y,z)*position+t;
    if(style==2)pos.x+=sin(dot(pos.xz,vec2(.84,.61))+seconds*1.6)*.14*texCoord.y*accent;
    if(style==3)pos.y+=accent*(sin(dot(pos.xz,vec2(.59,.7))+seconds)+.42*sin(pos.z*1.18-seconds*.8));
    N=normalize(mat3(cross(y,z),cross(z,x),cross(x,y))*normal);
    uv=texCoord;
    vec3 p=pos-eye;
    float d=dot(forward,p),nearZ=.055;
    gl_Position=pass==1?vec4(shadowPoint(pos),1.):
        vec4(vec2(dot(p,right),dot(p,up))/tangent,((farClip+nearZ)*d-2.*nearZ*farClip)/(farClip-nearZ),d);
    if(pass==3){
        vec2 axis=vec2(dot(N,right),dot(N,up));
        gl_Position.xy+=axis/max(length(axis),.12)*2.*pixelStep*inkColor.w*d;
        gl_Position.z+=d*.00004;
    }
}
`;
const fragment=`#version 300 es
`+shared+`
in vec3 N,pos;
in vec2 uv;
uniform vec3 base;
uniform float metal,rough,emission,repeatUV,opacity;
uniform int lights;
uniform vec4 bulbs[8],cones[8];
uniform vec3 colors[8];
uniform sampler2D albedo,normals,orm,environmentMap;
uniform highp sampler2DShadow shadows;
uniform vec4 maps;
out vec4 pixel;
float hash(vec2 p){vec3 q=fract(p.xyx*vec3(.1031,.103,.0973));q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float noise(vec2 p){
    vec2 a=floor(p),f=fract(p);f=f*f*(3.-2.*f);
    return mix(mix(hash(a),hash(a+vec2(1,0)),f.x),mix(hash(a+vec2(0,1)),hash(a+1.),f.x),f.y);
}
vec3 sky(vec3 d,float lod){
    if(envPower>0.)return envPower*pow(textureLod(environmentMap,vec2(.5+atan(d.z,d.x)/6.283185,acos(clamp(d.y,-1.,1.))/3.14159),lod).rgb,vec3(2.2));
    float light=max(0.,dot(sun,d)),h=max(d.y,0.);
    vec3 c=mix(horizon,zenith,pow(min(1.,h*1.5),.52));
    vec2 p=d.xz*vec2(2.,3.7)/(h+.06)+seconds*.004;
    float f=noise(p)*.54+noise(p*2.2)*.28+noise(p*4.8)*.13+noise(p*11.)*.05;
    c=mix(c,mix(vec3(.8,.78,.82),sunlight,light),smoothstep(.49,.72,f)*smoothstep(.02,.15,h)*.7);
    return c+sunlight*(.19*pow(light,4.)+.54*pow(light,36.)+.0015/(1.001-light)+8.*smoothstep(.99927,.99949,light));
}
vec3 tone(vec3 c){
    c=max(c*exposure,vec3(0.));
    return pow(clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),0.,1.),vec3(1./2.2));
}
vec3 brdf(vec3 n,vec3 v,vec3 l,vec3 b,float r,float m){
    vec3 h=normalize(v+l);
    float nl=max(0.,dot(n,l)),nv=max(.001,dot(n,v)),nh=max(0.,dot(n,h)),vh=clamp(dot(v,h),0.,1.);
    float a=r*r,k=(r+1.)*(r+1.)/8.,f=nh*nh*(a*a-1.)+1.;
    float D=a*a/(3.14159*f*f+.000001),G=.25/(mix(nl,1.,k)*mix(nv,1.,k));
    vec3 F=mix(vec3(.04),b,m);F+=(1.-F)*pow(1.-vh,5.);
    return ((1.-F)*(1.-m)*b/3.14159+D*G*F)*nl;
}
void main(){
    if(pass==4){pixel=texture(albedo,vec2(.5+.5*uv.x,.5-.5*uv.y));return;}
    if(pass==1){pixel=vec4(1.);return;}
    if(pass==2){pixel=vec4(tone(sky(normalize(forward+uv.x*tangent.x*right+uv.y*tangent.y*up),0.)),1.);return;}
    vec3 v=normalize(eye-pos),n=normalize(N),b=base;
    if(dot(n,v)<0.)n=-n;
    float r=rough,m=metal,ao=1.;
    vec2 tex=uv*repeatUV;
    if(style==7)tex*=vec2(3.875,4.);
    if(style==8)tex=(pos.xz+pos.y*vec2(.34,.71))*.176;
    if(style==11){
        float edge=pow(1.-clamp(dot(n,v),0.,1.),2.);
        float scan=.5+.5*sin(pos.y*132.+seconds*6.);
        if(pass==5){pixel=vec4(.13,.95,1.,.16+.42*edge+.06*scan);return;}
        if(.26+.37*edge+.18*scan<hash(floor(gl_FragCoord.xy)))discard;
        pixel=vec4(.086,.59+.39*edge,.74+.26*scan,1.);return;
    }
    if(style==12){
        float pores=hash(floor((pos.xy+.71*pos.z)*815.));
        b*=.61+.72*pores;r=.58+.21*pores;
    }
    vec4 col=texture(albedo,tex);
    if(maps.x>0.)b*=pow(col.rgb,vec3(2.2));
    if(opacity*mix(1.,col.a,maps.x)<hash(floor(gl_FragCoord.xy)))discard;
    if(maps.y>0.){
        vec3 dx=dFdx(pos),dy=dFdy(pos);vec2 du=dFdx(tex),dv=dFdy(tex);
        vec3 T=dx*dv.y-dy*du.y,B=dy*du.x-dx*dv.x;
        vec3 nt=texture(normals,tex).xyz*2.-1.;
        if(dot(T,T)>1.e-12 && dot(B,B)>1.e-12)n=normalize(n*nt.z+sign(du.x*dv.y-du.y*dv.x)*(normalize(T)*nt.x+normalize(B)*nt.y));
    }
    if(maps.z>0.){vec3 channels=texture(orm,tex).rgb;if(style==7||style==8)r=mix(.3,.91,channels.g);else {ao=channels.r;r*=channels.g;m*=channels.b;}}
    if(style==10){
        vec2 t=abs(uv-.5)*2.;
        float cover=1.-smoothstep(.57,1.,max(t.x,t.y));
        if(pass==5){pixel=vec4(.014,.018,.026,cover*.93);return;}
        if(cover<hash(floor(gl_FragCoord.xy))+.005)discard;
        pixel=vec4(.024,.027,.034,1.);return;
    }
    if(style==7){
        vec2 p=uv*vec2(15.5,16.);
        float grain=noise(p*108.);
        float wet=smoothstep(.48,.77,noise(p*.17)*.63+noise(p*vec2(.81,.3))*.37);
        b*=mix(1.,.6,wet);
        r=mix(.64*r+.13*grain+.09,.14+.23*grain,wet);
        float streak=abs(fract(p.x/3.81+.485+noise(p.yy*.074)*.04)-.5);
        float t=smoothstep(.05,.156,abs(streak-.22));
        b*=(.49+grain*.49+noise(p*5.)*.52+noise(p*21.)*.14)*(.63+.37*t)*(.78+.37*noise(p*vec2(1.,.061)));
        n=normalize(n+vec3(grain-.5,0.,noise(p*69.)-.5)*.19*min(1.,9./length(pos-eye)));
    }
    if(style==8||style==9){
        vec2 p=pos.xz+pos.y*vec2(.37,.73);
        float g=noise(p*.23)*.36+noise(p*.86)*.29+noise(p*2.82)*.21+noise(p*11.)*.14;
        b*=.22+1.25*g;
        if(style==8){
            float cracks=abs(noise(p*.12+vec2(.74*g))-0.5);
            b*=.68+.32*smoothstep(.0,.063,cracks);
            b=mix(b,b*vec3(.46,.81,.38),smoothstep(.51,.86,g+.18*n.y));
            n=normalize(n+.26*vec3(noise(p*2.53)-.5,noise(p*4.1)-.5,noise(p*5.)-.5));
        }else b*=.65+.57*noise(p*12.);
    }
    if(style==1){
        vec2 p=(abs(n.y)>.65?pos.xz:abs(n.x)>.65?pos.zy:pos.xy)*repeatUV;
        float l=noise(p*.61),g=noise(p*3.2+l),d=noise(p*21.3);
        float h=l*.45+g*.32+d*.23;
        b*=.46+h;b=mix(b,vec3(.12,.17,.054)*(.53+d),accent*smoothstep(.47,.71,h+.12*n.y));
        n=normalize(n+vec3(noise(p*19.)-.5,noise(p*22.)-.5,d-.5)*.19);
    }
    vec3 projected=shadowPoint(pos+n*.042)*.5+.5;float vis=1.;
    if(maps.w>0. && all(lessThan(abs(projected-.5),vec3(.495)))){
        projected.z-=.00038;
        vec2 px=.63/vec2(textureSize(shadows,0));
        vis=.25*(texture(shadows,projected+vec3(px,0.))+texture(shadows,projected-vec3(px,0.))+
            texture(shadows,projected+vec3(px.x,-px.y,0.))+texture(shadows,projected+vec3(-px.x,px.y,0.)));
    }
    if(style==3){
        vec2 p=pos.xz*vec2(.71,1.57)+seconds*.41;
        n=normalize(n+vec3(noise(p)-.5,0.,noise(p*2.)-.5)*.27);r=.21;
    }
    r=clamp(r,.09,1.);
    vec3 c=b*ambient*ao*(.51+.33*n.y)*(1.-.62*m);
    c+=brdf(n,v,sun,b,r,m)*sunlight*energy*vis*2.52;
    vec3 refl=sky(reflect(-v,n),r*8.);
    c+=min(refl,vec3(4.))*mix(vec3(.04),b,m)*ao*(1.-r*.85);
    for(int i=0;i<8;i++){
        if(i>=lights)break;
        vec3 delta=bulbs[i].xyz-pos;float fall=max(0.,1.-length(delta)/bulbs[i].w);
        vec3 dir=normalize(delta);
        float cone=cones[i].w<-1.?1.:smoothstep(cones[i].w,min(1.,cones[i].w+.12),dot(-dir,cones[i].xyz));
        c+=brdf(n,v,dir,b,r,m)*colors[i]*fall*fall*6.*cone;
    }
    if(style==3)c=mix(c,min(refl,vec3(1.5)),.1+.6*pow(1.-max(0.,dot(n,v)),4.));
    if(style==7)c+=refl*pow(1.-clamp(dot(n,v),0.,1.),5.)*(1.-r)*.21*(.38+.62*vis);
    if(style==6){
        vec3 d=reflect(-v,n);
        vec2 q=normalize(d.xz+vec2(.00001));
        float ridge=.018+.105*noise(q*6.+pos.xz*.015)+.071*noise(q*33.+pos.xz*.083);
        vec2 local=pos.xz+q*13.;
        ridge+=.21*smoothstep(.43,.68,noise(local*.92)*.45+noise(local*3.62)*.3+noise(local*8.1)*.25);
        vec3 under=mix(vec3(.013,.016,.018),vec3(.119,.115,.106),clamp(-d.y,0.,1.));
        vec3 env=mix(under,sky(d,0.),smoothstep(ridge-.04,ridge+.04,d.y));
        c*=.48+.55*smoothstep(-.55,.24,d.y);
        env=mix(env,refl,smoothstep(.32,.78,d.y)*.61);
        c+=b*.034*noise(pos.xz*174.+pos.y*101.)*vis;
        env+=vec3(.4)*(1.-smoothstep(.008,.024,abs(d.y+.10)));
        c+=env*(.046+.79*pow(1.-clamp(dot(n,v),0.,1.),4.)+m*.24)*(.54+.46*vis);
    }
    if(style==5){
        float nl=dot(n,sun);
        float band=smoothstep(toon.x-toon.y,toon.x+toon.y,nl)*smoothstep(.08,.82,vis);
        vec3 dark=shadeTint.rgb*(.68+.32*smoothstep(-.58,-.36,nl))+ambient*shadeTint.a;
        vec3 key=mix(vec3(1.),sunlight,.47)*(.75+energy*.16);
        vec3 cel=b*mix(dark,key,band)*(.58+.42*ao);
        cel+=smoothstep(.965-.1*r,.982-.1*r,dot(n,normalize(v+sun)))*toon.z*band*mix(vec3(1.),b,m);
        cel+=rimTint.rgb*rimTint.a*smoothstep(.52,.92,1.-max(0.,dot(n,v)))*clamp(.55+nl,0.,1.);
        c=mix(c,cel,toon.w);
    }
    if(pass==3){if(dot(N,eye-pos)>=0.)discard;c=inkColor.rgb;}
    if(style==4)c=b;
    if(pass!=3)c+=b*emission;
    vec3 haze=mist*.9+sunlight*pow(max(dot(-v,sun),0.),12.)*.43;
    pixel=vec4(tone(mix(c,haze,1.-exp(-distance(pos,eye)*fog))),1.);
}
`;


const unit=a=>a.map(x=>x/Math.hypot(...a)),cross=(a,b)=>a.map((_,i)=>a[(i+1)%3]*b[(i+2)%3]-a[(i+2)%3]*b[(i+1)%3]);
const linear=hex=>[1,3,5].map(i=>(parseInt(hex.slice(i,i+2),16)/255)**2.2);
export async function graphics(canvas,mod,game,init,files){
    const gl=canvas.getContext("webgl2",{alpha:false,antialias:game.quality==="high"||!!game.circuit&&game.quality!=="low"});
    if(!gl)throw Error("WebGL 2 is required");
    const program=gl.createProgram(),w=game.world, T=gl.TEXTURE_2D;
    for(const [type,src] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]){
        const shader=gl.createShader(type);gl.shaderSource(shader,src);gl.compileShader(shader);
        if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
        gl.attachShader(program,shader);
    }
    gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
    gl.useProgram(program);
    const uniforms=new Map(), loc=k=>{
        if(!uniforms.has(k))uniforms.set(k,gl.getUniformLocation(program,k));
        return uniforms.get(k);
    };
    const f=(k,v)=>gl.uniform1f(loc(k),v),i=(k,v)=>gl.uniform1i(loc(k),v),v=(k,a)=>gl.uniform3fv(loc(k),a);
    const sun=unit(w.sun||[.42,.3,-1]),axis=unit(cross(Math.abs(sun[1])>.99?[1,0,0]:[0,1,0],sun)),y=cross(sun,axis);
    v("sun",sun);v("sunlight",linear(w.sunlight||"#ffdfae"));v("ambient",linear(w.ambient||"#b8d2ec").map(x=>x*(w.fill??.79)));
    for(const [key,def] of Object.entries({mist:"#92b2c9",horizon:"#ffc88f",zenith:"#1e628c"}))v(key,linear(w[key]||def));
    f("energy",w.energy??2);f("exposure",w.exposure??1);f("fog",w.fog??.008);f("envPower",w.environment?(w.ibl??1):0);
    gl.uniformMatrix3fv(loc("lightSpace"),false,sun.flatMap((s,j)=>[axis[j],y[j],s]));
    const textures=new Map();
    function make(key){
        const t=gl.createTexture();textures.set(key,t);gl.bindTexture(T,t);return t;
    }
    make("");gl.texImage2D(T,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([255,255,255,255]));
    gl.texParameteri(T,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
    for(const [key,[p,n]] of Object.entries(init.embedded))files.set(key,mod.HEAPU8.slice(p,p+n));
    for(const name of new Set([w.environment,...init.materials.flatMap(m=>[m.albedo,m.normal,m.orm])])){
        if(!name)continue;
        const img=new Image(),url=URL.createObjectURL(new Blob([files.get(name)]));
        img.src=url;await img.decode();make(name);
        gl.texImage2D(T,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,img);
        gl.generateMipmap(T);URL.revokeObjectURL(url);
    }
    ["albedo","normals","orm","environmentMap","shadows"].forEach((s,j)=>i(s,j));
    const bind=(j,t)=>{gl.activeTexture(gl.TEXTURE0+j);gl.bindTexture(T,t)};
    const dim=game.quality==="high"?2048:game.quality==="low"?512:1024;
    const shadow=make(null),fb=gl.createFramebuffer();
    gl.texStorage2D(T,1,gl.DEPTH_COMPONENT24,dim,dim);
    gl.texParameteri(T,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
    gl.texParameteri(T,gl.TEXTURE_COMPARE_MODE,gl.COMPARE_REF_TO_TEXTURE);
    gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,T,shadow,0);
    gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE);
    if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error("Shadow framebuffer");
    // Use a second complete depth texture while rendering to the shadow atlas.
    const blank=make(false);
    gl.texStorage2D(T,1,gl.DEPTH_COMPONENT24,1,1);
    gl.texParameteri(T,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(T,gl.TEXTURE_COMPARE_MODE,gl.COMPARE_REF_TO_TEXTURE);
    bind(0,textures.get(""));bind(3,textures.get(w.environment||""));
    let cache=[],streams=[];
    const attr=(id,n,stride,off,div)=>{
        gl.enableVertexAttribArray(id);gl.vertexAttribPointer(id,n,gl.FLOAT,false,stride,off);gl.vertexAttribDivisor(id,div);
    };
    function release(j){
        const old=cache[j];if(!old)return;
        gl.deleteBuffer(old.v);gl.deleteBuffer(old.i);cache[j]=null;
    }
    function render(r){
        const mem=mod.HEAPU8;
        r.meshes.forEach(([version,p,len,index,n,skin],j)=>{
            if(cache[j]?.version!==version){
                release(j);if(!version)return;
                const rec=cache[j]={version,v:gl.createBuffer(),i:gl.createBuffer(),n};
                gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,rec.i);
                gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,mem.subarray(index,index+n*4),gl.STATIC_DRAW);
                gl.bindBuffer(gl.ARRAY_BUFFER,rec.v);
                gl.bufferData(gl.ARRAY_BUFFER,mem.subarray(p,p+len*32),skin?gl.DYNAMIC_DRAW:gl.STATIC_DRAW);
            }else if(skin){
                gl.bindBuffer(gl.ARRAY_BUFFER,cache[j].v);gl.bufferSubData(gl.ARRAY_BUFFER,0,mem.subarray(p,p+len*32));
            }
        });
        r.draw.forEach(([mesh,mat,p,n],j)=>{
            streams[j]??=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,streams[j]);
            gl.bufferData(gl.ARRAY_BUFFER,mem.subarray(p,p+n*48),gl.STREAM_DRAW);
        });
        let tan=Math.tan(r.fov*Math.PI/360);
        if(game.circuit){
            const aspect=canvas.width/canvas.height;
            const preview=r.state.phase==="ready"||r.state.phase==="finish";
            // Keep the entire vehicle in the frame when rotating a phone.
            tan*=Math.max(1,Math.min(preview?3.6:1.85,(preview?1.71:.97)/aspect));
        }
        gl.uniform2f(loc("tangent"),tan*canvas.width/canvas.height,tan);
        for(const key of ["forward","eye","right","up"])v(key,r[key]);
        f("farClip",r.far);f("seconds",r.frame/60);
        v("lightCenter",r.eye.map((a,j)=>a+r.forward[j]*18));
        i("lights",r.lights.length);
        r.lights.forEach(([pos,col,range,dir,cos],j)=>{
            gl.uniform4f(loc("bulbs["+j+"]"),...pos,range);
            gl.uniform4f(loc("cones["+j+"]"),...dir,cos);
            v("colors["+j+"]",col);
        });
        const casting=w.shadows!==false;
        const t=w.toon||{};
        gl.uniform2f(loc("pixelStep"),1/canvas.width,1/canvas.height);
        gl.uniform4f(loc("toon"),t.edge??.12,t.softness??.055,t.highlight??.23,t.mix??.94);
        gl.uniform4f(loc("shadeTint"),...linear(t.shade||"#938bc4"),t.bounce??.14);
        gl.uniform4f(loc("inkColor"),...linear(t.ink||"#251d37"),t.outline??1.3);
        gl.uniform4f(loc("rimTint"),...linear(t.rimColor||"#ffe0b0"),t.rim??.42);
        function batches(depth,outline=false,contact=false){
            i("pass",contact?5:depth?1:outline?3:0);
            r.draw.forEach(([id,mat,p,n,cast],j)=>{
                if(depth&&!cast)return;
                const m=init.materials[mat],b=cache[id];if(outline&&m.style!==5)return;
                if((m.style===10||m.style===11)!==contact)return;
                i("style",m.style);f("accent",m.accent);
                if(!depth){
                    v("base",m.base);f("metal",m.metal);f("rough",m.rough);
                    f("opacity",m.opacity);f("emission",m.glow);f("repeatUV",m.scale);
                    const names=[m.albedo,m.normal,m.orm];
                    names.forEach((name,k)=>bind(k,textures.get(name)));
                    gl.uniform4f(loc("maps"),...names.map(x=>x?1:0),casting?1:0);
                }
                gl.bindBuffer(gl.ARRAY_BUFFER,b.v);
                attr(0,3,32,0,0);attr(1,3,32,12,0);attr(2,2,32,24,0);
                gl.bindBuffer(gl.ARRAY_BUFFER,streams[j]);
                for(let k=0;k<4;k++)attr(k+3,3,48,k*12,1);
                gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,b.i);
                gl.drawElementsInstanced(gl.TRIANGLES,b.n,gl.UNSIGNED_INT,0,n);
            });
        }
        gl.enable(gl.DEPTH_TEST);
        if(casting){
            bind(4,blank);
            gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.viewport(0,0,dim,dim);gl.clear(gl.DEPTH_BUFFER_BIT);batches(true);
        }
        bind(4,shadow);
        gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(0,0,canvas.width,canvas.height);
        gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
        for(let k=0;k<7;k++)gl.disableVertexAttribArray(k);
        gl.disable(gl.DEPTH_TEST);i("pass",2);gl.drawArrays(gl.TRIANGLES,0,3);
        gl.enable(gl.DEPTH_TEST);batches(false);
        if(t.outline!==0&&init.materials.some(m=>m.style===5))batches(false,true);
        if(init.materials.some(m=>m.style===10||m.style===11)){
            gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
            gl.depthMask(false);batches(false,false,true);
            gl.depthMask(true);gl.disable(gl.BLEND);
        }
        if(gl.isContextLost())throw Error("WebGL context lost");
    }
    return {render,clear:()=>cache.forEach((_,j)=>release(j)),error:()=>gl.getError()};
}

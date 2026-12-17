// Haeon forward renderer. Right-handed world, +Y up, view depth increases forward.
struct Light { float4 positionRange; float4 radianceCos; float4 axis; };
cbuffer Frame : register(b0) {
    float4 eyeTime;
    float4 rightTan;
    float4 upTan;
    float4 forwardFar;
    float4 sunPower;
    float4 sunlightCloud;
    float4 ambientFill;
    float4 horizonFog;
    float4 zenithScatter;
    float4 mistVolume;
    float4 grade;             // exposure, contrast, saturation, bloom
    float4 display;           // inverse dimensions, light count, quality
    float4 shadowX;
    float4 shadowY;
    float4 cascade[2];        // snapped center and inverse half extent
    Light lights[16];
    float4 raySettings;
};
cbuffer Surface : register(b1) {
    float4 baseRough;
    float4 params;            // metallic, emission, style, uv scale
    float4 shallowAccent;
    float4 flags;             // albedo, normal, ORM, alpha
    float4 toon, shadeTint, inkColor, rimTint;
};
cbuffer ShadowPass : register(b2) { uint cascadeIndex; float3 padding; };
Texture2D<float> shadows : register(t0);
Texture2D<float4> albedo : register(t1);
Texture2D<float4> normals : register(t2);
Texture2D<float4> orm : register(t3);
Texture2D<float4> scene : register(t4);
Texture2D<float4> bloom : register(t5);
Texture2D<float> depthMap : register(t6);
Texture2D<float4> overlay : register(t7);
Texture2D<float4> environmentMap : register(t8);
Texture2D<float4> pavementReflection : register(t11);
SamplerState wrapTex : register(s0);
SamplerState clampTex : register(s1);
SamplerComparisonState depthCompare : register(s2);

static const float PI=3.14159265;
static const float Near=.055;
float hash(float2 p) {
    float3 q=frac(p.xyx*float3(.1031,.1030,.0973));
    q+=dot(q,q.yzx+33.33);
    return frac((q.x+q.y)*q.z);
}
float noise(float2 p) {
    float2 cell=floor(p), s=frac(p);
    s=s*s*(3-2*s);
    float2 a=float2(hash(cell),hash(cell+float2(1,0)));
    float2 b=float2(hash(cell+float2(0,1)),hash(cell+1));
    float2 values=lerp(a,b,s.y);
    return lerp(values.x,values.y,s.x);
}
float fbm(float2 p) {
    float a=.51, value=0;
    [unroll] for(int k=0;k<5;k++){
        value+=a*noise(p);
        p=float2(p.x*1.64+p.y*1.23,p.y*1.64-p.x*1.23)+float2(12,4);
        a*=.5;
    }
    return value;
}
struct Attribute {
    float3 p:POSITION; float3 n:NORMAL; float2 uv:TEXCOORD;
    float4 tx:INSTANCE0; float4 ty:INSTANCE1; float4 tz:INSTANCE2;
};
struct RasterData {
    float4 screen:SV_Position;
    float3 world:POSITION;
    float3 normal:NORMAL;
    float2 uv:TEXCOORD;
};
float3 vertexPosition(Attribute a) {
    float3 p=a.tx.xyz*a.p.x+a.ty.xyz*a.p.y+a.tz.xyz*a.p.z+float3(a.tx.w,a.ty.w,a.tz.w);
    if(params.z==2) p.x+=sin(dot(p.xz,float2(.84,.61))+eyeTime.w*1.6)*.14*a.uv.y*shallowAccent.w;
    if(params.z==3) p.y+=shallowAccent.w*(sin(dot(p.xz,float2(.59,.7))+eyeTime.w)+.42*sin(p.z*1.18-eyeTime.w*.8));
    return p;
}
float3 lightProjection(float3 p,uint i){
    float3 delta=p-cascade[i].xyz;
    return float3(dot(delta,shadowX.xyz)*cascade[i].w,dot(delta,shadowY.xyz)*cascade[i].w,.5-dot(delta,sunPower.xyz)/420);
}
float4 ShadowVS(Attribute input):SV_Position {
    return float4(lightProjection(vertexPosition(input),cascadeIndex),1);
}
RasterData MainVS(Attribute a) {
    RasterData o;
    o.world=vertexPosition(a);
    float3 delta=o.world-eyeTime.xyz;
    float z=dot(delta,forwardFar.xyz);
    o.screen=float4(dot(delta,rightTan.xyz)/rightTan.w,dot(delta,upTan.xyz)/upTan.w,
                    (z-Near)*forwardFar.w/(forwardFar.w-Near),z);
    float3 n=cross(a.ty.xyz,a.tz.xyz)*a.n.x+cross(a.tz.xyz,a.tx.xyz)*a.n.y+cross(a.tx.xyz,a.ty.xyz)*a.n.z;
    o.normal=normalize(n);
    if(cascadeIndex==2 && params.z==5){
        float2 axis=float2(dot(o.normal,rightTan.xyz),dot(o.normal,upTan.xyz));
        o.screen.xy+=axis/max(length(axis),.12)*2*display.xy*inkColor.w*z;
        o.screen.z+=z*.00002;
    }
    o.uv=a.uv;
    return o;
}
struct Quad {float4 p:SV_Position;float2 uv:TEXCOORD;};
Quad ScreenVS(uint id:SV_VertexID){
    Quad q;
    q.uv=float2((id<<1)&2,id&2);
    q.p=float4(q.uv*float2(2,-2)+float2(-1,1),0,1);
    return q;
}
float3 viewRay(float2 uv) {
    float2 p=(uv*2-1)*float2(rightTan.w,-upTan.w);
    return normalize(forwardFar.xyz+rightTan.xyz*p.x+upTan.xyz*p.y);
}
float3 probe(float3 d,float level){
    float2 uv=float2(.5+atan2(d.z,d.x)/(2*PI),acos(clamp(d.y,-1,1))/PI);
    return pow(max(0,environmentMap.SampleLevel(wrapTex,uv,level).rgb),2.2)*shadowY.w;
}
float3 sky(float3 d, bool clouds) {
    if(shadowY.w>0)return probe(d,clouds?0:2);
    float h=max(d.y,0);
    float light=saturate(dot(d,sunPower.xyz));
    float gap=max(.000001,2-2*light);
    float3 sun=sunlightCloud.rgb;
    float3 c=lerp(horizonFog.rgb,zenithScatter.rgb,pow(saturate(h*1.34),.52));
    c=lerp(c,float3(.22,.42,.58),.62*(1-light)*exp(-h*6));
    c+=sun*(.22*pow(light,4)+.51*pow(light,36));
    if(clouds && h>.002 && sunlightCloud.w>0){
        float2 p=d.xz*float2(1.45,3.05)/(h+.055);
        float f=fbm(p+eyeTime.w*.003);
        float alpha=smoothstep(.92-sunlightCloud.w*.91,1.08-sunlightCloud.w*.79,f)*smoothstep(.012,.13,h);
        float3 lit=lerp(float3(.57,.68,.87),float3(1.7,.96,.56),light*light);
        float3 dark=lerp(float3(.14,.19,.32),float3(.58,.26,.12),light*light);
        c=lerp(c,lerp(lit,dark,smoothstep(.43,.8,f)),alpha*.88);
    }
    c+=sun*(.0022/(gap+.0016)+9*(1-smoothstep(.00105,.00121,gap)));
    return c;
}
float4 SkyPS(Quad q):SV_Target { float3 d=viewRay(q.uv);
    if(raySettings.w < 0) {
        float h=saturate(d.y);
        float cloud=fbm(d.xz*2.1/(h+.09)+eyeTime.w*.001);
        float3 dusk=lerp(float3(.25,.32,.41),float3(.023,.047,.116),sqrt(saturate(h*1.59)));
        return float4(dusk*(.49+.83*cloud)+float3(.23,.084,.026)*pow(max(0,-d.z),5)*exp(-h*7),1);
    }
    return float4(sky(d,true),1); }

float shadowPCF(float3 position,float3 normal){
    if(shadowX.w==0)return 1;
    float3 projected=lightProjection(position+normal*.025,0);
    uint index=0;
    if(max(abs(projected.x),abs(projected.y))>.975){
        index=1;
        projected=lightProjection(position+normal*.065,1);
    }
    if(max(abs(projected.x),abs(projected.y))>.993||projected.z<0||projected.z>1)return 1;
    float2 uv=projected.xy*float2(.25,-.5)+float2(.25+.5*index,.5);
    float bias=(.000055+.00016*(1-saturate(dot(normal,sunPower.xyz))))*(1+index);
    float2 pitch=shadowX.w*float2(.5,1);
    if(display.w<1.5){
        float2 halfTexel=pitch*.58;
        float2 skew=halfTexel*float2(-1,1);
        float z=projected.z-bias;
        return .25*(shadows.SampleCmpLevelZero(depthCompare,uv+halfTexel,z)
                   +shadows.SampleCmpLevelZero(depthCompare,uv-halfTexel,z)
                   +shadows.SampleCmpLevelZero(depthCompare,uv+skew,z)
                   +shadows.SampleCmpLevelZero(depthCompare,uv-skew,z));
    }
    float s=0;
    [unroll] for(int y=-1;y<=1;y++)
        [unroll] for(int x=-1;x<=1;x++)
            s+=shadows.SampleCmpLevelZero(depthCompare,uv+float2(x,y)*pitch,projected.z-bias);
    return s/9;
}
#include "rays.hlsli"
float3 directBRDF(float3 n,float3 v,float3 l,float3 base,float rough,float metallic){
    float3 h=normalize(v+l);
    float nl=saturate(dot(n,l)),nv=max(.001,saturate(dot(n,v)));
    float nh=saturate(dot(n,h)),vh=saturate(dot(v,h));
    float a=rough*rough;
    float k=(rough+1)*(rough+1)/8;
    float f=nh*nh*(a*a-1)+1;
    float D=a*a/(PI*f*f+.000001);
    float G=.25/(lerp(nl,1,k)*lerp(nv,1,k));
    float3 fresnel=lerp(.04,base,metallic);
    fresnel+=(1-fresnel)*pow(1-vh,5);
    return ((1-fresnel)*(1-metallic)*base/PI+D*G*fresnel)*nl;
}
float water(float2 p) {
    float t=eyeTime.w*.32;
    return .51*noise(p*float2(.57,1.3)+t)+.29*noise(p*float2(2,4.5)-t)+.14*noise(p*float2(4,10)+t)+.06*noise(p*float2(9,24)-t);
}
float3 fog(float3 c,float3 view,float distance){
    float l=saturate(dot(-view,sunPower.xyz));
    float density=horizonFog.w+mistVolume.w*step(1.5,display.w);
    float3 haze=mistVolume.rgb*.9+sunlightCloud.rgb*(pow(l,6)*.38+pow(l,32)*zenithScatter.w*6);
    return lerp(c,haze,1-exp(-distance*density));
}
float4 MainPS(RasterData i):SV_Target{
    float3 pos=i.world,delta=eyeTime.xyz-pos;
    float dist=length(delta);
    float3 v=delta/max(.0001,dist),n=normalize(i.normal);
    if(cascadeIndex==2 && params.z==5){
        clip(-dot(n,v)-.001);
        if(flags.x>0)clip(albedo.Sample(wrapTex,i.uv*params.w).a-.45);
        return float4(fog(inkColor.xyz,v,dist),1);
    }
    if(dot(n,v)<0)n=-n;
    float2 uv=i.uv*params.w;
    if(params.z==7)uv*=float2(3.875,4);
    if(params.z==8)uv=(pos.xz+pos.y*float2(.34,.71))*.176;
    if(params.z==11){
        float edge=pow(1-saturate(dot(n,v)),2);
        float scan=.5+.5*sin(pos.y*132+eyeTime.w*6);
        clip(.26+.37*edge+.18*scan-hash(floor(i.screen.xy)));
        return float4(.014,.39+.48*edge,.47+.32*scan,1);
    }
    float3 base=baseRough.rgb;
    float rough=baseRough.w,metal=params.x,ao=1;
    if(params.z==13) uv=pos.xz*.218;
    float4 tex=albedo.Sample(wrapTex,uv);
    if(flags.x>0)base*=pow(max(tex.rgb,0),2.2);
    clip(flags.w*lerp(1,tex.a,flags.x)-hash(floor(i.screen.xy))*.9999);
    if(flags.z>0){
        float3 channels=orm.Sample(wrapTex,uv).rgb;
        if(params.z==7||params.z==8)rough=lerp(.3,.91,channels.g);
        else {ao=channels.r;rough*=channels.g;metal*=channels.b;}
    }
    float3 dx=ddx(pos),dy=ddy(pos);
    float2 du=ddx(uv),dv=ddy(uv);
    if(flags.y>0){
        float3 t=dx*dv.y-dy*du.y;
        float3 b=dy*du.x-dx*dv.x;
        float s=sign(du.x*dv.y-du.y*dv.x);
        float3 nt=normals.Sample(wrapTex,uv).xyz*2-1;
        if(dot(t,t)>.0000000001 && dot(b,b)>.0000000001)n=normalize(n*nt.z+s*(normalize(t)*nt.x+normalize(b)*nt.y));
    }
    float damp=0;
    if(params.z==13){
        float2 p=pos.xz;
        float2 grid=abs(frac(p/84+.5)-.5)*84;
        float x=min(grid.x,grid.y), y=max(grid.x,grid.y);
        float2 lane=grid.x<grid.y?p.xy:p.yx;
        float worn=saturate(tex.r*2.86+.21*noise(p*27));
        float crosswalk=step(8.65,y)*step(y,11.9)*step(x,7.64)*step(.41,frac(x*.97));
        float dash=step(abs(x-4),.086)*step(frac(lane.y/7.),.52)*step(14.,y);
        float stopbar=step(abs(y-13),.17)*step(x,7.6);
        float yellow=(step(abs(x-.137),.055)+step(abs(x-7.71),.07))*step(12.9,y);
        float paint=saturate(dash+stopbar+crosswalk+yellow)*worn;
        base=lerp(base,lerp(float3(.46,.52,.54),float3(.88,.42,.045),yellow),paint);
        float2 manhole=float2(x-2.91,y-18.5);
        float lid=length(manhole);
        base=lerp(base,float3(.022,.026,.031)*(.6+.38*sin(lid*176)),1-smoothstep(.32,.335,lid));
        float tire=abs(frac((x+.01)*.25)-.5);
        damp=smoothstep(.27,.71,noise(p*.59)*.35+noise(p*.19)*.45+noise(p*4)*.15+.14*step(.085,abs(tire-.21)));
        base*=.93-.49*damp;
        n=normalize(lerp(float3(0,1,0),n,.31-.24*damp));
        rough=.52-.29*damp;metal=0;
    }
    if(params.z==16){
        float2 a=abs(frac(pos.xz*float2(1.66,2.49))-.5);
        base*=.71+noise(pos.xz*36)*.31;
        base*=1-.7*smoothstep(.466,.495,max(a.x,a.y));
        rough=.345;
    }
    if(params.z==17){
        float2 wall=float2(pos.x+pos.z,pos.y);
        base*=(.55+.55*noise(wall*5)+.18*noise(wall*91))*(.68+.41*noise(wall*float2(4,.35)));
    }
    if(params.z==14 || params.z==15){
        // Recessed rooms and shop interiors behind the glazing.
        float2 p=float2(abs(n.x)>.5?pos.z:pos.x,pos.y-4);
        bool shop=params.z==15;
        float2 t=shop?float2(p.x/1.40,(pos.y-.1)/2.91):p/float2(2.1,3.4);
        float2 cell=floor(t), a=frac(t);
        float seed=hash(cell+floor(pos.xz*.013)*31);
        float2 inward=float2(abs(n.x)>.5?v.z:v.x,v.y)/max(.3,dot(n,v));
        float2 rear=a-inward*.36;
        float2 e=abs(a-.5);
        float shade=step(.16,a.y)*step(a.y,.86)*step(.029,a.x)*step(a.x,.971);
        float open=step(.43,seed);
        float blind=lerp(1,.32+.27*step(.47,frac(a.y*23)),step(.81,seed)*step(.6,a.y));
        float3 room=lerp(float3(.64,.82,1),float3(1,.615,.309),hash(cell+6));
        float ceiling=step(.88,rear.y)*step(rear.y,.94)*step(abs(rear.x-.5),.396);
        float furn=step(.3+hash(floor(rear*float2(9,1)))*.19,rear.y);
        float interior=lerp(.024,.165,furn)+ceiling*1.22;
        interior*=.28+.72*step(abs(rear.x-.5),.47);
        float3 reflected=probe(reflect(-v,n),2)*(.34+.52*pow(1-saturate(dot(v,n)),3));
        if(shop){
            float2 shelving=rear*float2(12,6);
            float goods=hash(floor(shelving)+seed);
            float bottles=step(.14,frac(shelving.x))*step(frac(shelving.y),.68);
            float3 rack=lerp(float3(.16,.1,.07),room*goods,bottles)*(.7+.3*sin(shelving.y*6.28));
            float3 c=lerp(rack,room*(.38+ceiling*1.9),step(.69,rear.y));
            return float4(fog(c*(.13+.82*open)+reflected*.72,v,dist),1);
        }
        float3 c=lerp(float3(.017,.024,.041),reflected+room*interior*open*blind,shade);
        c*=1-.68*step(.486,e.x);
        return float4(fog(c,v,dist),1);
    }
    if(params.z==12){
        float2 leather=(pos.xy+.71*pos.z)*815;
        float pores=hash(floor(leather));
        base*=.61+.72*pores;
        rough=.58+.21*pores;
    }
    if(params.z==10){
        float2 t=abs(uv-.5)*2;
        float edge=1-smoothstep(.65,.985,pow(pow(t.x,4)+pow(t.y,4),.25));
        clip(edge-hash(floor(i.screen.xy))-.005);
        return float4(.004,.005,.008,1);
    }
    if(params.z==7){
        float2 p=i.uv*float2(15.5,16);
        float ripple=noise(p*3.1)*.42+noise(p*11.6)*.28+noise(p*37)*.3;
        float grain=noise(p*131);
        float streak=abs(frac(p.x/3.81+.485+noise(p.yy*.074)*.04)-.5);
        float tracks=smoothstep(.05,.156,abs(streak-.22));
        float vein=1-smoothstep(.001,.018,abs(noise(p*.77+noise(p*3)*.31)-.5));
        base*= (.51+ripple*.75+grain*.43)*(.61+.39*tracks)*(.80+.33*noise(p*float2(1,.061)));
        base*=1-vein*.28*smoothstep(.37,.78,noise(p*.25));
        float patch=smoothstep(.48,.77,noise(p*.17)*.63+noise(p*float2(.81,.3))*.37);
        base*=lerp(1,.6,patch);
        rough=lerp(.64*rough+.13*grain+.11*tracks,.14+.23*grain,patch);
        float grainScale=.24*saturate(9./dist);
        n=normalize(n+float3(grain-.5,0,noise(p*121)-.5)*grainScale);
    }
    if(params.z==8 || params.z==9){
        float2 p=pos.xz+pos.y*float2(.37,.73);
        float f=noise(p*.23)*.36+noise(p*.86)*.29+noise(p*2.82)*.21+noise(p*11.)*.14;
        base*=.24+1.26*f;
        if(params.z==8){
            float crack=abs(frac(pos.y*.32+.4*noise(p*.12)+.27*f)-.5);
            base*=.72+.28*smoothstep(.0,.058,crack);
            base=lerp(base,base*float3(.46,.81,.38),smoothstep(.51,.86,f+.18*n.y));
            n=normalize(n+.23*float3(noise(p*2.53)-.5,noise(p*4.1)-.5,noise(p*5.)-.5));
        }else base*=.72+.52*noise(p*13.);
    }
    if(params.z==1){
        float3 facing=abs(n);
        float2 p=(facing.y>max(facing.x,facing.z)?pos.xz:facing.x>facing.z?pos.zy:pos.xy)*params.w;
        p=float2(.86*p.x+.52*p.y,.86*p.y-.52*p.x);
        float l=noise(p*.52);
        float g=noise(p*3.3+l);
        float d=noise(p*22.1);
        float m=noise(p*82);
        float gray=l*.35+g*.28+d*.23+m*.14;
        base*=.49+gray*.94;
        base*=lerp(.63,1,smoothstep(.22,.38,gray));
        base=lerp(base,float3(.12,.19,.042)*(.57+d),shallowAccent.w*smoothstep(.46,.69,l*.57+g*.27+d*.16+n.y*.12));
        float height=(g*.019+d*.004+m*.0013)/params.w;
        float3 ax=cross(dy,n),ay=cross(n,dx);
        float det=dot(dx,ax);
        n=normalize(n-sign(det)*(ddx(height)*ax+ddy(height)*ay)/max(abs(det),.0000002));
    }
    if(params.z==2)base*=lerp(.42,1.26,i.uv.y)*(.86+.24*sin(pos.z*2+pos.x*5));
    if(params.z==3){
        float2 p=pos.xz;
        float w=water(p);
        float2 gradient=(w-float2(water(p+float2(.06,0)),water(p+float2(0,.06))))*float2(1.56,2.25);
        n=normalize(float3(gradient.x,1,gradient.y));
        float3 r=reflect(-v,n);
        float fres=pow(1-saturate(dot(v,n)),4);
        float shadow=shadowPCF(pos, float3(0,1,0));
        float3 surface=lerp(base,shallowAccent.rgb,smoothstep(.22,.76,w));
        float spec=saturate(dot(r,sunPower.xyz));
        surface=lerp(surface,min(sky(r,false),1.5),fres*.53+.055)*(.68+.32*shadow);
        surface+=sunlightCloud.rgb*(pow(spec,510)*6+.41*pow(spec,36))*shadow;
        return float4(fog(surface,v,dist),1);
    }
    rough=clamp(rough,.09,1);
    float shadow=shadowPCF(pos,n);
    [branch] if(raySettings.x>0 && raySettings.z>0 && dist<raySettings.y && dot(n,sunPower.xyz)>0) {
        float t; if(rayHit(pos+n*.007,sunPower.xyz,true,t)>=0)shadow=0;
    }
    float hemi=.48+.52*saturate(n.y*.5+.5);
    float3 color=base*ambientFill.rgb*ambientFill.w*hemi*ao*(1-.62*metal);
    color+=directBRDF(n,v,sunPower.xyz,base,rough,metal)*sunlightCloud.rgb*sunPower.w*shadow*2.52;
    float3 r=reflect(-v,n);
    [branch] if(raySettings.x>0 && rough<=raySettings.w && dist<raySettings.y){
        float3 F0=lerp(.04,base,metal);
        float3 F=F0+(max(1-rough,F0)-F0)*pow(1-saturate(dot(n,v)),5);
        float3 bg=sky(r,false);
        color+=reflectionRay(pos,n,r,bg)*F*ao*(1-.76*rough);
    }else if(shadowY.w>0){
        float3 F0=lerp(.04,base,metal);
        float3 F=F0+(max(1-rough,F0)-F0)*pow(1-saturate(dot(n,v)),5);
        color+=ao*(probe(r,rough*8)*F+probe(n,7)*base*(1-metal)*.38);
    }else color+=lerp(.04,base,metal)*lerp(.4,.045,rough)*lerp(horizonFog.rgb,zenithScatter.rgb,saturate(r.y))*ao;
    if(params.z==2)color+=base*.46*saturate(dot(-n,sunPower.xyz));
    [loop] for(int j=0;j<(int)display.z;j++){
        Light lt=lights[j];
        float3 dir=lt.positionRange.xyz-pos;
        float len=max(.001,length(dir));dir/=len;
        float falloff=saturate(1-len/lt.positionRange.w);
        float cone=lt.radianceCos.w< -1?1:smoothstep(lt.radianceCos.w,min(1,lt.radianceCos.w+.08),dot(-dir,lt.axis.xyz));
        color+=directBRDF(n,v,dir,base,rough,metal)*lt.radianceCos.rgb*falloff*falloff*cone*6;
    }
    if(params.z==7){
        float3 reflection=probe(r,rough*7);
        color+=reflection*pow(1-saturate(dot(n,v)),5)*(1-rough)*.21*(.38+.62*shadow);
    }
    if(params.z==6){
        float coat=.046+.79*pow(1-saturate(dot(n,v)),4);
        float2 q=normalize(r.xz+float2(.00001,.00001));
        float ridge=.018+.094*noise(q*6+pos.xz*.015)+.069*noise(q*33+pos.xz*.083);
        float2 local=pos.xz+q*13;
        float trees=noise(local*.92)*.45+noise(local*3.62)*.3+noise(local*8.1)*.25;
        ridge+=.21*smoothstep(.43,.68,trees);
        float3 env=lerp(float3(.012,.015,.017),float3(.104,.103,.098),saturate(-r.y));
        env=lerp(env,sky(r,true),smoothstep(ridge-.043,ridge+.042,r.y));
        float horizonLine=1-smoothstep(.008,.024,abs(r.y+.10));
        env+=float3(.41,.4,.37)*horizonLine;
        env=lerp(env,probe(r,rough*4),smoothstep(.32,.78,r.y)*.61);
        color*=.48+.55*smoothstep(-.55,.24,r.y);
        color+=base*.034*noise(pos.xz*174+pos.y*101)*shadow;
        color+=env*(coat+metal*.25)*(.54+.46*shadow);
        color+=sunlightCloud.rgb*pow(saturate(dot(r,sunPower.xyz)),770)*shadow*2;
    }
    if(params.z==5){
        float nl=dot(n,sunPower.xyz);
        float band=smoothstep(toon.x-toon.y,toon.x+toon.y,nl)*smoothstep(.08,.82,shadow);
        float second=smoothstep(-.58,-.36,nl);
        float3 dark=shadeTint.rgb*(.68+.32*second)+ambientFill.rgb*shadeTint.a;
        float3 key=lerp(float3(1,1,1),sunlightCloud.rgb,.47)*(.75+sunPower.w*.16);
        float3 cel=base*lerp(dark,key,band)*(.58+.42*ao);
        float glint=dot(n,normalize(v+sunPower.xyz));
        cel+=smoothstep(.965-.1*rough,.982-.1*rough,glint)*toon.z*band*lerp(float3(1,1,1),base,metal);
        cel+=rimTint.rgb*rimTint.a*smoothstep(.52,.92,1-saturate(dot(n,v)))*saturate(.55+nl);
        color=lerp(color,cel,toon.w);
    }
    if(params.z==13 && raySettings.w == -1){
        float2 screenUV=float2(dot(-v,rightTan.xyz)/rightTan.w,-dot(-v,upTan.xyz)/upTan.w)/max(.001,dot(-v,forwardFar.xyz))*.5+.5;
        float2 p=pos.xz;
        float2 offset=float2(noise(p*16.4)-.5,noise(p*31)-.5);
        float roughSpread=.034-.028*damp;
        float2 q=screenUV+(offset+float2(.2,.47)*(tex.r-.5))*roughSpread;
        float3 mirror=0;
        [unroll]for(int b=-3;b<=3;b++)mirror+=pavementReflection.SampleLevel(clampTex,q+float2(b*.0006,b*roughSpread*.218),0).rgb;
        float f=.09+.39*damp+.25*pow(1-saturate(dot(v,n)),4);
        color=color*.77+mirror*(f/7);
        float3 car=pos-lights[14].positionRange.xyz;
        float2 a=lights[14].axis.xz;
        float2 rel=float2(dot(car.xz,a),dot(car.xz,float2(-a.y,a.x)));
        float contact=1-smoothstep(.78,1.27,length(rel/float2(2.45,1.18)));
        float boots=1-smoothstep(.12,.83,length(pos.xz-lights[15].positionRange.xz));
        color*=1-.88*max(contact,boots*lights[15].positionRange.w);
    }
    if(params.z==4)color=base;
    color+=params.y*base;
    return float4(fog(color,v,dist),1);
}
float4 BloomPS(Quad i):SV_Target{
    float3 total=0;
    [unroll] for(int y=-2;y<=2;y++)
        [unroll] for(int x=-2;x<=2;x++){
            float3 s=scene.SampleLevel(clampTex,i.uv+float2(x,y)*display.xy*2.1,0).rgb;
            total+=max(0,min(s,8)-.83);
        }
    return float4(total/25,1);
}
float depthAt(float2 uv) {
    float z=depthMap.SampleLevel(clampTex,uv,0);
    return Near*forwardFar.w/(forwardFar.w-z*(forwardFar.w-Near));
}
float occlusion(float2 uv){
    float z=depthAt(uv);
    if(z>85)return 1;
    float radius=clamp(88/z,2,30);
    float sum=0;
    [unroll] for(int j=0;j<6;j++){
        float angle=j*PI/6;
        float2 offset=float2(cos(angle),sin(angle))*display.xy*radius*(.52+(j%2)*.48);
        float a=z-depthAt(uv+offset),b=z-depthAt(uv-offset);
        float v=max(a,b);
        sum+=saturate((a+b-.008*z)*4)*saturate(1-v*.55);
    }
    return 1-sum*.075;
}
float luminance(float3 c){return dot(c,float3(.21,.715,.075));}
float4 ResolvePS(Quad i):SV_Target {
    float2 uv=i.uv;
    float3 c=scene.SampleLevel(clampTex,uv,0).rgb;
    if(display.w>0){
        float2 px=display.xy;
        float3 a=scene.SampleLevel(clampTex,uv+float2(px.x,0),0).rgb;
        float3 b=scene.SampleLevel(clampTex,uv-float2(px.x,0),0).rgb;
        float3 d=scene.SampleLevel(clampTex,uv+float2(0,px.y),0).rgb;
        float3 e=scene.SampleLevel(clampTex,uv-float2(0,px.y),0).rgb;
        float edge=abs(luminance(a-b))+abs(luminance(d-e));
        c=lerp(c,(a+b+d+e)*.25,.31*smoothstep(.07,.42,edge));
        if(display.w>1)c*=occlusion(uv);
        float3 glow=0;
        [unroll] for(int y=-2;y<=2;y++)
            [unroll] for(int x=-2;x<=2;x++)
                glow+=bloom.SampleLevel(clampTex,uv+float2(x,y)*px*5.5,0).rgb;
        c+=glow*(grade.w/21);
    }
    if(raySettings.y<0){
        float2 screenPos=uv-.5;
        float amount=saturate(-raySettings.y-1);
        float outside=smoothstep(.13,.37,abs(screenPos.x)+max(0,-screenPos.y)*.4);
        if(amount>.17 && outside>0){
            float2 march=(uv-float2(.5,.39))*amount*.027*outside;
            float3 accum=0;
            [unroll]for(int i=1;i<=5;i++)accum+=scene.SampleLevel(clampTex,uv-march*(i*.2),0).rgb;
            c=lerp(c,accum*.2,.64*outside);
        }
        c*=1-.41*dot(screenPos,screenPos);
        c=lerp(c*float3(.91,.985,1.08),c*float3(1.047,1,.97),smoothstep(.033,.7,luminance(c)));
    }
    c*=grade.x*(1-.36*dot(uv-.5,uv-.5));
    c=saturate((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14));
    c=pow(c,1/2.2);
    c=(c-.5)*grade.y+.5;
    c=lerp(luminance(c),c,grade.z);
    if(raySettings.w<0){
        c+=.024*(hash(floor(i.p.xy)+frac(eyeTime.w))-.5);
        c+=float3(.006,.012,.026)*(1-saturate(luminance(c)*3));
    }
    float4 hud=overlay.SampleLevel(clampTex,uv,0);
    return float4(saturate(c)*(1-hud.a)+hud.rgb,1);
}

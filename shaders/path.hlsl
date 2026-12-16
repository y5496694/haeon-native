// Camera rays, finite light visibility and multi-bounce transport. This shader
// has two traversal implementations, selected when compiling the pipeline.
struct Node { float4 lo; float4 hi; };
struct Triangle { float4 a, e, f, base; };
struct Normals { float4 a, b, c, ab, cm; };
struct Light { float4 positionRange, radianceCos, axis; };
cbuffer View : register(b0){
    float4 eyeTime,rightTan,upTan,forwardFar,sunPower,sunlightCloud,ambientFill,horizonFog,zenithScatter;
    float4 mistVolume, grade, display, shadowX, shadowY, cascade[2];
    Light lights[16];
    float4 raySettings;
    uint width,height,bounces,sampleIndex;
}
StructuredBuffer<Triangle> triangles:register(t0);
StructuredBuffer<Normals> normals:register(t1);
#ifdef DXR
RaytracingAccelerationStructure scene : register(t2);
#else
StructuredBuffer<Node> nodes:register(t2);
#endif
RWTexture2D<float4> outputImage:register(u0);
RWStructuredBuffer<float4> history:register(u1);
RWStructuredBuffer<float4> guide:register(u2);
RWStructuredBuffer<float4> filtered:register(u3);
cbuffer FilterPass : register(b1){uint stride;uint passCount;}

StructuredBuffer<uint4> mapInfo:register(t3);
StructuredBuffer<uint> rgba:register(t4);
float4 pixel(uint pos){
    uint c=rgba[pos];
    return float4(c&255u,(c>>8)&255u,(c>>16)&255u,c>>24)/255.;
}
float4 bilinear(uint id,float2 uv,bool panorama){
    uint4 row=mapInfo[id];
    float2 coord=frac(uv)*float2(row.yz)-.5;
    if(panorama)coord.y=clamp(uv.y*row.z-.5,0.,float(row.z-1));
    float2 w=frac(coord);
    uint2 a=uint2(int2(floor(coord))+int2(row.yz))%row.yz;
    uint2 b=(a+1u)%row.yz;
    uint y=row.x+a.y*row.y,z=row.x+b.y*row.y;
    return lerp(lerp(pixel(y+a.x),pixel(y+b.x),w.x),
                lerp(pixel(z+a.x),pixel(z+b.x),w.x),w.y);
}
float4 sampleImage(uint base,float2 uv,float footprint,bool panorama){
    uint4 size=mapInfo[base];
    float lod=clamp(log2(max(1.,max(size.y,size.z)*footprint)),0.,float(size.w-1));
    uint lo=(uint)lod;
    float4 c=bilinear(base+lo,uv,panorama);
    if(lod>lo)c=lerp(c,bilinear(base+lo+1,uv,panorama),lod-lo);
    return c;
}
float2 coords(Normals ns,float2 bary){
    return ns.ab.xy*(1-bary.x-bary.y)+ns.ab.zw*bary.x+ns.cm.xy*bary.y;
}
// Stochastic coverage, evaluated at candidate intersections on both traversals.
// The hash is order independent. Transparent layers also affect shadow rays.
bool covered(uint id,float2 bary,uint seed){
    if(!mapInfo[0].y)return true;
    Normals ns=normals[(uint)triangles[id].e.w];
    float opacity=ns.c.w;
    uint albedo=mapInfo[(uint)ns.cm.z].x;
    if(albedo)opacity*=bilinear(albedo,coords(ns,bary),false).a;
    uint n=seed ^ (id*2246822519u);
    n=(n^(n>>16))*0x7feb352du;
    n=(n^(n>>15))*0x846ca68bu;
    return opacity>float(n>>8)*(1./16777216.);
}

struct Hit { int id; float t; float2 uv; };
Hit intersect(float3 origin,float3 dir,float farT,bool shadow,uint seed){
    Hit h;h.id=-1;h.t=farT;h.uv=0;
#ifdef DXR
    RayDesc ray;ray.Origin=origin;ray.Direction=dir;ray.TMin=.001;ray.TMax=farT;
    RayQuery<RAY_FLAG_NONE> q;
    q.TraceRayInline(scene, shadow ? RAY_FLAG_ACCEPT_FIRST_HIT_AND_END_SEARCH : (mapInfo[0].y ? RAY_FLAG_NONE : RAY_FLAG_FORCE_OPAQUE), 255, ray);
    while(q.Proceed()){
        if(q.CandidateType()==CANDIDATE_NON_OPAQUE_TRIANGLE){
            uint index=q.CandidatePrimitiveIndex();
            if((!shadow || triangles[index].a.w>0) && covered(index,q.CandidateTriangleBarycentrics(),seed))
                q.CommitNonOpaqueTriangleHit();
        }
    }
    if(q.CommittedStatus()==COMMITTED_TRIANGLE_HIT){
        h.id=int(q.CommittedPrimitiveIndex());h.uv=q.CommittedTriangleBarycentrics();h.t=q.CommittedRayT();
    }
#else
    float3 inv=(step(0.,dir)*2.-1.)/max(abs(dir),1e-8);
    uint i=0;
    [loop] while(i<(uint)raySettings.x){
        Node n=nodes[i];
        float3 p=(n.lo.xyz-origin)*inv,r=(n.hi.xyz-origin)*inv;
        float3 a=min(p,r),b=max(p,r);
        if(max(max(a.x,a.y),max(.001,a.z))>min(min(b.x,b.y),min(h.t,b.z))){i=(uint)n.lo.w;continue;}
        uint bits=uint(n.hi.w);
        [loop]for(uint j=0;j<(bits&7);++j){
            uint id=(bits>>3)+j;
            Triangle m=triangles[id];
            if(shadow && m.a.w==0)continue;
            float3 d=origin-m.a.xyz,v=cross(dir,m.f.xyz),q=cross(d,m.e.xyz);
            float det=dot(m.e.xyz,v);
            if(abs(det)<1.e-9)continue;
            float s=dot(d,v)/det,t=dot(dir,q)/det,u=dot(m.f.xyz,q)/det;
            if(s>=0 && t>=0 && s+t<=1 && u>.001 && u<h.t){
                if(!covered(id,float2(s,t),seed))continue;
                h.id=int(id);h.uv=float2(s,t);h.t=u;
                if(shadow)return h;
            }
        }
        ++i;
    }
#endif
    return h;
}
float rng(inout uint s){
    s=s*747796405u+2891336453u;
    uint u=((s>>((s>>28u)+4u))^s)*277803737u;
    return float(((u>>22u)^u)>>8u)*(1./16777216.);
}
float3 hemisphere(float3 n,inout uint s){
    float u=rng(s), angle=6.2831853*rng(s);
    float3 x=normalize(cross(abs(n.y)>.98?float3(1,0,0):float3(0,1,0),n));
    return n*sqrt(1-u)+sqrt(u)*(x*cos(angle)+cross(n,x)*sin(angle));
}
float3 sky(float3 dir,float cone){
    if(mapInfo[0].x && shadowY.w>0){
        float2 uv=float2(.5+atan2(dir.z,dir.x)*.15915494,acos(clamp(dir.y,-1.,1.))*.31830989);
        return pow(max(0.,sampleImage(mapInfo[0].x,uv,cone*.15915494,true).rgb),2.2)*shadowY.w;
    }
    float y=saturate(dir.y);
    float3 color=lerp(horizonFog.rgb,zenithScatter.rgb,sqrt(y));
    return color*(dir.y<0?.24:1)+sunPower.w*sunlightCloud.rgb*pow(saturate(dot(sunPower.xyz,dir)),1200)*4;
}
float3 lit(float3 n,float3 v,float3 l,float3 color,float metal,float rough){
    float3 h=normalize(v+l);
    float nl=saturate(dot(n,l)),nv=max(.001,dot(n,v)),nh=saturate(dot(n,h));
    float3 F0=lerp(.04,color,metal);
    float3 F=F0+(1-F0)*pow(1-saturate(dot(v,h)),5);
    float a=max(.003,rough*rough),d=nh*nh*(a*a-1)+1,k=.125*(rough+1)*(rough+1);
    float D=a*a/(3.141593*d*d);
    float V=.25/(lerp(nv,1,k)*lerp(nl,1,k));
    return ((1-metal)*(1-F)*color*.31831+F*D*V)*nl;
}
[numthreads(8,8,1)]
void Integrate(uint3 tid:SV_DispatchThreadID){
    if(tid.x>=width||tid.y>=height)return;
    uint idx=tid.y*width+tid.x;
    uint s=idx+sampleIndex*1597334677u;
    float2 jitter=float2(rng(s),rng(s));
    float2 screen=((float2(tid.xy)+jitter)/float2(width,height)*2-1)*float2(rightTan.w,-upTan.w);
    float3 d=normalize(forwardFar.xyz+screen.x*rightTan.xyz+screen.y*upTan.xyz);
    float4 surface=0;float material=0;
    float3 o=eyeTime.xyz,throughput=1,light=0;
    float cone=2*upTan.w/height, radius=0;
    [loop]for(uint depth=0;depth<=bounces;depth++){
        Hit hit=intersect(o,d,raySettings.y,false,s);
        if(hit.id<0){light+=throughput*sky(d,cone);break;}
        Triangle tri=triangles[hit.id];
        Normals ns=normals[(uint)tri.e.w];
        float3 gn=normalize(cross(tri.e.xyz,tri.f.xyz));
        if(dot(gn,d)>0)gn=-gn;
        float3 n=ns.a.xyz*(1-hit.uv.x-hit.uv.y)+ns.b.xyz*hit.uv.x+ns.c.xyz*hit.uv.y;
        n=dot(n,n)>1e-9?normalize(n):gn;
        if(dot(n,gn)<0)n=-n;
        if(dot(n,d)>-.0001)n=gn;
        float3 pos=o+d*hit.t;
        o=pos+.003*gn;
        float3 albedo=tri.base.rgb;
        float rough=clamp(ns.a.w,.05,1),metal=saturate(tri.f.w);
        float occlusion=1.;
        radius+=cone*hit.t;
        uint3 maps=mapInfo[(uint)ns.cm.z].xyz;
        if(any(maps)){
            float2 uv=coords(ns,hit.uv);
            float2 du=ns.ab.zw-ns.ab.xy,dv=ns.cm.xy-ns.ab.xy;
            float det=du.x*dv.y-du.y*dv.x;
            float area=max(length(cross(tri.e.xyz,tri.f.xyz)),1e-9);
            float footprint=radius*sqrt(abs(det)/area)/max(.15,abs(dot(gn,d)));
            if(maps.x)albedo*=pow(max(0.,sampleImage(maps.x,uv,footprint,false).rgb),2.2);
            if(maps.z){
                float3 orm=sampleImage(maps.z,uv,footprint,false).rgb;
                occlusion=orm.r;
                rough=clamp(rough*orm.g,.05,1.);
                metal*=orm.b;
            }
            if(maps.y && abs(det)>1e-9){
                float3 t=(tri.e.xyz*dv.y-tri.f.xyz*du.y)*sign(det);
                float3 b=(tri.f.xyz*du.x-tri.e.xyz*dv.x)*sign(det);
                t-=n*dot(t,n);
                if(dot(t,t)>1e-12){
                    t=normalize(t);
                    b=cross(n,t)*sign(dot(cross(n,t),b));
                    float3 m=sampleImage(maps.y,uv,footprint,false).rgb*2-1;
                    float3 v=t*m.x+b*m.y+n*m.z;
                    if(dot(v,gn)>1e-5 && dot(v,d)<0)n=normalize(v);
                }
            }
        }
        if(depth==0){
            surface=float4(n,hit.t);
            material=round(metal*7)+8*round(rough*15)+128*round(dot(albedo,float3(.2126,.7152,.0722))*63)+8192*float(tri.base.w>0);
        }
        if(ns.b.w==4){ light+=throughput*albedo*(1+tri.base.w);break; }
        float3 local=albedo*tri.base.w;
        float3 l=sunPower.xyz;
        if(dot(l,n)>0 && (raySettings.z==0 || intersect(o,l,raySettings.y,true,s).id<0))
            local+=sunPower.w*sunlightCloud.rgb*lit(n,-d,l,albedo,metal,rough);
        [loop]for(uint j=0;j<(uint)display.z;j++){
            Light src=lights[j];
            float3 to=src.positionRange.xyz-pos;
            float dist=length(to);
            if(dist>=src.positionRange.w || dist<=.006)continue;
            l=to/dist;
            if(dot(l,n)<=0)continue;
            float att=saturate(1-dist/src.positionRange.w);
            att=att*att/(1+dist*dist);
            if(src.radianceCos.w>-1)att*=smoothstep(src.radianceCos.w,src.radianceCos.w+.06,dot(-l,src.axis.xyz));
            if(att>0 && intersect(o,l,dist-.004,true,s+j).id<0)
                local+=src.radianceCos.rgb*att*lit(n,-d,l,albedo,metal,rough);
        }
        if(depth==bounces)local+=occlusion*albedo*ambientFill.rgb*ambientFill.w*(.34+.16*n.y);
        float air=exp(-horizonFog.w*hit.t);
        light+=throughput*lerp(mistVolume.rgb,local,air);
        throughput*=air;
        if(depth>=bounces)break;
        float3 F0=lerp(.04,albedo,metal);
        float3 F=F0+(1-F0)*pow(1-saturate(dot(n,-d)),5);
        float chance=clamp(max(F.r,max(F.g,F.b)),.1,.95);
        if(rng(s)<chance){
            d=normalize(lerp(reflect(d,n),hemisphere(n,s),rough*rough));
            cone+=rough*rough*.22;
            throughput*=F/chance;
        }else{
            d=hemisphere(n,s);
            cone+=.42;
            throughput*=occlusion*albedo*(1-F)*(1-metal)/(1-chance);
        }
        if(dot(d,gn)<=0 || max(throughput.r,max(throughput.g,throughput.b))<.001)break;
    }
    float3 sampleColor=min(max(0.,light),48.);
    if(sampleIndex>0)sampleColor=lerp(history[idx].rgb,sampleColor,1./(sampleIndex+1));
    history[idx]=float4(sampleColor,material);
    guide[idx]=surface;
    outputImage[tid.xy]=float4(sampleColor,1);
}

// Two dilated edge-aware kernels. Leave the floating-point accumulation untouched.
[numthreads(8,8,1)]
void Filter(uint3 tid:SV_DispatchThreadID){
    if(tid.x>=width||tid.y>=height)return;
    uint idx=tid.y*width+tid.x;
    float4 center=guide[idx];
    float material=history[idx].w;
    float3 here=stride==1?history[idx].rgb:filtered[idx].rgb;
    float3 radiance=0;
    float total=0;
    float rough=float((uint(material)>>3)&15)/15.;
    float sharpness=lerp(.29,.055,rough)*sqrt(sampleIndex+1.);
    float widthZ=max(.008,center.w*upTan.w*stride*8/height);
    if(center.w>0){
        [loop]for(int y=-2;y<=2;++y)[loop]for(int x=-2;x<=2;++x){
            int2 q=int2(tid.xy)+int2(x,y)*int(stride);
            if(any(q<0)||any(q>=int2(width,height)))continue;
            uint k=uint(q.y)*width+uint(q.x);
            float4 other=guide[k];
            if(history[k].w!=material||other.w<=0)continue;
            float w=exp2(-.48*(x*x+y*y)-abs(other.w-center.w)/widthZ);
            w*=pow(saturate(dot(center.xyz,other.xyz)),18.);
            float3 color=stride==1?history[k].rgb:filtered[k].rgb;
            float3 delta=abs(color-here)/(max(color,here)+.12);
            w*=exp2(-sharpness*dot(delta,delta));
            radiance+=w*color;total+=w;
        }
    }
    float3 result=total>1e-7?radiance/total:here;
    if(stride==1 && passCount>1)filtered[idx]=float4(result,1);
    else outputImage[tid.xy]=float4(result,1);
}

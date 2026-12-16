struct Node { float4 lo; float4 hi; };
struct Triangle { float4 p; float4 e; float4 f; float4 base; };
StructuredBuffer<Node> hierarchy:register(t9);
StructuredBuffer<Triangle> primitives:register(t10);

// Closest-hit reflections and early-out visibility rays in world coordinates.
int rayHit(float3 origin,float3 dir,bool visibility,out float t){
    float3 inv=(step(0.,dir)*2.-1.)/max(abs(dir),1e-7);
    uint index=0;int hit=-1;
    t=raySettings.y;
    [loop] while(index<(uint)raySettings.x){
        Node b=hierarchy[index];
        float3 a=(b.lo.xyz-origin)*inv,c=(b.hi.xyz-origin)*inv;
        float3 lo=min(a,c),hi=max(a,c);
        if(max(max(lo.x,lo.y),max(0.,lo.z))>min(min(hi.x,hi.y),min(t,hi.z))){
            index=(uint)b.lo.w;continue;
        }
        uint packed=(uint)b.hi.w;
        [loop] for(uint k=0;k<(packed&7);k++){
            uint tri=(packed>>3)+k;
            Triangle m=primitives[tri];
            if(visibility && m.p.w==0)continue;
            float3 p=cross(dir,m.f.xyz),delta=origin-m.p.xyz;
            float det=dot(m.e.xyz,p);
            if(abs(det)<1.e-8)continue;
            float u=dot(delta,p)/det;
            float3 q=cross(delta,m.e.xyz);
            float v=dot(dir,q)/det,d=dot(m.f.xyz,q)/det;
            if(u>=0 && v>=0 && u+v<=1 && d>.001 && d<t){
                hit=(int)tri;t=d;if(visibility)return hit;
            }
        }
        index++;
    }
    return hit;
}
float3 reflectionRay(float3 p,float3 n,float3 d,float3 background){
    float dist;int hit=rayHit(p+n*.006,d,false,dist);
    [branch] if(hit<0)return background;
    Triangle tri=primitives[hit];
    float3 r=normalize(cross(tri.e.xyz,tri.f.xyz));
    if(dot(d,r)>0)r=-r;
    float3 h=p+n*.006+d*dist;
    float sun=saturate(dot(r,sunPower.xyz))*shadowPCF(h,r);
    float3 value=tri.base.rgb*(ambientFill.rgb*ambientFill.w*(.55+.35*r.y)+sunlightCloud.rgb*sunPower.w*sun*.74+tri.base.w);
    return lerp(background,value,1-smoothstep(.76,1.,dist/raySettings.y));
}

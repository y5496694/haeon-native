#version 300 es
precision highp float;
layout(location=0) in vec3 point;
layout(location=1) in vec3 normal;
layout(location=2) in float category;
layout(location=3) in vec4 color;
layout(location=4) in vec2 uv;
layout(location=5) in vec4 tree;
layout(location=6) in vec3 variety;
uniform vec3 eye;
uniform highp int mirrorPass;
uniform mat3 axes;
uniform vec2 tanFov;
uniform int kind;
uniform float shadowScale;
out vec3 world,n,col;
out vec2 st;
flat out int type;
uniform vec3 light;
vec3 sunClip(vec3 p,float w){
 vec3 d=p-vec3(-5,0,24);
 return vec3((d.xz-d.y*light.xz/light.y)/w,-d.y/780.);
}
void main(){
 world=point; n=normal;st=uv;type=int(category+.1);col=color.rgb;
 if(kind==1)type=20;
 if(kind==2){
  type=21;
  int id=gl_VertexID%6;
  vec2 corner=vec2(id==1||id==2||id==4?1.:0.,id==2||id==4||id==5?1.:0.);
  vec3 aim=shadowScale>0.?light:normalize(eye-(tree.xyz+vec3(0.,tree.w*.54,0.)));
  vec3 lateral=normalize(vec3(aim.z,0.,-aim.x)+vec3(.00001,0,0));
  vec3 up=mix(vec3(0,1,0),cross(aim,lateral),shadowScale>0.?0.:smoothstep(.52,1.,aim.y));
  world=tree.xyz+vec3(0,tree.w*.53,0)+up*((corner.y-.53)*tree.w)+lateral*((corner.x-.5)*variety.x);
  float region=variety.z;
  float anchor=region<.5?.005:region<1.5?.119:-.006;
  world-=anchor*lateral*variety.x;
  world.y-=.047*tree.w;
  st=(vec2(mod(region,2.),floor(region*.5))+vec2(corner.x,1.-corner.y))*.5;
  n=normalize(vec3(lateral.x*(corner.x-.5),corner.y*.7+.13,lateral.z*(corner.x-.5)));
  col=vec3(variety.y*.98,variety.y,variety.y*.96)*mix(vec3(.49,.44,.38),vec3(1.22,1.22,1.22),corner.y);
 }
 if(shadowScale>0.){gl_Position=vec4(sunClip(world,shadowScale),1);return;}
 vec3 q=world;if(mirrorPass==1)q.z=15.4-q.z;vec3 p=axes*(q-eye);float near=.12,far=720.;
 gl_Position=vec4(p.xy/tanFov,((far+near)*p.z-2.*near*far)/(far-near),p.z);
}

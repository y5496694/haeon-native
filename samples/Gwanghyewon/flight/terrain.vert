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
uniform mat3 axes;
uniform vec2 tanFov;
uniform int kind;
uniform float shadowScale;
out vec3 world,n,col;
out vec2 st;
flat out int type;
uniform vec3 light;
vec3 sunClip(vec3 p,float w){
 vec3 d=p-vec3(0,0,25);
 return vec3((d.xz-d.y*light.xz/light.y)/w,-d.y/780.);
}
void main(){
 world=point; n=normal;st=uv;type=int(category+.1);col=color.rgb;
 if(kind==1)type=20;
 if(kind==2){
  type=21;
  int id=gl_VertexID%6;
  vec2 corner=vec2(id==1||id==2||id==4?1.:0.,id==2||id==4||id==5?1.:0.);
  float a=tree.x*33.5+tree.z*.31+(gl_VertexID>5?1.57079:0.);
  vec3 lateral=vec3(cos(a),0.,sin(a));
  world=tree.xyz+vec3(.0,corner.y*tree.w,.0)+lateral*((corner.x-.5)*variety.x);
  st=vec2((variety.z+corner.x)*.25,1.-corner.y);
  n=normalize(vec3(lateral.x*(corner.x-.5),corner.y*.82,lateral.z*(corner.x-.5)));
  col=vec3(variety.y*.92,variety.y*.94,variety.y*.98);
 }
 if(shadowScale>0.){gl_Position=vec4(sunClip(world,shadowScale),1);return;}
 vec3 p=axes*(world-eye);float near=.24,far=10600.;
 gl_Position=vec4(p.xy/tanFov,((far+near)*p.z-2.*near*far)/(far-near),p.z);
}

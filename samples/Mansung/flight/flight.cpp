// Haeon Native · web aerial observer. Position is metres east / up / south.
#include "math.hpp"
#include <cstdint>
using namespace hn;
namespace {
struct Block {float x,z,w,d,c,s,roof;};
Block walls[4096]; int count;
int16_t dem[1025*1025];
struct Flight {
 V p,velocity;
 float yaw,pitch,roll,speed,above,contact,mode,time;
} a;
float ground(float x,float z){
 float u=x*2+512,v=z*2+512;
 int i=int(u),j=int(v);float fx=u-i,fy=v-j;
 int16_t *r=dem+j*1025+i;
 return std::lerp(std::lerp(float(r[0]),float(r[1]),fx),std::lerp(float(r[1025]),float(r[1026]),fx),fy)/100;
}
void face(V target){
 V q=target-a.p;a.yaw=atan2f(q.x,-q.z);
 a.pitch=atan2f(q.y,sqrtf(q.x*q.x+q.z*q.z));
}
void resolve(V prev){
 a.p.z=std::clamp(a.p.z,-65.f,182.f);
 float west=std::lerp(-103.f,-49.f,std::clamp((a.p.z-86.f)/46.f,0.f,1.f));
 a.p.x=std::clamp(a.p.x,west,53.f);
 float floor=ground(a.p.x,a.p.z);
 if(a.p.y<floor+1.35f){a.p.y=floor+1.35f;a.velocity.y=std::max(0.f,a.velocity.y);}
 a.p.y=std::min(a.p.y,floor+89);
 for(int i=0;i<count;i++){
  Block b=walls[i];if(a.p.y>b.roof+1.1f)continue;
  float x=a.p.x-b.x,z=a.p.z-b.z;
  if(fabsf(x)>b.w+b.d+2||fabsf(z)>b.w+b.d+2)continue;
  float u=x*b.c+z*b.s,v=z*b.c-x*b.s;
  float dx=b.w+1.05f-fabsf(u),dz=b.d+1.05f-fabsf(v);
  if(dx<=0||dz<=0)continue;
  a.contact=.45f;
  if(prev.y>=b.roof+1.05f){a.p.y=b.roof+1.1f;a.velocity.y=std::max(0.f,a.velocity.y);continue;}
  V n=dx<dz?V{b.c,0,b.s}*std::copysign(1.f,u):V{-b.s,0,b.c}*std::copysign(1.f,v);
  a.p+=n*std::min(dx,dz);
  a.velocity-=n*std::min(0.f,dot(a.velocity,n));
 }
 a.above=a.p.y-ground(a.p.x,a.p.z);a.speed=a.velocity.len();
}
}
extern "C" {
uintptr_t height_buffer(){return uintptr_t(dem);}
uintptr_t body_buffer(){return uintptr_t(walls);}
uintptr_t aircraft(){return uintptr_t(&a);}
float elevation(float x,float z){return ground(std::clamp(x,-255.f,255.f),std::clamp(z,-255.f,255.f));}
void reset(int where,int total){
 count=std::clamp(total,0,4096);a={};
 V eye[]={{5,14.8f,100},{3.5f,1.73f,119.3f},{-30,5.3f,71},{-7,7.2f,51},{-66,13,105},{-26,78,148},{-36.4f,-.99f,177},{52,19,17},{7.25f,3.64f,21}};
 V aim[]={{-1,6.9f,2},{-10.1f,-11.77f,1},{-56,5.3f,52},{-10,10,7},{-80,8,43},{-13,3,36},{-36.4f,4.05f,135},{18,9,-6},{6.7f,4.45f,8}};
 where=std::clamp(where,0,8);a.p=eye[where];face(aim[where]);resolve(a.p);
}
void tick(float dt,float fwd,float right,float climb,float turn,float tilt,float fast,int tour){
 dt=std::clamp(dt,.0001f,.03334f);
 V old=a.p;a.time+=dt;a.contact=std::max(0.f,a.contact-dt);
 if(tour){
  if(!a.mode)a.time=0;
  float ang=.34f-a.time*.088f;
  V center{-5,8,10};
  float r=56+8*(1-cosf(a.time*.123f));
  a.p=center+V{sinf(ang)*54.f,20+9*(1-cosf(a.time*.16f)),cosf(ang)*r};
  a.velocity=a.mode?(a.p-old)/dt:V{};face(center);a.roll=.013f*sinf(a.time*.53f);
 }else{
  a.yaw=std::remainder(a.yaw+turn*dt,tau);
  a.pitch=std::clamp(a.pitch+tilt*dt,-1.561f,1.32f);
  V forward{sinf(a.yaw),0,-cosf(a.yaw)},r{cosf(a.yaw),0,sinf(a.yaw)};
  V flat=forward*fwd+r*right;
  V goal=flat/std::max(1.f,flat.len())*(fast>0?27.f:fast<0?2.5f:10.f);
  goal.y=climb*(fast>0?13.f:fast<0?1.6f:5.f);
  a.velocity=mix(a.velocity,goal,1-expf(-dt*7.75f));
  a.p+=a.velocity*dt;
  a.roll=std::lerp(a.roll,std::clamp(-right*.064f-turn*.031f,-.14f,.14f),1-expf(-dt*4));
 }
 a.mode=tour?1:0;
 resolve(old);
}
}

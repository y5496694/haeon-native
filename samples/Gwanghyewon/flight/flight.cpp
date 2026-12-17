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
 float u=x/14.0625f+512,v=z/14.0625f+512;
 int i=int(u),j=int(v);float fx=u-i,fy=v-j;
 int16_t *r=dem+j*1025+i;
 return std::lerp(std::lerp(float(r[0]),float(r[1]),fx),std::lerp(float(r[1025]),float(r[1026]),fx),fy)/30;
}
void face(V target){
 V q=target-a.p;a.yaw=atan2f(q.x,-q.z);
 a.pitch=atan2f(q.y,sqrtf(q.x*q.x+q.z*q.z));
}
void resolve(V prev){
 a.p.x=std::clamp(a.p.x,-1550.f,1550.f);a.p.z=std::clamp(a.p.z,-1550.f,1550.f);
 float floor=ground(a.p.x,a.p.z);
 if(a.p.y<floor+1.35f){a.p.y=floor+1.35f;a.velocity.y=std::max(0.f,a.velocity.y);}
 a.p.y=std::min(a.p.y,floor+450);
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
float elevation(float x,float z){return ground(std::clamp(x,-2000.f,2000.f),std::clamp(z,-2000.f,2000.f));}
void reset(int where,int total){
 count=std::clamp(total,0,4096);a={};
 V eye[]={{23,29,112},{-12,9,60},{-174,95,368},{291,62,342},{-459,201,-272},{135,60,78},{-34,3.6f,154},{68,19,17},{-3,5.8f,23}};
 V aim[]={{-7,5,17},{-6,8,0},{-113,4,98},{438,-8,233},{55,14,86},{134,5,-82},{-6,7,0},{9,7,-18},{-7,6,6}};
 where=std::clamp(where,0,8);a.p=eye[where];face(aim[where]);resolve(a.p);
}
void tick(float dt,float fwd,float right,float climb,float turn,float tilt,float fast,int tour){
 dt=std::clamp(dt,.0001f,.03334f);
 V old=a.p;a.time+=dt;a.contact=std::max(0.f,a.contact-dt);
 if(tour){
  if(!a.mode)a.time=0;
  float ang=.34f-a.time*.088f;
  V center{-6,6,14};
  float r=125+68*(1-cosf(a.time*.123f));
  a.p=center+V{sinf(ang)*r,37+39*(1-cosf(a.time*.16f)),cosf(ang)*r};
  a.velocity=a.mode?(a.p-old)/dt:V{};face(center);a.roll=.013f*sinf(a.time*.53f);
 }else{
  a.yaw=std::remainder(a.yaw+turn*dt,tau);
  a.pitch=std::clamp(a.pitch+tilt*dt,-1.561f,1.32f);
  V forward{sinf(a.yaw),0,-cosf(a.yaw)},r{cosf(a.yaw),0,sinf(a.yaw)};
  V flat=forward*fwd+r*right;
  V goal=flat/std::max(1.f,flat.len())*(fast>0?52.f:fast<0?4.f:16.f);
  goal.y=climb*(fast>0?24.f:fast<0?3.f:9.f);
  a.velocity=mix(a.velocity,goal,1-expf(-dt*4.4f));
  a.p+=a.velocity*dt;
  a.roll=std::lerp(a.roll,std::clamp(-right*.064f-turn*.031f,-.14f,.14f),1-expf(-dt*4));
 }
 a.mode=tour?1:0;
 resolve(old);
}
}

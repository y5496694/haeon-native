#version 300 es
precision highp float;
precision highp sampler2DShadow;
in vec3 world,n,col;
in vec2 st;
flat in int type;
uniform vec3 eye;
uniform sampler2D sky,surf,ground,school,leaves,soil,signage,clockface;
uniform sampler2DShadow depthNear,depthFar;
uniform float shadowScale;
out vec4 pixel;
uniform vec3 light;
uniform float evening;
vec2 skyUV(vec3 v){return vec2(.18+atan(v.x,-v.z)/6.283185,.5-asin(clamp(v.y,-.999,.999))/3.14159);}
float noise2(vec2 p){return fract(52.982*fract(dot(p,vec2(.06711056,.00583715))));}
float hash(vec2 p){vec3 q=fract(p.xyx*vec3(.1031,.1030,.0973));q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float grid(vec2 p,float size){
 vec2 d=min(fract(p),1.-fract(p));
 vec2 v=smoothstep(vec2(0.),vec2(size),d);
 return 1.-v.x*v.y;
}
float visibility(vec3 N){
 vec3 p=world+N*(.069+.155*(1.-abs(dot(light,N))))-vec3(0,0,25);
 vec2 uv=p.xz-p.y*light.xz/light.y;
 float m=max(abs(uv.x),abs(uv.y));
 if(m>1940.)return 1.;
 bool near=m<303.;
 vec3 c=vec3(uv/(near?620.:4000.)+.5,.5-(p.y+(near?.195:1.25))/1560.);
 float sum=0.;
 for(int i=0;i<4;i++){
 vec2 k=vec2(i%2,i/2)-.5;
 sum+=near?texture(depthNear,c+vec3(k*.000265,0)):texture(depthFar,c+vec3(k*.00052,0));
 }
 return .25*sum;
}
vec3 skycolor(vec3 v){
 vec3 c=textureLod(sky,skyUV(normalize(vec3(v.x,max(v.y,.085),v.z))),3.).rgb;
 return mix(vec3(.80,.857,.87),c,smoothstep(.0,.37,v.y));
}
void main(){
 vec3 base=col;
 if((type==21||type==22)){
    vec4 lf=texture(leaves,st);
    if(lf.a<.34)discard;
    if(type==22&&length((fract(st*vec2(4.,1.))-vec2(.5,.398))*vec2(1.2,1.8))>.56)discard;
    base*=lf.rgb*vec3(.965,1.,1.04)*(.77+.38*(1.-st.y));
 }
 if(type==7){
   vec2 v=st*3.5;
   float fade=smoothstep(10.,32.,length(eye-world));
   if(fade>.99||grid(v,.07)<.4||noise2(gl_FragCoord.xy)<fade)discard;
 }
 if(shadowScale>0.){pixel=vec4(1);return;}
 vec3 N=normalize(n),ray=world-eye;
 float dist=length(ray);ray/=dist;
 float sun=clamp(dot(light,N),0.,1.);
 float ambient=clamp(.65+.35*N.y,.4,1.);
 float shade=visibility(N);
 vec3 shine=vec3(0);
 float sp=pow(max(dot(reflect(ray,N),light),0.),46.);
 if(type==20){
   vec2 p=world.xz;
   vec2 uv=vec2(.49989,.49989)+vec2(p.x*.09997-p.y*.00164,p.y*.09997+p.x*.00164)/1520.;
   vec3 satellite=texture(surf,uv).rgb;
   satellite=pow(satellite,vec3(.79))*vec3(.85,.89,.79)+.065;
   vec2 tuv=p/3993.6+.5;
   vec2 cuv=(p+vec2(192,140))/384.;
   vec3 surface=texture(ground,tuv).rgb;
   vec3 tile=texture(school,cuv).rgb;
   base=mix(satellite,surface,1.-smoothstep(.448,.499,max(abs(tuv.x-.5),abs(tuv.y-.5))));
   base=mix(base,tile,1.-smoothstep(.448,.498,max(abs(cuv.x-.5),abs(cuv.y-.5))));
   vec3 pat=texture(soil,p*.25).rgb;
   vec3 wide=texture(soil,p*.039).rgb;
   float grit=(pat.r-.40)*.76+(wide.r-.40)*.60;
   grit+=.1*(hash(floor(world.xz*16.))-.5)*(1.-smoothstep(12.,86.,dist));
   base*=clamp(1.+grit,.68,1.28);
   if(base.b>base.r*1.22 && base.g>base.r*1.23 && dist>100.){
     base=mix(base,vec3(.18,.33,.32),.3);shine+=.035+sp*.5;
   }
 }else if((type==21||type==22)){
    ambient=.84;sun=.52+.25*N.y;shade=mix(.22,1.,shade);if(type==22){ambient=.95;sun=.76;shade=mix(.32,1.,shade);}
 }else if(type==9){base=texture(clockface,st).rgb;
 }else if(type==8){
    base=texture(signage,st).rgb;
 }else{
   vec2 p=vec2(dot(world.xz,vec2(N.z,-N.x)),world.y);
   if(abs(N.y)>.6)p=world.xz;
   vec3 detail=texture(soil,p*.245).rgb;
   base*=1.+(detail.r-.4)*.25;
   float fade=1.-smoothstep(72.,210.,dist);
   bool glass=type==3;
   if(type==6||type==10||type==11){
     float y=fract(st.y);
     base*=.77+.23*smoothstep(.0,.17,1.-y);
   }
   if(type==1&&abs(N.y)<.5){
     vec2 brick=p*vec2(3.83,8.65);brick.x+=mod(floor(brick.y),2.)*.5;
     base*=.90+hash(floor(brick))*.17;
     base+=vec3(.165,.184,.18)*grid(brick,.145)*fade;
     base*=.82+.18*smoothstep(.0,.22,fract((3.62-world.y)/3.56));
   }
   if(type==13){
     vec2 p=st/vec2(1.62,.83);
     float hill=.21+.12*cos(7.*p.x+world.z*.48);
     base=p.y<hill?vec3(.34,.66,.42):col;
     if(length((p-vec2(.76,.72))*vec2(1.9,1.))<.156)base=vec3(1.,.83,.18);
     if(length((p-vec2(.28,.57))*vec2(1.9,1.))<.23)base=vec3(.1,.53,.37);
     if(abs(p.x-.28)<.018&&p.y>.17&&p.y<.54)base=vec3(.37,.23,.18);
     if(min(min(p.x,p.y),min(1.-p.x,1.-p.y))<.03)base=vec3(.93);
   }
   if(type==12){
     vec2 block=p*vec2(2.25,5.4);block.x+=.5*mod(floor(block.y),2.);
     base*=1.04-.18*hash(floor(block))-.26*grid(block,.052)*fade;
   }
   if(type==2)base*=1.-.088*grid(p*vec2(.72,.95),.047)*fade;
   if(type==4){
      base=mix(base,vec3(.64,.71,.73),grid(st*vec2(1.,.6),.05)*.75);
      base+=grid(st*vec2(5.,4.2),.15)*.07*fade;
      shine+=sp*.52;
   }
   if(type==5){base*=.93+.11*step(.65,fract(p.x*2.8+p.y*.33));shine+=sp*.18;}
   if((type==6||type==11||type==10)&&abs(N.y)<.6){
      vec2 f=fract(st);float id=hash(floor(st)+floor(world.xz*.095));
      float w=type==11?.155:.115;
      float lower=type==10?.53:.29;
      float upper=type==10?.78:.885;
      if(f.x>w&&f.x<1.-w&&f.y>lower&&f.y<upper){
        glass=true;base=vec3(.25,.335,.39)*(.69+id*.53);
        if(id>.73&&f.y>.48){base=vec3(.63,.635,.59);glass=false;}
        if(abs(f.x-.5)<.017||f.y<lower+.027||abs(f.y-upper+.10)<.012){base=vec3(.72,.72,.69);glass=false;}
      }else{
        base*=.83+.17*smoothstep(.02,.33,1.-f.y);
        if(type==11&&f.y<.14)base*=vec3(.63,.67,.72);
        if(type==10)base*=1.-.12*step(.62,fract(p.x*3.4));
      }
   }
   if(glass){
     vec3 v=reflect(ray,N);
     vec3 env=skycolor(v);
     if(v.y<.1)env=mix(vec3(.115,.16,.18),env,smoothstep(-.38,.09,v.y));
     if(type==3){
       float pane=hash(floor(vec2(p.x*.98,(p.y-.27)/3.56)));
       float curtain=step(.6,pane)*(.1+.055*cos(36.*p.x));
       vec2 interior=vec2(p.x+.5*ray.x,p.y+.9*ray.y);
       float bars=smoothstep(.85,.93,fract(interior.x*.74))*smoothstep(.55,.7,fract(interior.y*.46));
       base*=.72+.45*pane;
       base+=curtain+bars*.092;
       float tree=sin(13.*v.x)+.5*cos(26.*v.x)+sin(43.*v.x)*.24;
       if(v.y<-.025+.045*tree)env=mix(env,vec3(.20,.264,.167),.65);
     }
     base*=vec3(.66,.785,.89);
     shine+=env*(.22+.5*pow(1.-abs(dot(N,ray)),3.))+.38*sp;
   }
 }
 vec3 skyLight=mix(vec3(.46,.54,.645),vec3(.43,.426,.517),evening);
 vec3 direct=mix(vec3(1.,.895,.775),vec3(1.45,.902,.51),evening);
 vec3 lit=base*(skyLight*ambient+direct*sun*shade)+shine*(.26+shade*.74);
 lit+=max(0.,dot(ray,light))*evening*vec3(.07,.033,.014);
 lit=max(vec3(.01),lit);
 lit=pow(lit,vec3(.923));lit=(lit-.345)*1.075+.362;
 float haze=1.-exp(-dist*(.00049+.00007*max(0.,-ray.y)));
 haze=max(haze,smoothstep(4200.,6990.,dist));
 vec3 mist=mix(vec3(.655,.736,.80),vec3(.838,.87,.889),smoothstep(600.,4800.,dist));
 mist=mix(mist,vec3(.93,.72,.565),evening*.70);lit=mix(lit,mist,haze*(1.+evening*(1.-haze)*.5));
 lit+=(noise2(gl_FragCoord.xy)-.5)*.008;
 lit=clamp(lit,0.,1.);lit=mix(vec3(dot(lit,vec3(.23,.68,.09))),lit,.92);
 pixel=vec4(lit*vec3(1.025,1.,.969),1.);
}

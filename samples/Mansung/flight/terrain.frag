#version 300 es
precision highp float;
precision highp sampler3D;
uniform sampler3D volumeAO;
precision highp sampler2DShadow;
in vec3 world,n,col;
in vec2 st;
flat in int type;
uniform vec3 eye;
uniform sampler2D reflected;
uniform highp int mirrorPass;
uniform vec2 resolution;
uniform sampler2D sky,school,leaves,soil,signage,clockface,crest,brickTex,brickN,turfTex,concreteTex,asphaltTex;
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
 vec3 p=world+N*(.025+.062*(1.-abs(dot(N,light))))-vec3(-5,0,24);
 vec2 uv=p.xz-p.y*light.xz/light.y;
 float m=max(abs(uv.x),abs(uv.y));if(m>222.)return 1.;
 bool near=m<78.;
 vec3 c=vec3(uv/(near?158.:456.)+.5,.5-(p.y+(near?.045:.165))/1560.);
 float sum=0.;
 for(int i=0;i<6;i++){
  float a=float(i)*2.399963;
  vec2 k=vec2(cos(a),sin(a))*sqrt(float(i)*.21);
  sum+=near?texture(depthNear,c+vec3(k*.000251,0)):texture(depthFar,c+vec3(k*.00032,0));
 }
 return sum/6.;
}
vec3 skycolor(vec3 v){
 vec3 c=textureLod(sky,skyUV(normalize(vec3(v.x,max(v.y,.10),v.z))),2.25).rgb;
 return mix(vec3(.82,.884,.98),c,smoothstep(.015,.48,v.y));
}
void main(){
 if(mirrorPass==1&&world.z<13.)discard;
 vec3 base=col,N=normalize(n),ray=world-eye;
 float dist=length(ray);ray/=dist;
 float s=visibility(N),sun=clamp(dot(light,N),0.,1.);
 float ambient=.79+.21*N.y;
 vec3 shine=vec3(0.);
 float sp=pow(max(dot(reflect(ray,N),light),0.),80.);
 vec3 ap=(world+N*.37+vec3(128.,4.,68.))/vec3(192.,32.,256.);
 float contact=texture(volumeAO,ap).r;
 if(type==21||type==22)contact=mix(contact,1.,.71);
 float fade=1.-smoothstep(53.,142.,dist);
 if(type==7){
   vec2 f=st*vec2(5.3,5.3);
   vec2 d=abs(fract(f+.5)-.5)/max(vec2(.01),fwidth(f));
   float edge=1.-smoothstep(.0,1.,min(d.x,d.y));
   if(edge*(1.-smoothstep(13.,44.,dist))<noise2(gl_FragCoord.xy))discard;
 }
 if(type==21||type==22){
   vec4 lf=texture(leaves,st);
   if(lf.a<.32)discard;
   base*=lf.rgb*vec3(1.04,.98,1.11);
   float bounce=type==22?.88:.97;
   sun=(.61+.17*N.y)*bounce;
   ambient=.93;
   s=mix(.29,1.,s);
 }else if(type==23){
   base*=.49+.68*st.y;
   sun=.71;
 }else if(type==20){
    vec2 p=world.xz;
    vec2 uv=(p+vec2(152.,71.))/256.;
    float outcrop=smoothstep(.438,.489,max(abs(uv.x-.5),abs(uv.y-.5)));
    base=mix(texture(school,uv).rgb,vec3(.31,.385,.215),outcrop);
    vec3 grass=texture(turfTex,p*.54).rgb;
    vec3 mud=texture(turfTex,p*.10).rgb;
    vec3 road=texture(asphaltTex,p*.43).rgb;
    vec3 coarse=texture(soil,p*.092).rgb;
    vec3 grit=texture(soil,p*.51).rgb;
    float grain=hash(floor(p*135.))-.5;
    float green=smoothstep(.014,.09,base.g-base.r);
    bool pitch=abs(p.x)<32.68&&abs(p.y-81.)<41.;
    float variation=(grit.r-.4)*.39+(coarse.r-.4)*.39;
    if(pitch){
       base*=vec3(.956,.947,.968);
       variation+=(grass.g-.36)*.42+(mud.g-.38)*.21;
       variation+=.014*sin(p.x*19.+sin(p.y*.55))+.012*cos(7.2*p.y);
       float view=1.-abs(ray.y);
       base+=.034*green*view;
    }else{
       variation+=green*((grass.g-.36)*.73+(mud.g-.39)*.56)+(1.-green)*(road.r-.37)*.69;
    }
    variation+=grain*.205*(1.-smoothstep(6.,32.,dist));
    base*=clamp(1.+variation,.54,1.49);
    base*=vec3(.97,.99,1.02);
 }else if(type==8||type==9||(type>=14&&type<=17)){
    vec4 ink=type==8?texture(signage,st):type==9?texture(clockface,st):texture(crest,(clamp(st,vec2(.008),vec2(.992))+vec2(type==15||type==17?1.:0.,type>=16?1.:0.))*.5);
    if(ink.a<.25)discard;
    base=ink.rgb;
    if(type>=15){sun=.48;s=.95;ambient=.83;}
 }else{
   vec2 p=vec2(dot(world.xz,vec2(N.z,-N.x)),world.y);
   if(abs(N.y)>.6)p=world.xz;
   float ao=1.;
   vec3 concrete=texture(concreteTex,p*.28).rgb;
   vec3 soiling=texture(soil,p*.13).rgb;
   base*=1.+(soiling.r-.405)*.27;
   if(type==1){
      vec2 t=p*vec2(.869,-.982);
      vec3 brick=texture(brickTex,t).rgb;
      vec3 bump=texture(brickN,t).rgb*2.-1.;
      vec3 nt=normalize(N+vec3(N.z*bump.x,bump.y,-N.x*bump.x)*.66);
      sun=max(0.,dot(nt,light));
      base=base*(brick*1.62+vec3(.34,.40,.398))*.98;
      base*=.95+.085*hash(floor(p*vec2(4.4,12.5)));
      ao=.88+.12*smoothstep(.0,.23,fract((4.16-world.y)/3.53));
      float edge=abs(fract((p.x+10.8)/5.21)-.5);
      base*=.94+.06*smoothstep(.0,.22,edge);
   }
   if(type==2||type==12){
      base*=clamp(.68+concrete.r*.64,.66,1.25);
      vec2 blocks=p*(type==2?vec2(.89,1.2):vec2(2.36,5.5));
      if(type==12)blocks.x+=.5*mod(floor(blocks.y),2.);
      base*=1.025-.06*hash(floor(blocks))-grid(blocks,type==2?.021:.071)*fade*.27;
   }
   if(type==13){
      vec2 q=st/vec2(1.62,.83);
      if(q.y<.24+.1*cos(q.x*6.))base=vec3(.34,.65,.41);
      if(length((q-vec2(.75,.75))*vec2(1.8,1.))<.159)base=vec3(1.,.83,.18);
      if(length((q-vec2(.28,.53))*vec2(1.8,1.))<.25)base=vec3(.1,.53,.37);
      if(abs(q.x-.28)<.025&&q.y<.47)base=vec3(.37,.23,.18);
   }
   if(type==4){
      vec2 q=st*vec2(.85,.56);
      base*=.84+.21*hash(floor(q));
      base+=grid(q,.042)*.245*fade+grid(q*vec2(5.,6.),.144)*.038*fade;
      shine+=vec3(.48,.62,.81)*(.11+.4*sp);
   }
   if(type==5)base*=.91+.099*step(.56,fract(p.x*2.9+p.y*.37));
   if(type==3){
      vec3 v=reflect(ray,N);
      float pane=hash(vec2(floor((p.x+.8)*.40),floor((p.y-1.80)/3.53)));
      vec3 env=skycolor(v);
      vec2 indoor=vec2(p.x,p.y)+vec2(dot(ray,vec3(N.z,0,-N.x)),ray.y)*1.8;
      float bands=fract((indoor.y-1.2)/3.53);
      float blind=smoothstep(.38,.64,pane);
      float sheer=blind*(.123+.043*cos(p.x*44.))*(.79+.15*cos(p.y*55.));
      float bar=smoothstep(.963,.999,fract(indoor.x*.74));
      float ceiling=step(.919,bands)*step(.67,fract(indoor.x*.32));
      vec3 inside=base*vec3(.48,.55,.62)*(.78+.48*pane)+vec3(.98,.93,.793)*sheer;
      inside+=.056*bar+.21*ceiling;
      float tr=sin(v.x*30.+world.x*.22)*.06+cos(v.x*60.)*.028+sin(v.x*115.)*.013;
      float line=.147+tr-world.y*.022;
      env=mix(vec3(.16,.22,.156)+.1*tr,env,smoothstep(line-.046,line+.018,v.y));
      float grazing=pow(1.-abs(dot(N,ray)),3.);
      if(mirrorPass==0&&world.z>7.23&&world.z<9.29&&N.z>.91&&eye.z>10.){
        vec3 actual=texture(reflected,gl_FragCoord.xy/resolution).rgb;
        env=mix(env,actual,.81);
      }
      shine+=env*vec3(.243,.261,.283)*(.82+.36*pane+grazing)+sp*.58;
      base=inside;
   }
   base*=ao*(.76+.24*smoothstep(.0,1.92,world.y));
 }
 vec3 skyLight=mix(vec3(.58,.625,.693),vec3(.395,.441,.569),evening);
 vec3 direct=mix(vec3(.922,.858,.781),vec3(1.42,.914,.52),evening);
 vec3 lit=base*(skyLight*ambient*(.31+.69*contact)+direct*sun*s*(.77+.23*contact))+shine*(.67+s*.33)*(.7+.3*contact);
 vec3 mist=mix(vec3(.768,.837,.924),vec3(.921,.739,.618),evening);
 float haze=max(1.-exp(-dist*.00056),smoothstep(160.,276.,dist));
 lit=mix(lit,mist,haze);
 lit=pow(max(lit,vec3(.005)),vec3(.936));
 lit=lit*1.047-.013;
 lit=mix(lit,1.-.195*exp(-max(lit-.805,vec3(0.))*5.12),step(.805,lit));
 lit=mix(vec3(dot(lit,vec3(.232,.687,.081))),lit,.978);
 lit*=1.-.058*dot(gl_FragCoord.xy/resolution-.5,gl_FragCoord.xy/resolution-.5);
 lit+=(noise2(gl_FragCoord.xy)-.5)*.012;
 pixel=vec4(lit,1);
}

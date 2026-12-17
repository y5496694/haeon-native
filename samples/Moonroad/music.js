// Plucked notes, thumb bass, bells and wind. All sounds generated on device.
function score(){
 let audio,out,noise,step=0,next=0,enabled=true;
 const motifs=[
 [76,79,81,0,83,81,79,74,76,0,71,74,76,79,74,0,69,74,76,79,81,0,79,76,74,71,69,67,69,71,74,0],
 [81,86,88,0,86,81,79,76,79,81,86,88,91,0,86,81,79,76,74,0,76,79,81,86,88,86,81,79,76,0,74,79],
 [74,77,81,84,86,0,81,77,74,72,69,72,74,0,77,79,81,84,89,0,88,86,81,77,79,81,79,77,74,72,69,0],
 [62,69,74,75,74,69,62,69,63,70,75,77,75,70,63,70,65,72,77,79,77,72,65,72,69,75,81,82,81,75,69,75]
 ];
 function open(){
   if(!enabled)return;
   try{
     if(!audio){
       audio=new (window.AudioContext||window.webkitAudioContext)();
       out=audio.createGain();out.gain.value=.44;out.connect(audio.destination);
       noise=audio.createBuffer(1,audio.sampleRate*.45,audio.sampleRate);
       const n=noise.getChannelData(0);for(let i=0;i<n.length;i++)n[i]=Math.random()*2-1;
     }
     if(audio.state==="suspended")audio.resume().catch(()=>{})
   }catch{}
 }
 function note(f,t,d,v,w="triangle",end=f){
   if(!audio||!enabled||!out)return;
   const g=audio.createGain();g.connect(out);
   g.gain.setValueAtTime(.0001,t);g.gain.linearRampToValueAtTime(v,t+.009);
   g.gain.exponentialRampToValueAtTime(.0001,t+d);
   let a;
   if(w==="wind"){
      a=audio.createBufferSource();a.buffer=noise;
      const filter=audio.createBiquadFilter();filter.type="bandpass";filter.frequency.value=f;
      filter.frequency.exponentialRampToValueAtTime(end,t+d);filter.connect(g);a.connect(filter)
   }else{
      a=audio.createOscillator();a.type=w;a.frequency.setValueAtTime(f,t);
      a.frequency.exponentialRampToValueAtTime(end,t+d);a.connect(g)
   }
   a.start(t);a.stop(t+d+.01);
 }
 function effect(k){
   if(!audio||!enabled)return;
   const t=audio.currentTime;
   const riffs={shard:[1245,1661],spring:[390,590,780,1175],flag:[659,784,988,1318],flower:[880,1109,1318,1760,2217],
    gate:[494,659,784,988,1175],crown:[330,392,494,659,784,988,1318],finish:[587,740,880,1175,880,1175,1480,1760],pot:[440,880],parry:[986,1490]};
   if(riffs[k])riffs[k].forEach((f,i)=>note(f,t+i*(k==="shard"?.05:.085),.32,.14,i%2?"sine":"triangle"));
   if(k==="jump"||k==="double")note(k==="jump"?235:437,t,.18,.23,"triangle",k==="jump"?600:1160);
   if(k==="slash"||k==="dash")note(4400,t,.21,.38,"wind",k==="dash"?250:890);
   if(k==="hurt"||k==="hit"||k==="poof"||k==="land"||k==="down"){
      note(198,t,.22,.27,"triangle",37);note(2780,t,.16,.36,"wind",209);
      if(k==="hurt"||k==="down")note(392,t,.35,.08,"square",98)
   }
   if(k==="boss"||k==="warn")note(82,t,.42,.095,"sawtooth",148);
   if(k==="shoot")note(830,t,.27,.09,"square",114)
 }
 function play(g){
   if(!audio||!enabled||audio.state!=="running")return;
   let i=g.boss&&!g.victory?3:g.level;
   const now=audio.currentTime,pace=[.191,.169,.204,.128][i],hz=n=>440*2**((n-69)/12);
   if(next<now)next=now;
   while(next<now+.1){
     let beat=step%32,key=motifs[i][beat];
     if(key){
       note(hz(key),next,.47,.085);note(hz(key)*2,next,.21,.028,"sine");
       note(hz(key),next+pace*1.49,.26,.026,"sine")
     }
     const root=[[40,43,38,45],[38,43,40,45],[38,36,41,43],[38,39,41,45]][i][F(beat/8)];
     if(step%4===0)note(hz(root+(step%8?7:0)),next,pace*4,.14);
     if(step%2===0)note(hz(root+12+[0,7,12,7][(step/2)%4]),next,.26,.04,"sine");
     if(step%8===4||i===3&&step%4===0)note(5200,next,.1,.07,"wind",3300);
     next+=pace;step++
   }
 }
 function mute(on){if(out)out.gain.setTargetAtTime(!on&&enabled?.44:0,audio.currentTime,.016)}
 return {effect,play,open,mute,set(val){enabled=val;open();mute(!val)}}
}

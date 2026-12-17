const {Garden}=require("./garden.js");
const inputs=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
const g=new Garden();
for (let step of inputs){
  for(let frame=0;frame<(step.frames||1)&&!g.end;frame++){
    g.step(step);g.events.length=0;
  }
}
console.log(JSON.stringify(g.state()));

// CLI replay uses the same engine build, collision map and combat loop as the game.
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const engine=path.resolve(__dirname,"../.."),web=path.join(engine,"bin/web");
const Haeon=require(path.join(web,"haeon.js"));
const read=p=>fs.readFileSync(p,"utf8");
const core=read(path.join(engine,"web/core.js")).replaceAll("export ","");
const src=read(path.join(__dirname,"road.js"));
const {bridge,projectMoon,Road,maps}=vm.runInThisContext(core+"\n"+src+"\n;({bridge,projectMoon,Road,maps})");
async function world(){
 const mod=await Haeon({wasmBinary:fs.readFileSync(path.join(web,"haeon.wasm"))});
 mod.FS.mkdir("/game");mod.FS.writeFile("/game/game.json",JSON.stringify(projectMoon()));
 const run=bridge(mod);run({op:"init"});return run;
}
async function demo(ops,index){
 const g=new Road(await world());g.load({index,check:-1});
 for(let op of ops)for(let i=0;i<(op.frames||1);i++){g.step(op);g.events.length=0;if(g.end)break}
 return g.state()
}
module.exports={world,Road,maps};
if(require.main===module){
 const {ops,index}=JSON.parse(read(0));
 demo(ops,index).then(s=>console.log(JSON.stringify(s))).catch(e=>{console.error(e);process.exitCode=1})
}

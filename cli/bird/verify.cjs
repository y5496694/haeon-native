// Isolated per submission. Use the shipped simulation, with a server-owned game.json.
const fs=require('node:fs');
const path=require('node:path');
const dir=path.join(__dirname,'site');
const file=k=>fs.readFileSync(path.join(dir,k));
const Haeon=require('./site/haeon.js');
async function solve(){
    const mod=await Haeon({wasmBinary:file('haeon.wasm')});
    mod.FS.mkdir('/game');
    mod.FS.writeFile('/game/game.json',file('game.json'));
    let size=0,ptr;
    function run(action){
        const bytes=Buffer.from(JSON.stringify(action));
        if(size<=bytes.length){
            if(ptr)mod._free(ptr);
            size=bytes.length+1024;ptr=mod._malloc(size);
        }
        mod.HEAPU8.set(bytes,ptr);mod.HEAPU8[ptr+bytes.length]=0;
        const result=JSON.parse(mod.UTF8ToString(mod._hn(ptr)));
        if(result.error)throw Error(result.error);
        return result;
    }
    if(process.argv[2]==='pace'){
        mod.FS.mkdir('/game/assets');
        for(const name of new Set(Object.values(JSON.parse(file('game.json')).assets))){
            mod.FS.writeFile('/game/'+name,name.endsWith('.glb')?file(name):new Uint8Array(1));
        }
        run({op:'init'});
        run({op:'step',frames:151,buttons:['G']});
        let samples=[];
        for(let t=0;t<6000;t++){
            const snap=run({op:'state'}).snapshot;
            if(!snap.at)throw Error(Object.keys(snap).join(' '));
            samples.push([...snap.at,snap.state.heading,snap.state.distance]);
            if(snap.won)return {name:'HORIZON GT',elapsed:snap.state.elapsed,samples};
            run({op:'step',frames:6});
        }
        throw Error('Pace car did not finish');
    }
    const inputs=JSON.parse(fs.readFileSync(0,'utf8'));
    const result=run({op:'verifyRace',inputs});
    const {state,frame,won,samples}=result;
    if(!won||state.demo||state.auto||state.phase!=='finish'||state.start!==151||
        inputs.reduce((n,row)=>n+row[0],0)!==frame)throw Error('Invalid race');
    return {elapsed:state.elapsed,best:state.best,laps:Array.from({length:state.lap},(_,j)=>state['lap'+(j+1)]),samples};
}
solve().then(data=>process.stdout.write(JSON.stringify(data))).catch(err=>{console.error(err.message.slice(0,180));process.exitCode=1});

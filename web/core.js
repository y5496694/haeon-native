// Shared by the browser and Node replay driver. No JavaScript simulation.
export function bridge(mod){
    const encoder=new TextEncoder();
    let cap=0, ptr=0;
    return action=>{
        const text=encoder.encode(JSON.stringify(action));
        if(text.length>=cap){
            if(ptr)mod._free(ptr);
            cap=Math.max(1024,text.length+1);ptr=mod._malloc(cap);
            if(!ptr)throw Error("Input buffer allocation");
        }
        mod.HEAPU8.set(text,ptr);mod.HEAPU8[ptr+text.length]=0;
        const data=JSON.parse(mod.UTF8ToString(mod._hn(ptr)));
        if(data.error)throw Error(data.error);
        return data;
    };
}
export async function prepare(mod,load){
    const raw=await load("game.json"),game=JSON.parse(new TextDecoder().decode(raw));
    const fs=mod.FS;fs.mkdir("/game");fs.writeFile("/game/game.json",raw);
    const files=new Map();
    await Promise.all(Object.entries(game.assets).map(async ([key,path])=>{
        const bytes=await load(path);
        files.set(key,bytes);
        fs.mkdirTree("/game/"+path.slice(0,path.lastIndexOf("/")));
        fs.writeFile("/game/"+path,bytes);
    }));
    const run=bridge(mod),init=run({op:"init"});
    const pending=new Map();
    async function page(key){
        if(pending.has(key))return pending.get(key);
        const [pack,start,len]=game.paging.chunks[key];
        const task=(async()=>{
            let raw=await load(game.paging.path+"/"+pack+".hpk",start,len);
            if(raw.length!==len)raw=raw.slice(start,start+len);
            const page=JSON.parse(new TextDecoder().decode(raw));
            run({op:"page",key,page});
        })();
        pending.set(key,task);
        try{await task;}finally{pending.delete(key);}
    }
    const fill=async info=>{
        if(!game.paging)return;
        const requests=(info||run({op:"stream"})).requests;
        await Promise.all(requests.map(page));
    };
    await fill(init.stream);
    return {game,run,files,fill,init};
}

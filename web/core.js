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
        const info=game.virtualFiles?.[key];
        const bytes=info?await load(path,0,info.header):await load(path);
        if(info && bytes.length!==info.header)throw Error("Truncated geometry index");
        if(!info)files.set(key,bytes);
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
    // Stage only the selected page ranges. A completion from a prior view
    // is ignored by the native cache unless the new view needs the same page.
    const reading=new Map();
    async function geometry(info){
        const requests=info?.requests||[];
        const work=[];
        for(const item of requests){
            const {asset,node,offset,bytes}=item;
            const id=asset+"/"+node;
            if(!reading.has(id)){
                if(reading.size>=info.io)break;
                const file=game.virtualFiles[asset];
                if(!file || offset<file.header || bytes<1 || offset+bytes>file.size)
                    throw Error("Invalid geometry range: "+id);
                const job=load(game.assets[asset],offset,bytes).then(data=>{
                    if(data.length!==bytes)throw Error("Truncated geometry page: "+id);
                    fs.writeFile("/cluster.bin",data);
                    try{run({op:"geometryPage",asset,node});}
                    finally{fs.unlink("/cluster.bin");}
                }).finally(()=>reading.delete(id));
                reading.set(id,job);
            }
            work.push(reading.get(id));
        }
        if(work.length)await Promise.all(work);
        else if(reading.size)await Promise.race(reading.values());
    }
    async function settle(view){
        if(!Object.keys(game.virtualFiles||{}).length)return run({op:"geometry",...view});
        for(let pass=0;pass<4100;pass++){
            const status=run({op:"geometry",...view});
            if(status.ready!==false)return status;
            await geometry(status);
        }
        throw Error("Virtual mesh selection did not converge");
    }
    return {game,run,files,fill,init,geometry,settle};
}

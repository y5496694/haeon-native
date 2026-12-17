const fs=require('node:fs'), assert=require('node:assert/strict')
const src=fs.readFileSync(require("node:path").join(__dirname,"../web/player.js"),"utf-8")
const state=new Map()
let active=0, peak=0
const fetch=async path=>{
    const count=1+(state.get(path)||0)
    state.set(path,count)
    active++
    peak=Math.max(peak,active)
    await new Promise(done=>setTimeout(done,6))
    active--
    if(path==="transient"&&count===1)throw new TypeError("test network outage")
    if(path==="repeat"||path==="transient"&&count===2)return new Response(null,{status:503})
    if(path==="missing")return new Response(null,{status:404})
    return new Response(Buffer.from("0123456789"))
}
const bytes=new Function('fetch',src.slice(src.indexOf("const wholeFiles"),src.indexOf("const mod=await"))+"\nreturn bytes;")(fetch)
global.window={}
async function check(){
    const out=await Promise.all([...Array.from({length:36},(_,j)=>bytes("model"+j)),bytes("transient"),bytes("model.hvg",3,5)])
    assert.equal(out.length,38)
    assert.equal(peak,4)
    assert.equal(state.get("transient"),3)
    assert.equal(Buffer.from(out.at(-1)).toString(),"34567")
    await assert.rejects(bytes("missing"),/404/)
    assert.equal(state.get("missing"),1)
    await assert.rejects(bytes("repeat"),/503/)
    assert.equal(state.get("repeat"),3)
    console.log("fetch concurrency, reconnect, 404, 503 and byte ranges OK")
}
check().catch(e=>{console.error(e);process.exitCode=1})

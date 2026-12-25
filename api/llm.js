// Forwards the request to the chosen provider. The key is never stored or logged.
const URLS={openrouter:"https://openrouter.ai/api/v1/chat/completions",nim:"https://integrate.api.nvidia.com/v1/chat/completions"};
export default async function handler(req,res){
  if(req.method!=="POST")return res.status(405).json({error:"POST only"});
  const {provider,model,messages,tools}=req.body||{};
  if(!URLS[provider]||!req.headers.authorization)return res.status(400).json({error:"provider and key required"});
  try{
    const r=await fetch(URLS[provider],{method:"POST",headers:{"Content-Type":"application/json",Authorization:req.headers.authorization},body:JSON.stringify({model,messages,tools,max_tokens:900})});
    const text=await r.text();
    res.status(r.status).setHeader("Content-Type","application/json").send(text);
  }catch{res.status(502).json({error:"provider unreachable"})}
}

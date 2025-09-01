async function run(q){
  const base = process.env.NEXT_PUBLIC_API_BASE ?? "http://api:8000";
  const u = new URL(base + "/api/v1/probe");
  u.searchParams.set("query", q || "小麦 なし ケーキ");
  u.searchParams.set("allergens", "wheat");
  u.searchParams.set("context", "time");
  u.searchParams.set("limit", "10");
  u.searchParams.set("debug", "1");
  const res = await fetch(u, { cache: "no-store" });
  if (!res.ok) throw new Error("probe failed");
  return res.json();
}

export default async function Probe({ searchParams }){
  const q = searchParams?.q || "小麦 なし ケーキ";
  const data = await run(q);
  return (
    <main style={{padding:24,fontFamily:"system-ui",maxWidth:900,margin:"0 auto"}}>
      <h1 style={{marginBottom:12}}>/probe (mock)</h1>

      <form action="/probe" method="get" style={{display:"flex",gap:8,marginBottom:16}}>
        <input name="q" defaultValue={q} placeholder="例）小麦 なし ケーキ"
               style={{flex:1,padding:10,border:"1px solid #ddd",borderRadius:8}}/>
        <button type="submit" style={{padding:"10px 14px",borderRadius:8,background:"#222",color:"#fff",border:"none"}}>
          Search
        </button>
      </form>

      <p>query: <b>{q}</b></p>
      <pre style={{background:"#f5f5f5",padding:12,borderRadius:8,overflow:"auto"}}>
        {JSON.stringify(data,null,2)}
      </pre>
    </main>
  );
}
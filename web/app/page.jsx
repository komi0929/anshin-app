async function fetchHealth(){
  const base = process.env.NEXT_PUBLIC_API_BASE ?? "http://api:8000";  // ???api:8000?
  const res = await fetch(`${base}/api/v1/health`, { cache: "no-store" });
  return res.json();
}
export default async function Home(){
  const data = await fetchHealth();
  return (
    <main style={{padding:24,fontFamily:"system-ui"}}>
      <h1>Starter OK ?</h1>
      <p>API /health response:</p>
      <pre style={{background:"#f5f5f5",padding:12,borderRadius:8,overflow:"auto"}}>
        {JSON.stringify(data,null,2)}
      </pre>
    </main>
  );
}
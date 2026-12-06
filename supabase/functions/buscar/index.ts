// Edge Function "buscar": el botón "Buscar ahora" del panel llama a esta función, que enciende el radar en GitHub.
// Solo responde a usuarios que están en la tabla "permitidos". El token de GitHub vive aquí, nunca en la página.
import { createClient } from "jsr:@supabase/supabase-js@2";
const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
};
const out = (o: unknown, status = 200) =>
  new Response(JSON.stringify(o), { status, headers: { ...cors, "Content-Type": "application/json" } });
Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  const supa = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_ANON_KEY")!, {
    global: { headers: { Authorization: req.headers.get("Authorization") ?? "" } },
  });
  const { data: ok } = await supa.rpc("es_permitido");
  if (!ok) return out({ ok: false, error: "no autorizado" }, 403);
  const { data: e } = await supa.from("estado").select("corriendo").eq("id", 1).maybeSingle();
  if (e?.corriendo) return out({ ok: true, ya: true });
  const r = await fetch(
    `https://api.github.com/repos/${Deno.env.get("GITHUB_REPO")}/actions/workflows/radar.yml/dispatches`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${Deno.env.get("GITHUB_TOKEN")}`,
        Accept: "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "radar",
      },
      body: JSON.stringify({ ref: Deno.env.get("GITHUB_REF") ?? "main" }),
    },
  );
  return r.status === 204 ? out({ ok: true }) : out({ ok: false, error: `GitHub respondió ${r.status}` }, 502);
});

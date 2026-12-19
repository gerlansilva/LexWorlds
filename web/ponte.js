// Responde às chamadas /api/ da interface com o motor que roda no navegador.
(() => {
  const original = window.fetch.bind(window);
  const trabalhador = new Worker("trabalhador.js");
  const espera = new Map();
  let n = 0;
  const barra = document.createElement("div");
  barra.id = "carga";
  document.addEventListener("DOMContentLoaded", () => document.body.append(barra));
  const pronto = new Promise((ok, no) => {
    trabalhador.addEventListener("message", (ev) => {
      const d = ev.data;
      if (d.pronto) { barra.remove(); ok(); }
      else if (d.falhou) { barra.className = "erro"; barra.title = d.falhou; console.error(d.falhou); no(new Error(d.falhou)); }
      else if (espera.has(d.id)) { espera.get(d.id)(d); espera.delete(d.id); }
    });
  });
  window.fetch = async (url, opc = {}) => {
    const u = String(url);
    if (!u.startsWith("/api/")) return original(url, opc);
    await pronto;
    const id = ++n;
    let corpo = opc.body;
    if (typeof corpo === "string") corpo = new TextEncoder().encode(corpo).buffer;
    else if (corpo instanceof Blob) corpo = await corpo.arrayBuffer();
    else if (corpo && corpo.buffer) corpo = corpo.buffer;
    const d = await new Promise((ok) => {
      espera.set(id, ok);
      trabalhador.postMessage({ id, metodo: (opc.method || "GET").toUpperCase(), caminho: u, corpo: corpo || null });
    });
    return new Response(d.corpo, { status: d.codigo, headers: { "Content-Type": d.tipo } });
  };
})();

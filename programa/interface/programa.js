"use strict";
const WEB = !new URLSearchParams(location.hash.slice(1)).get("chave") && !sessionStorage.getItem("chave");
const CHAVE = new URLSearchParams(location.hash.slice(1)).get("chave") || sessionStorage.getItem("chave") || "";
sessionStorage.setItem("chave", CHAVE);
history.replaceState(null, "", location.pathname);

const barra = document.getElementById("barra"), corpo = document.getElementById("corpo"), estado = document.getElementById("estado");
const CORES = ["#c62828", "#2e7d32", "#1d4ed8", "#7b1fa2", "#616161", "#b45309", "#00838f", "#ad1457", "#4e342e", "#33691e"];
const ACEITOS = [".txt", ".md", ".docx", ".odt", ".pdf", ".csv", ".tsv", ".xlsx"];
let projeto = null, resultado = null, passo = "textos", visao = "classe", classe = 1, previa = null, vez = 0;

// ---------- utilidades (todo texto entra como texto, nunca como HTML)
const ICONES = {
  textos: "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z M14 3v5h5 M12 11v6 M9 14h6",
  arquivo: "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z M14 3v5h5",
  pasta: "M3 7h6l2 2h10v10H3z",
  limpar: "M4 7h9 M17 7h3 M13 5v4 M4 17h3 M11 17h9 M7 15v4 M4 12h16",
  grupos: "M10 4h4v4h-4z M12 8v3 M6 11h12 M6 11v3 M18 11v3 M3 14h6v5H3z M15 14h6v5h-6z",
  resultados: "M4 20V10 M10 20V4 M16 20v-7 M22 20H2",
  arvore: "M4 4h6v4H4z M4 16h6v4H4z M14 10h6v4h-6z M10 6h2v12h-2 M12 12h2",
  mapa: "M3 3v18h18 M5.5 16a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0 M9 9a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0 M15 13a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0 M16 5a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0",
  conexoes: "M3.5 7a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0 M15.5 7a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0 M9.5 18a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0 M8.5 8.5l2.5 7.5 M15.5 8.5L13 16 M8.5 7h7",
  nuvem: "M7 18a4 4 0 0 1-.5-7.97A5.5 5.5 0 0 1 17 8.5 4 4 0 0 1 17 18z",
  tabela: "M4 5h16v14H4z M4 10h16 M10 5v14",
  tempo: "M3 3v18h18 M6 15l4-5 4 3 5-7",
  foco: "M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8 M12 2v3 M12 19v3 M2 12h3 M19 12h3",
  areas: "M3 20v-6l5-5 4 3 5-6 4 4v10z",
  sobe: "M7 17L17 7 M9 7h8v8",
  desce: "M7 7l10 10 M17 9v8H9",
  gota: "M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z",
  editar: "M4 20h4L19 9l-4-4L4 16z M13.5 6.5l4 4",
  funil: "M3 5h18l-7 8v6l-4-2v-4z",
  projetos: "M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z",
  mais: "M12 5v14 M5 12h14",
  variaveis: "M12 3v18 M5 21h14 M6 7h12 M6 7l-3 7a3 3 0 0 0 6 0z M18 7l-3 7a3 3 0 0 0 6 0z",
  filtro: "M3 5h18l-7 8v6l-4-2v-4z",
  busca: "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14 M21 21l-5-5",
  baixar2: "M12 4v11 M7 11l5 5 5-5 M5 20h14",
  idioma: "M3 5h8 M7 3v2 M5 13c3-1 5-4 6-8 M5 9c1 2 3 4 6 5 M13 21l4-10 4 10 M14.5 18h5",
  ajustes: "M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6 M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z",
  esconder: "M3 3l18 18 M10.6 6.2A9 9 0 0 1 12 6c5 0 8.5 4 9.5 6a14 14 0 0 1-2.6 3.4 M6.5 7.6A14 14 0 0 0 2.5 12C3.5 14 7 18 12 18a9 9 0 0 0 3.5-.7 M9.9 10a3 3 0 0 0 4.1 4.1",
  fechar: "M6 6l12 12 M18 6L6 18",
  topicos: "M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6 M5 5a2 2 0 1 0 0 4a2 2 0 1 0 0-4 M19 5a2 2 0 1 0 0 4a2 2 0 1 0 0-4 M12 19a2 2 0 1 0 0 4a2 2 0 1 0 0-4 M6.5 8.5l3.2 3.2 M17.5 8.5l-3.2 3.2 M12 15v4",
  baixar: "M12 4v11 M7 11l5 5 5-5 M5 20h14",
  rodar: "M7 4l12 8-12 8z",
  parar: "M6 6h12v12H6z",
  seta: "M5 12h14 M13 6l6 6-6 6",
  volta: "M19 12H5 M11 6l-6 6 6 6",
  classe: "M5 5h14v4H5z M5 11h14v4H5z M5 17h9v3H5z",
  mais: "M12 5v14 M5 12h14",
  menos: "M5 12h14",
  centrar: "M4 9V4h5 M20 9V4h-5 M4 15v5h5 M20 15v5h-5",
};
function ic(nome) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true");
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  p.setAttribute("d", ICONES[nome]); s.append(p);
  return s;
}
function h(tag, atr, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(atr || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else if (k === "value") e.value = v;
    else if (k === "checked") e.checked = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const f of filhos.flat(Infinity)) if (f !== null && f !== undefined && f !== false) e.append(f.nodeType ? f : String(f));
  return e;
}
const trocar = (el, ...f) => el.replaceChildren(...f.flat(Infinity).filter(x => x !== null && x !== undefined && x !== false));
const num = (x, c = 1) => x === null || x === undefined ? "–" : Number(x).toLocaleString("pt-BR", { minimumFractionDigits: c, maximumFractionDigits: c });
const nomeClasse = k => projeto.nomes_das_classes?.[k] || `Classe ${k}`;
const corClasse = k => projeto.cores_das_classes?.[k] || CORES[(k - 1) % CORES.length];

function dizer(texto, erro) { estado.firstChild && 0; trocar(estado, h("span", { class: erro ? "er" : "" }, texto), h("span", {}, "")); }
function rodape(esq, dir) { trocar(estado, h("span", {}, esq || ""), h("span", {}, dir || "")); }

async function api(caminho, opc = {}) {
  let r;
  try { r = await fetch("/api/" + caminho, { ...opc, headers: { "X-Chave": CHAVE } }); }
  catch { throw new Error("o programa não responde"); }
  if (opc.binario && r.ok) return r.blob();
  const d = await r.json();
  if (!r.ok) throw new Error(d.erro || "falhou");
  return d;
}
const enviar = (c, d) => api(c, { method: "POST", body: JSON.stringify(d || {}) });
const base = () => "projeto/" + projeto.id;
const tentar = f => async (...a) => { try { await f(...a); } catch (e) { trocar(estado, h("span", { class: "er" }, e.message), h("span")); } };
let cacheFig = {}, foco = false;
const mudar = async d => { cacheFig = {}; projeto = await enviar(base(), d); };
const ajustar = (k, v) => mudar({ ajustes: { ...projeto.ajustes, [k]: v } });

// ---------- barra
function bt(icone, rotulo, o = {}) {
  return h("button", { class: "bt" + (o.on ? " on" : "") + (o.go ? " go" : ""), disabled: o.off, "data-dica": o.dica || rotulo, "aria-label": o.dica || rotulo, onclick: o.f && tentar(o.f) }, ic(icone), h("span", {}, rotulo));
}
const sep = () => h("div", { class: "sep" });
const mola = () => h("div", { class: "mola" });

function desenharBarra() {
  const temArq = projeto.arquivos?.length > 0;
  const ped = [
    bt("textos", "Textos", { cor: "#1e6b5c", on: passo === "textos", f: () => ir("textos") }),
    bt("limpar", "Limpar", { cor: "#d98a1f", on: passo === "limpar", off: !temArq, f: () => ir("limpar") }),
    bt("grupos", "Grupos", { cor: "#7b1fa2", on: passo === "grupos", off: !temArq, f: () => ir("grupos") }),
    bt("resultados", "Resultados", { cor: "#e0603a", on: passo === "resultados", off: !projeto.tem_resultado, f: () => ir("resultados") }),
    sep(),
  ];
  if (passo === "textos") {
    const arqs = h("input", { type: "file", multiple: true, hidden: true, accept: ACEITOS.join(","), onchange: tentar(e => receber(e.target.files)) });
    const pasta = h("input", { type: "file", hidden: true, webkitdirectory: true, onchange: tentar(e => receber(e.target.files)) });
    ped.push(...(WEB ? [bt("busca", "OpenAlex", { cor: "#00838f", f: abrirOpenAlex })] : []), bt("arquivo", "Arquivos", { f: () => arqs.click() }), bt("pasta", "Pasta", { f: () => pasta.click() }), arqs, pasta);
  }
  if (passo === "grupos") ped.push(bt("rodar", "Rodar", { go: true, cor: "#7b1fa2", off: !temArq, f: rodar }));
  if (passo === "resultados") {
    ped.push(bt("classe", "Classes", { cor: "#1d4ed8", on: visao === "classe", f: () => ver("classe") }),
      bt("arvore", "Árvore", { cor: "#2e7d32", on: visao === "dendrograma", f: () => ver("dendrograma") }),
      bt("mapa", "Mapa", { cor: "#b45309", on: visao === "afc", off: !resultado?.classes || resultado.classes.length < 3, f: () => ver("afc") }),
      bt("conexoes", "Conexões", { cor: "#00838f", on: visao === "similitude", f: () => ver("similitude") }),
      bt("topicos", "Tópicos", { cor: "#7b1fa2", on: visao === "rede", off: !resultado?.classes || resultado.classes.length < 2, f: () => ver("rede") }),
      bt("variaveis", "Variáveis", { cor: "#00838f", on: visao === "variaveis", off: !(resultado?.variaveis_comparaveis?.length), f: () => ver("variaveis") }),
      bt("tempo", "Tempo", { cor: "#1d4ed8", on: visao === "tempo", off: !resultado?.variaveis_comparaveis?.length, f: () => ver("tempo") }),
      bt("nuvem", "Nuvem", { cor: "#ad1457", on: visao === "nuvem", f: () => ver("nuvem") }));
  }
  ped.push(mola());
  if (temArq) ped.push(bt("ajustes", "Ajustes", { f: abrirAjustes }));
  if (passo === "resultados") ped.push(bt("baixar", "Exportar", { f: exportar }));
  const prox = { textos: ["limpar", "Limpar"], limpar: ["grupos", "Grupos"] }[passo];
  if (prox && temArq) ped.push(bt("seta", prox[1], { go: true, cor: "#1e6b5c", f: () => ir(prox[0]) }));
  trocar(barra, bt("projetos", "Projetos", { f: abrirProjetos }), h("input", { class: "nome", value: projeto.nome, "aria-label": "Nome do projeto", onchange: tentar(e => mudar({ nome: e.target.value.trim() || "Projeto" })) }), sep(), ped);
}

async function ir(p) {
  passo = p; const minha = ++vez;
  if (p === "textos" || p === "limpar") previa = null;
  desenharBarra();
  if (p === "textos") await telaTextos(minha);
  else if (p === "limpar") await telaLimpar(minha);
  else if (p === "grupos") telaGrupos();
  else await telaResultados();
}
const ver = v => { visao = v; return ir("resultados"); };

// ---------- textos
async function receber(arquivos) {
  const lista = [...arquivos].filter(f => ACEITOS.includes("." + f.name.split(".").pop().toLowerCase()));
  const falhas = [];
  for (const [i, f] of lista.entries()) {
    rodape(`Lendo ${i + 1} de ${lista.length}`, f.name);
    const nome = (f.webkitRelativePath || f.name).replaceAll("/", "_");
    try { projeto = await api(`${base()}/arquivo?nome=${encodeURIComponent(nome)}`, { method: "POST", body: f }); }
    catch (e) { falhas.push(`${f.name}: ${e.message}`); }
  }
  resultado = null; cacheFig = {};
  await ir("textos");
  if (falhas.length) trocar(estado, h("span", { class: "er" }, `${falhas.length} arquivo(s) não lido(s): ${falhas[0]}`), h("span"));
}

async function telaTextos(minha) {
  const soltar = h("div", { class: "solto",
    ondragover: e => { e.preventDefault(); soltar.classList.add("sobre"); },
    ondragleave: () => soltar.classList.remove("sobre"),
    ondrop: tentar(async e => { e.preventDefault(); soltar.classList.remove("sobre"); await receber(e.dataTransfer.files); }) }, ic("baixar"), "Soltar aqui");
  const lista = h("div", { class: "rol" }, (projeto.arquivos || []).map(a => h("div", { class: "lin", title: a.nome },
    ic("arquivo"), h("span", { class: "nm" }, a.nome),
    h("span", { class: "pc", onclick: tentar(async () => { projeto = await api(`${base()}/arquivo?nome=${encodeURIComponent(a.nome)}`, { method: "DELETE" }); resultado = null; await ir("textos"); }), title: "Retirar", style: "cursor:pointer" }, "×"))));
  const centro = h("div", { class: "pn centro" }, h("div", { class: "tit" }, h("span", {}, "Textos")), h("div", { class: "grande" }, h("div", { class: "gira" })));
  trocar(corpo, h("div", { class: "cols dois" },
    h("div", { class: "pn" }, h("div", { class: "tit" }, h("span", {}, "Arquivos"), h("span", {}, projeto.arquivos.length)), lista, soltar), centro));
  if (!projeto.arquivos.length) {
    trocar(centro, h("div", { class: "tit" }, h("span", {}, "Textos")), h("div", { class: "vazio" }, ic("textos")));
    return rodape("Sem textos", "");
  }
  const p = previa = await api(base() + "/previa");
  if (minha !== vez) return;
  const vars = p.variaveis || [];
  const linhas = p.tipo === "textos"
    ? h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Origem"), vars.map(v => h("th", {}, v)), h("th", {}, "Texto"))),
        h("tbody", {}, p.textos.map(t => h("tr", {}, h("td", {}, t.origem), vars.map(v => h("td", {}, t.variaveis[v] || "")), h("td", { class: "tx" }, t.inicio)))))
    : h("table", {}, h("thead", {}, h("tr", {}, (p.linhas[0] || []).map(c => h("th", {}, c)))),
        h("tbody", {}, p.linhas.slice(1).map(l => h("tr", {}, (p.linhas[0] || []).map((_, i) => h("td", {}, l[i] || ""))))));
  trocar(centro, h("div", { class: "tit" }, h("span", {}, "Textos"), h("span", {}, `${p.total}`)), h("div", { class: "rol" }, linhas));
  rodape(`${p.total} textos, ${projeto.arquivos.length} ${projeto.arquivos.length === 1 ? "arquivo" : "arquivos"}, ${vars.length} ${vars.length === 1 ? "variável" : "variáveis"}`, p.palavras ? `${p.palavras.toLocaleString("pt-BR")} palavras` : "");
}

// ---------- limpar
async function telaLimpar(minha) {
  const aj = projeto.ajustes || {};
  const tam = h("span", { class: "un" }, String(aj.tamanho_segmento ?? 40));
  const lemas = h("button", { class: "chave" + (aj.lematizar === false ? "" : " on"), role: "switch", "aria-checked": String(aj.lematizar !== false), onclick: tentar(async () => { await ajustar("lematizar", aj.lematizar === false); await ir("limpar"); }) }, h("i"), "Lematizar");
  const controle = h("div", {},
    h("div", { class: "ctl v" }, h("span", { style: "flex:1" }, "Segmento"), h("input", { type: "range", min: 20, max: 120, step: 5, value: aj.tamanho_segmento ?? 40, "aria-label": "Tamanho do segmento",
      oninput: e => { tam.textContent = e.target.value; },
      onchange: tentar(async e => { await ajustar("tamanho_segmento", +e.target.value); await ir("limpar"); }) }), tam, h("span", { class: "un" }, "palavras")),
    h("div", { class: "ctl" }, lemas));
  trocar(corpo, h("div", { class: "cols dois" }, h("div", { class: "pn" }, controle),
    h("div", { class: "pn centro" }, h("div", { class: "dupla tit" }, h("span", {}, "Original"), h("span", {}, "Depois da limpeza")), h("div", { class: "rol", id: "prev" }, h("div", { class: "grande" }, h("div", { class: "gira" }))))));
  let p;
  try { p = await api(base() + "/limpeza"); }
  catch (e) { if (minha === vez) trocar(document.getElementById("prev"), h("div", { class: "vazio" }, h("span", { style: "color:var(--alerta)" }, e.message))); return; }
  if (minha !== vez) return;
  trocar(document.getElementById("prev"), p.textos.map(t => h("div", { class: "par" },
    h("div", { class: "orig" }, h("small", {}, t.origem), t.original),
    h("div", { class: "segs" }, t.segmentos.map((sg, i) => h("div", { class: "seg" }, h("small", {}, i + 1),
      sg.map(([f, l, k]) => [h("span", { class: "k" + k, title: f === l ? f : `${f} → ${l}` }, l), " "])))))));
  const total = p.textos.reduce((n, t) => n + t.segmentos.length, 0);
  rodape(`Primeiros ${p.textos.length} textos, ${total} segmentos`, "");
}

// ---------- grupos
function telaGrupos() {
  const aj = projeto.ajustes || {};
  const campo = (icone, dica, atr) => h("label", { class: "cp", title: dica }, ic(icone), h("input", { type: "number", "aria-label": dica, ...atr }));
  const temArq = projeto.arquivos?.length > 0;
  trocar(corpo, h("div", { class: "pn centro" }, h("div", { class: "grande" },
    h("button", { class: "btn g", disabled: !temArq, title: "Rodar", "aria-label": "Rodar", onclick: tentar(rodar) }, ic("rodar")),
    h("div", { class: "campos" },
      campo("classe", "Número de classes", { min: 2, max: 20, value: (aj.divisoes ?? 9) + 1, onchange: tentar(e => ajustar("divisoes", Math.max(1, Math.min(19, +e.target.value - 1)))) }),
      campo("funil", "Mínimo por classe", { min: 0, value: aj.minimo_por_classe ?? 0, onchange: tentar(e => ajustar("minimo_por_classe", Math.max(0, +e.target.value))) })),
    (projeto.tem_resultado ? h("button", { class: "btn q ver", title: projeto.desatualizado ? "Ver resultado anterior" : "Ver resultados", "aria-label": "Ver resultados", onclick: () => ir("resultados") }, ic("resultados")) : null))));
  rodape(projeto.tem_resultado ? (projeto.desatualizado ? "Resultado desatualizado" : "Resultado pronto") : "Sem resultado", "");
}

async function rodar() {
  if (!projeto.arquivos?.length) throw new Error("Traga textos primeiro");
  await enviar(base() + "/analisar");
  const minha = ++vez;
  trocar(corpo, h("div", { class: "pn centro" }, h("div", { class: "grande" }, h("div", { class: "prog" }, h("div")),
    h("button", { class: "btn q", title: "Parar", "aria-label": "Parar", onclick: tentar(async () => { await enviar(base() + "/cancelar"); await ir("grupos"); }) }, ic("parar")))));
  while (minha === vez) {
    const e = await api(base() + "/estado");
    if (minha !== vez) return;
    if (e.estado === "pronto") { cacheFig = {}; projeto = await api(base()); resultado = null; visao = "classe"; return ir("resultados"); }
    if (e.estado !== "calculando") { rodape(e.erro || "Não foi possível analisar", ""); estado.firstChild.className = "er"; return ir("grupos"); }
    rodape(e.passo, "");
    await new Promise(r => setTimeout(r, 600));
  }
}

// ---------- resultados
async function telaResultados() {
  const minha = vez;
  resultado = resultado || await api(base() + "/resultado");
  if (minha !== vez) return;
  desenharBarra();
  const cs = resultado.classes || [];
  if (!cs.some(c => c.classe === classe)) classe = cs[0]?.classe;
  const c = cs.find(x => x.classe === classe);
  const trilho = h("div", { class: "pn" }, h("div", { class: "tit" }, h("span", {}, "Classes"), h("span", {}, cs.length)),
    h("div", { class: "rol" }, cs.map(x => h("div", { class: "lin" + (x.classe === classe ? " sel" : ""), style: `--c:${corClasse(x.classe)};--p:${Math.min(100, x.percentual * 3)}%`, onclick: () => { classe = x.classe; ir("resultados"); } },
      h("span", { class: "sw" }), h("span", { class: "nm" }, nomeClasse(x.classe)), h("span", { class: "pc" }, num(x.percentual, 0) + "%")))));
  const centro = h("div", { class: "pn centro" });
  const props = h("div", { class: "pn" }, h("div", { class: "tit" }, h("span", {}, "Propriedades")), c ? propriedades(c) : null);
  const comTrilho = visao === "classe" || visao === "nuvem", comProps = visao === "classe";
  trocar(corpo, h("div", { class: "cols" + (comProps ? "" : comTrilho ? " dois" : " um") }, comTrilho ? trilho : null, centro, comProps ? props : null));
  if (visao === "classe" || !c) paginaDaClasse(centro, c);
  else if (visao === "variaveis") await telaVariaveis(centro, minha);
  else if (visao === "tempo") await telaTempo(centro, minha);
  else if (visao === "rede") await telaRede(centro, minha);
  else await figura(centro, visao, minha);
  rodape(`${resultado.corpus?.textos ?? ""} textos, ${cs.length} classes`, resultado.aproveitamento != null ? `${num(resultado.aproveitamento, 0)}% classificados` : "");
}

function propriedades(c) {
  const cor = corClasse(c.classe);
  return h("div", { class: "prop", style: `--c:${cor}` },
    h("div", {}, h("label", {}, "Nome"), h("input", { type: "text", value: nomeClasse(c.classe),
      onchange: tentar(async e => { const n = { ...projeto.nomes_das_classes }; const v = e.target.value.trim(); if (v && v !== `Classe ${c.classe}`) n[c.classe] = v; else delete n[c.classe]; await mudar({ nomes_das_classes: n }); await ir("resultados"); }) })),
    h("div", {}, h("label", {}, "Cor"), h("div", { class: "cor" }, h("input", { type: "color", value: cor, onchange: tentar(async e => { await mudar({ cores_das_classes: { ...projeto.cores_das_classes, [c.classe]: e.target.value } }); await ir("resultados"); }) }), h("span", { class: "un", style: "color:var(--mudo)" }, cor))),
    c.variaveis?.length ? h("div", {}, h("label", {}, "Variáveis"), h("div", { class: "vars" }, c.variaveis.map(v => [h("span", {}, v.nome.replace("_", ": ")), h("span", {}, num(v.percentual, 0) + "%")]))) : null);
}

let modoVoc = "nuvem";
function paginaDaClasse(centro, c) {
  if (!c) return trocar(centro, h("div", { class: "vazio" }, ic("resultados")));
  const cor = corClasse(c.classe);
  const fortes = new Set(c.palavras.slice(0, 40).map(p => p.forma));
  const trechos = h("div", { class: "rol" });
  const destaca = t => t.split(" ").map(w => [fortes.has(w) ? h("b", { "data-w": w }, w) : w, " "]);
  const lig = (w, on) => trechos.querySelectorAll(`b[data-w="${CSS.escape(w)}"]`).forEach(b => b.classList.toggle("ativo", on));
  trocar(trechos, c.trechos.slice(0, 6).map((t, i) => h("div", { class: "trecho",}, h("small", {}, t.origem), destaca(t.texto))));
  const mx = Math.max(...c.palavras.map(p => p.qui2)), mn = Math.min(...c.palavras.slice(0, 40).map(p => p.qui2));
  const palavras = modoVoc === "nuvem"
    ? h("div", { class: "nuvem" }, [...c.palavras.slice(0, 40)].sort((a, b) => b.qui2 - a.qui2).map(p =>
        h("button", { style: `font-size:${13 + 21 * Math.pow((p.qui2 - mn) / Math.max(1e-9, mx - mn), 0.7)}px`,
          title: `χ² ${num(p.qui2, 1)} · ${p.na_classe}/${p.no_total}`, onmouseenter: () => lig(p.forma, true), onmouseleave: () => lig(p.forma, false), onclick: tentar(() => contexto(p.forma)) }, p.forma)))
    : h("div", { class: "rol", style: "max-height:260px" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Palavra"), h("th", { class: "n" }, "χ²"), h("th", { class: "n" }, "Na classe"), h("th", { class: "n" }, "Total"))),
        h("tbody", {}, c.palavras.map(p => h("tr", {}, h("td", { class: "palavra", onclick: tentar(() => contexto(p.forma)), onmouseenter: () => lig(p.forma, true), onmouseleave: () => lig(p.forma, false) }, p.forma),
          h("td", { class: "n" }, num(p.qui2, 1)), h("td", { class: "n" }, p.na_classe), h("td", { class: "n" }, p.no_total))))));
  const sv = h("div", { class: "sv" }, [["nuvem", "Nuvem"], ["tabela", "Tabela"]].map(([k, t]) => h("button", { class: modoVoc === k ? "on" : "", title: t, "aria-label": t, onclick: () => { modoVoc = k; paginaDaClasse(centro, c); } }, ic(k))));
  centro.style.setProperty("--c", cor);
  trocar(centro, h("div", { class: "cab", style: `--c:${cor}` }, h("div", { class: "ponto" }, c.classe), h("div", {}, h("h2", {}, nomeClasse(c.classe)), h("div", { class: "cf" }, h("span", {}, `${c.segmentos} ${resultado.unidade || "trechos"}`), h("span", {}, num(c.percentual, 0) + "%"))), h("div", { class: "mola" }), sv),
    h("div", { style: `--c:${cor}` }, palavras),
    h("div", { class: "tit" }, h("span", {}, "Trechos")), trechos);
}

async function contexto(forma) {
  const r = await api(`${base()}/trechos?palavra=${encodeURIComponent(forma)}`);
  const centro = corpo.querySelector(".pn.centro");
  const marca = new Set(r.formas);
  trocar(centro, h("div", { class: "cab", style: `--c:${corClasse(classe)}` }, h("div", { class: "ponto" }, "“"), h("div", {}, h("h2", {}, forma), h("div", { class: "cf" }, h("span", {}, `${r.trechos.length} trechos`))), h("div", { class: "mola" }),
      (projeto.ajustes?.ocultas || []).includes(forma) ? null : h("button", { class: "btn c", onclick: tentar(async () => { await ajustar("ocultas", [...(projeto.ajustes?.ocultas || []), forma]); await rodar(); }), title: "Esconder esta palavra e refazer", "aria-label": "Esconder" }, ic("esconder")),
      h("button", { class: "btn c", title: "Voltar", "aria-label": "Voltar", onclick: () => ir("resultados") }, ic("volta"))),
    h("div", { class: "rol", style: `--c:${corClasse(classe)}` }, r.trechos.map(t => h("div", { class: "trecho" }, h("small", {}, `${t.origem}${t.classe ? " – " + nomeClasse(t.classe) : ""}`),
      t.texto.split(" ").map(w => [marca.has(w) ? h("b", {}, w) : w, " "])))));
}

async function figura(centro, qual, minha) {
  const q = new URLSearchParams({ qual });
  if (qual === "similitude" || qual === "nuvem") q.set("classe", "0");
  const chave = q.toString();
  let r = cacheFig[chave];
  if (!r) {
    trocar(centro, h("div", { class: "grande" }, h("div", { class: "gira" })));
    try { r = cacheFig[chave] = await api(`${base()}/grafico?${q}`); }
    catch (e) { return trocar(centro, h("div", { class: "vazio" }, h("span", { style: "color:var(--alerta)" }, e.message))); }
    if (minha !== vez) return;
  }
  const svg = document.importNode(new DOMParser().parseFromString(r.svg, "image/svg+xml").documentElement, true);
  const interativo = qual === "afc" || qual === "similitude";
  const caixa = h("div", { class: "fig" + (interativo ? " z" : "") }, svg);
  trocar(centro, caixa);
  animar(svg, caixa, qual);
}

// torna o desenho do motor clicável: palavras abrem os trechos, classes se selecionam, roda do mouse dá zoom
function animar(svg, caixa, qual) {
  const porCor = new Map((resultado.classes || []).map(c => [corClasse(c.classe).toLowerCase(), c.classe]));
  const classeDe = el => porCor.get((el.getAttribute("fill") || "").toLowerCase()) || 0;
  const tocaveis = [];
  for (const t of svg.querySelectorAll("text")) {
    const txt = t.textContent.trim(), f = (t.getAttribute("fill") || "").toLowerCase();
    if (!txt || /^Fator \d/.test(txt)) continue;
    if (f === "white" || f === "#fff" || f === "#ffffff") { t.style.pointerEvents = "none"; continue; }
    if (qual === "dendrograma") continue;
    t.classList.add("pal"); t.dataset.k = classeDe(t); tocaveis.push(t);
    t.addEventListener("click", tentar(() => contexto(txt)));
  }
  for (const c of svg.querySelectorAll("circle")) { c.dataset.k = classeDe(c); tocaveis.push(c); }
  for (const r of svg.querySelectorAll("rect")) {
    const k = classeDe(r);
    if (!k) continue;
    r.classList.add("pil"); r.dataset.k = k;
    r.addEventListener("click", () => { classe = k; if (qual === "dendrograma") visao = "classe"; ir("resultados"); });
  }
  const aplicaFoco = () => {
    for (const el of tocaveis) {
      const k = +el.dataset.k;
      el.style.opacity = foco && qual === "afc" && classe && k && k !== classe ? ".14" : "1";
    }
  };
  aplicaFoco();
  if (qual === "afc" || qual === "similitude") {
    const v0 = svg.getAttribute("viewBox").split(" ").map(Number); let v = [...v0];
    svg.removeAttribute("width"); svg.removeAttribute("height");
    const aplica = () => svg.setAttribute("viewBox", v.map(x => x.toFixed(2)).join(" "));
    const esc = () => { const r = svg.getBoundingClientRect(), s = Math.min(r.width / v[2], r.height / v[3]); return { r, s, ox: (r.width - v[2] * s) / 2, oy: (r.height - v[3] * s) / 2 }; };
    const zoom = (f, cx, cy) => {
      const nw = Math.max(v0[2] / 10, Math.min(v0[2] * 1.3, v[2] * f)), nh = nw * v0[3] / v0[2];
      const fx = (cx - v[0]) / v[2], fy = (cy - v[1]) / v[3];
      v = [cx - fx * nw, cy - fy * nh, nw, nh]; aplica();
    };
    svg.addEventListener("wheel", e => {
      e.preventDefault(); const { r, s, ox, oy } = esc();
      zoom(e.deltaY < 0 ? .85 : 1 / .85, v[0] + (e.clientX - r.left - ox) / s, v[1] + (e.clientY - r.top - oy) / s);
    }, { passive: false });
    let arrasto = null;
    svg.addEventListener("pointerdown", e => { if (e.target.closest(".pal,.pil")) return; arrasto = { x: e.clientX, y: e.clientY, v: [...v] }; svg.setPointerCapture(e.pointerId); svg.classList.add("pega"); });
    svg.addEventListener("pointermove", e => { if (!arrasto) return; const { s } = esc(); v = [arrasto.v[0] - (e.clientX - arrasto.x) / s, arrasto.v[1] - (e.clientY - arrasto.y) / s, v[2], v[3]]; aplica(); });
    const solta = () => { arrasto = null; svg.classList.remove("pega"); };
    svg.addEventListener("pointerup", solta); svg.addEventListener("pointercancel", solta);
    const meio = () => [v[0] + v[2] / 2, v[1] + v[3] / 2];
    const bot = (icone, dica, f) => h("button", { class: "btn q", title: dica, "aria-label": dica, onclick: f }, ic(icone));
    caixa.append(h("div", { class: "ferr" },
      bot("mais", "Aproximar", () => zoom(.7, ...meio())), bot("menos", "Afastar", () => zoom(1 / .7, ...meio())),
      bot("centrar", "Centralizar", () => { v = [...v0]; aplica(); })));
    if (qual === "afc") caixa.append(h("button", { class: "chave foco" + (foco ? " on" : ""), role: "switch", title: "Foco na classe", "aria-label": "Foco na classe", "aria-checked": String(foco),
      onclick: e => { foco = !foco; e.currentTarget.classList.toggle("on", foco); e.currentTarget.setAttribute("aria-checked", String(foco)); aplicaFoco(); } }, h("i"), ic("foco")));
  }
}


// ---------- OpenAlex (só na versão web: a página consulta a API e entrega um CSV ao projeto)
const OA = "https://api.openalex.org/works";
const oaResumo = inv => {
  if (!inv) return "";
  const p = [];
  for (const [w, pos] of Object.entries(inv)) for (const i of pos) p[i] = w;
  return p.filter(x => x !== undefined).join(" ").replace(/<[^>]+>/g, " ")
    .replace(/^\s*(abstract|resumo|resumen|summary)\s*[:.\-–—]?\s+/i, "")
    .replace(/\s*(palavras[- ]chave|keywords?|key words|palabras[- ]clave)\s*:.*$/is, "")
    .replace(/\s*(©|\(c\)|copyright)\s.*$/is, "").replace(/\s+/g, " ").trim();
};
function oaFiltro(e) {
  const f = ["type:!paratext"];
  if (e.resumo) f.push("has_abstract:true");
  if (/^\d{4}-\d{3}[\dXx]$/.test(e.busca.trim())) f.push("primary_location.source.issn:" + e.busca.trim());
  else if (e.busca.trim()) f.push("title_and_abstract.search:" + e.busca.trim().replace(/[,|]/g, " "));
  if (e.de) f.push("from_publication_date:" + e.de + "-01-01");
  if (e.ate) f.push("to_publication_date:" + e.ate + "-12-31");
  return f;
}
const oaUrl = (e, extra) => {
  return `${OA}?${new URLSearchParams({ filter: oaFiltro(e).join(","), ...extra })}`;
};
async function oaPegar(url, tentativas = 3) {
  for (let n = 0; ; n++) {
    const r = await fetch(url);
    if (r.ok) return r.json();
    if ((r.status === 429 || r.status >= 500) && n < tentativas) { await new Promise(t => setTimeout(t, 500 * 2 ** n)); continue; }
    throw new Error(`OpenAlex respondeu ${r.status}`);
  }
}
function abrirOpenAlex() {
  const e = { busca: "", de: "", ate: "", resumo: true, limite: 1000 };
  const d = h("dialog", { class: "ajustes largo" });
  let parar = false, ocupado = false, contagem = null, espera = null;
  const fechar = () => { parar = true; d.close(); d.remove(); };
  const ler = () => { e.busca = campo.value; e.de = de.value; e.ate = ate.value; };
  const campo = h("input", { class: "oa-busca", placeholder: "", "aria-label": "Busca", onkeydown: ev => ev.key === "Enter" && atualizar() });
  const de = h("input", { class: "oa-ano", type: "number", min: 1900, max: 2100, "aria-label": "Ano inicial", placeholder: "—", oninput: () => adiar() });
  const ate = h("input", { class: "oa-ano", type: "number", min: 1900, max: 2100, "aria-label": "Ano final", placeholder: "—", oninput: () => adiar() });
  campo.addEventListener("input", () => adiar());
  const numero = h("div", { class: "oa-num" }, "—");
  const barra = h("div", { class: "oa-barra" }, h("i"));
  const baixar = h("button", { class: "btn g", onclick: tentar(importar) }, ic("baixar2"), "Importar");
  const msg = h("div", { class: "oa-msg" });
  function adiar() { clearTimeout(espera); espera = setTimeout(atualizar, 450); }
  async function atualizar() {
    ler();
    if (!e.busca.trim()) { numero.textContent = "—"; contagem = null; return; }
    try { contagem = (await oaPegar(oaUrl(e, { "per-page": 1, select: "id" }))).meta.count; numero.textContent = contagem.toLocaleString("pt-BR"); msg.textContent = ""; }
    catch (x) { numero.textContent = "—"; msg.textContent = x.message; }
  }
  async function importar() {
    if (ocupado) return; ler();
    if (!e.busca.trim()) { campo.focus(); return; }
    await atualizar(); if (!contagem) return;
    ocupado = true; parar = false; baixar.disabled = true;
    const total = Math.min(contagem, e.limite, 10000), linhas = [["texto", "ano", "idioma_declarado", "tipo", "periodico", "pais"]], vistos = new Set();
    try {
      for (let pg = 1; linhas.length - 1 < total && !parar; pg++) {
        const r = await oaPegar(oaUrl(e, { "per-page": 100, page: pg, select: "id,title,publication_year,language,type,primary_location,authorships,abstract_inverted_index" }));
        if (!r.results.length) break;
        for (const w of r.results) {
          if (vistos.has(w.id)) continue; vistos.add(w.id);
          const resumo = oaResumo(w.abstract_inverted_index), titulo = (w.title || "").trim();
          if (e.resumo && !resumo) continue;
          const texto = titulo ? (/[.!?]$/.test(titulo) ? titulo : titulo + ".") + " " + resumo : resumo;
          if (texto.trim().length < 30) continue;
          linhas.push([texto.trim(), w.publication_year || "", w.language || "", w.type || "", w.primary_location?.source?.display_name || "",
            w.authorships?.[0]?.countries?.[0] || ""]);
          if (linhas.length - 1 >= total) break;
        }
        barra.firstChild.style.width = Math.min(100, 100 * (linhas.length - 1) / total) + "%";
        await new Promise(t => setTimeout(t, 220));
      }
      if (linhas.length < 2) throw new Error("nenhuma obra com resumo");
      const csv = "\ufeff" + linhas.map(l => l.map(c => '"' + String(c).replace(/"/g, '""') + '"').join(";")).join("\n");
      const nome = `openalex_${e.busca.trim().slice(0, 30).replace(/[^\p{L}\p{N}]+/gu, "_")}_${new Date().toISOString().slice(0, 10).replaceAll("-", "")}.csv`;
      projeto = await api(`${base()}/arquivo?nome=${encodeURIComponent(nome)}`, { method: "POST", body: new Blob([csv], { type: "text/csv" }) });
      fechar(); previa = null; resultado = null; await ir("textos");
    } finally { ocupado = false; baixar.disabled = false; }
  }
  trocar(d, h("div", { class: "aj-cab" }, ic("busca"), h("h2", {}, "OpenAlex"), h("div", { class: "mola" }), h("button", { class: "btn q", "aria-label": "Fechar", onclick: fechar }, ic("fechar"))),
    h("div", { class: "aj-sec" }, campo, h("div", { class: "oa-linha" }, de, h("span", {}, "–"), ate,
      h("button", { class: "chip on", title: "Só com resumo", onclick: ev => { e.resumo = !e.resumo; ev.currentTarget.classList.toggle("on", e.resumo); atualizar(); } }, ic("arquivo")),
      h("div", { class: "mola" }), numero),
      h("div", { class: "chips", style: "margin:14px 0" }, [200, 500, 1000, 2000, 5000].map(n => h("button", { class: "chip" + (n === e.limite ? " on" : ""), onclick: ev => { e.limite = n; ev.currentTarget.parentNode.querySelectorAll(".chip").forEach(c => c.classList.toggle("on", c === ev.currentTarget)); } }, n.toLocaleString("pt-BR")))),
      barra, h("div", { style: "display:flex;gap:8px;margin-top:14px" }, baixar, h("button", { class: "btn q", title: "Parar", onclick: () => { parar = true; } }, ic("fechar"))), msg));
  d.addEventListener("click", ev => { if (ev.target === d) fechar(); }); d.addEventListener("close", () => d.remove());
  document.body.append(d); d.showModal(); campo.focus();
}

// ---------- projetos
async function abrirProjetos() {
  const lista = await api("projetos");
  const d = h("dialog", { class: "ajustes" });
  const fechar = () => { d.close(); d.remove(); };
  const abrir = id => tentar(async () => { fechar(); projeto = await api("projeto/" + id); resultado = null; cacheFig = {}; classe = 1; visao = "classe"; await ir(projeto.tem_resultado ? "resultados" : "textos"); });
  trocar(d, h("div", { class: "aj-cab" }, ic("projetos"), h("h2", {}, "Projetos"), h("div", { class: "mola" }),
      h("button", { class: "btn q", title: "Novo projeto", onclick: tentar(async () => { const n = await enviar("projetos", { nome: "Novo corpus" }); await abrir(n.id)(); }) }, ic("mais")),
      h("button", { class: "btn q", "aria-label": "Fechar", onclick: fechar }, ic("fechar"))),
    h("div", { class: "aj-sec" }, lista.map(p => h("button", { class: "proj" + (p.id === projeto.id ? " on" : ""), onclick: abrir(p.id) }, h("b", {}, p.nome), h("small", {}, p.id.slice(0, 8))))));
  d.addEventListener("click", e => { if (e.target === d) fechar(); }); d.addEventListener("close", () => d.remove());
  document.body.append(d); d.showModal();
}

// ---------- o que cada valor de uma variável tem de próprio (especificidades de Lafon)
let varEsp = null;
async function telaVariaveis(centro, minha) {
  const vars = resultado.variaveis_comparaveis || [];
  if (!vars.includes(varEsp)) varEsp = vars.find(v => /ano|data|per[ií]odo|tempo|autor/i.test(v)) || vars[0];
  const topo = h("div", { class: "tempo-topo" }, h("div", { class: "sv" }, vars.map(v => h("button", { class: v === varEsp ? "on" : "", onclick: () => { varEsp = v; ir("resultados"); } }, v))));
  let r;
  try { r = await api(`${base()}/especificidades?variavel=${encodeURIComponent(varEsp)}`); }
  catch (e) { if (minha !== vez) return; return trocar(centro, topo, h("div", { class: "vazio" }, h("span", { style: "color:var(--alerta)" }, e.message))); }
  if (minha !== vez) return;
  const mods = r.modalidades || [];
  const cols = mods.map((m, j) => {
    const lista = r.linhas.map(l => ({ forma: l.forma, e: l.escores[j], n: l.efetivos[j] })).filter(l => l.e !== null && l.e > 0 && l.n >= 3)
      .sort((a, b) => b.e - a.e).slice(0, 14);
    const mx = Math.max(2, ...lista.map(l => l.e));
    const valor = String(m.nome ?? m);
    return h("div", { class: "esp-col" }, h("div", { class: "esp-cab" }, valor,
      h("button", { class: "btn q", title: "Analisar só " + valor, onclick: tentar(async () => {
        const n = await enviar(base() + "/subprojeto", { variavel: varEsp, valores: [valor] });
        projeto = await api("projeto/" + n.id); resultado = null; cacheFig = {}; await ir("grupos"); await rodar(); }) }, ic("filtro"))),
      lista.length ? lista.map(l => h("button", { class: "esp-lin", title: `escore ${num(l.e, 1)} · ${l.n}×`, onclick: tentar(() => contexto(l.forma)) },
        h("i", { style: `width:${Math.max(4, 100 * l.e / mx)}%;opacity:${l.e >= 2 ? 1 : .35}` }), h("span", {}, l.forma))) : h("div", { class: "esp-vazio" }, "—"));
  });
  trocar(centro, topo, h("div", { class: "esp" }, cols));
}

// ---------- ajustes (engrenagem)
async function abrirAjustes() {
  if (!previa) { try { previa = await api(base() + "/previa"); } catch (e) { /* sem prévia: só as palavras escondidas */ } }
  const d = h("dialog", { class: "ajustes" });
  const fechar = () => { d.close(); d.remove(); };
  const desenhar = () => {
    const lista = projeto.ajustes?.ocultas || [];
    const idi = previa?.idiomas || {}, conhecidos = Object.entries(idi).filter(([k]) => k !== "?"), somaId = conhecidos.reduce((a, [, n]) => a + n, 0),
      domin = conhecidos.length > 1 && conhecidos.sort((a, b) => b[1] - a[1])[0][1] >= 0.6 * somaId ? conhecidos[0][0] : "",
      escolhido = projeto.ajustes?.idioma || domin || "*";
    trocar(d, h("div", { class: "aj-cab" }, ic("ajustes"), h("div", { class: "mola" }), h("button", { class: "btn q", "aria-label": "Fechar", onclick: fechar }, ic("fechar"))),
      Object.keys(idi).filter(k => k !== "?").length > 1 ? h("div", { class: "aj-sec" }, h("div", { class: "aj-tit", title: "Idioma" }, ic("idioma")),
        h("div", { class: "chips" }, [["*", "todos"], ...Object.entries(idi).filter(([k]) => k !== "?").sort((a, b) => b[1] - a[1]).map(([k, n]) => [k, `${k} ${n}`])].map(([k, t]) =>
          h("button", { class: "chip" + (escolhido === k ? " on" : ""), onclick: tentar(async () => { await ajustar("idioma", k); desenhar(); }) }, t)))) : null,
      h("div", { class: "aj-sec" }, h("div", { class: "aj-tit", title: "Palavras escondidas" }, ic("esconder")),
        lista.length ? h("div", { class: "chips" }, lista.map(w => h("button", { class: "chip", title: "Devolver", onclick: tentar(async () => { await ajustar("ocultas", lista.filter(x => x !== w)); desenhar(); }) }, w, ic("fechar"))))
          : h("div", { class: "aj-vazio" }, ic("esconder"))));
  };
  desenhar(); d.addEventListener("click", e => { if (e.target === d) fechar(); }); d.addEventListener("close", () => d.remove());
  document.body.append(d); d.showModal();
}

// ---------- tempo: como cada classe muda ao longo de uma variável (ano, período, perfil...)
const sv = (tag, atr, ...filhos) => {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(atr || {})) if (v !== null && v !== undefined) e.setAttribute(k, v);
  for (const f of filhos.flat()) if (f !== null && f !== undefined && f !== false) e.append(f.nodeType ? f : document.createTextNode(String(f)));
  return e;
};
const tendenciaDe = k => {
  const t = (resultado.tendencias || []).find(x => x.variavel === varTempo && x.classe === k && x.q < 0.05);
  return t ? h("b", { class: "tend", title: `${t.sentido} (q = ${t.q < 0.001 ? "<0,001" : num(t.q, 3)})`, style: "margin-left:6px" }, t.sentido === "cresce" ? "↗" : t.sentido === "diminui" ? "↘" : "") : null;
};
let varTempo = null, modoTempo = "linhas";
async function telaTempo(centro, minha) {
  const vars = resultado.variaveis_comparaveis || [];
  if (!vars.includes(varTempo)) varTempo = vars.find(v => /ano|data|per[ií]odo|tempo|semestre|m[eê]s/i.test(v)) || vars[0];
  const topo = (extra) => h("div", { class: "tempo-topo" },
    h("div", { class: "sv" }, vars.map(v => h("button", { class: v === varTempo ? "on" : "", onclick: () => { varTempo = v; ir("resultados"); } }, v))),
    h("div", { class: "mola" }),
    h("div", { class: "sv" }, [["linhas", "Linhas", "tempo"], ["areas", "Áreas", "areas"]].map(([k, t, i]) => h("button", { class: modoTempo === k ? "on" : "", title: t, "aria-label": t, onclick: () => { modoTempo = k; ir("resultados"); } }, ic(i)))),
    extra);
  let r;
  try { r = await api(`${base()}/serie?variavel=${encodeURIComponent(varTempo)}`); }
  catch (e) { if (minha !== vez) return; return trocar(centro, topo(), h("div", { class: "vazio" }, h("span", { style: "color:var(--alerta)" }, e.message))); }
  if (minha !== vez) return;
  const W = Math.max(640, (centro.clientWidth || 920) - 36), H = Math.max(340, (centro.clientHeight || 640) - 170), M = { l: 54, r: 18, t: 20, b: 64 };
  const n = r.valores.length, nk = r.classes.length;
  const tot = r.contagem.map(l => l.reduce((a, b) => a + b, 0));
  const pct = r.contagem.map((l, i) => l.map(x => tot[i] ? 100 * x / tot[i] : 0));
  const x = i => M.l + (n === 1 ? (W - M.l - M.r) / 2 : i * (W - M.l - M.r) / (n - 1));
  const topoY = modoTempo === "areas" ? 100 : Math.min(100, Math.max(20, Math.ceil(Math.max(...pct.flat()) / 10) * 10 + 5));
  const y = v => H - M.b - v / topoY * (H - M.t - M.b);
  const svg = sv("svg", { viewBox: `0 0 ${W} ${H}`, class: "grafico", role: "img" });
  for (let g = 0; g <= topoY; g += topoY <= 40 ? 10 : 25) {
    svg.append(sv("line", { x1: M.l, x2: W - M.r, y1: y(g), y2: y(g), class: "grade" }), sv("text", { x: M.l - 8, y: y(g) + 4, class: "eixo", "text-anchor": "end" }, g + "%"));
  }
  const passo = Math.ceil(n / 14);
  r.valores.forEach((v, i) => { if (i % passo === 0) svg.append(sv("text", { x: x(i), y: H - M.b + 20, class: "eixo", "text-anchor": "middle" }, v), sv("text", { x: x(i), y: H - M.b + 36, class: "eixo n", "text-anchor": "middle" }, "n=" + tot[i])); });
  const grupos = new Map();
  const foco = k => { for (const [kk, g] of grupos) g.style.opacity = !k || kk === k ? "1" : ".13"; };
  if (modoTempo === "areas") {
    const base = Array(n).fill(0);
    r.classes.forEach((k, j) => {
      const baixo = base.slice(), alto = base.map((b, i) => b + pct[i][j]);
      alto.forEach((a, i) => base[i] = a);
      const pts = [...alto.map((a, i) => `${x(i)},${y(a)}`), ...baixo.map((b, i) => [x(i), y(b)]).reverse().map(p => p.join(","))].join(" ");
      const g = sv("g", { class: "serie" }, sv("polygon", { points: pts, fill: corClasse(k), stroke: "#fff", "stroke-width": 1.2 }, sv("title", {}, nomeClasse(k))));
      grupos.set(k, g); svg.append(g);
    });
  } else {
    r.classes.forEach((k, j) => {
      const cor = corClasse(k);
      const g = sv("g", { class: "serie", style: `--c:${cor}` },
        sv("polyline", { points: pct.map((l, i) => `${x(i)},${y(l[j])}`).join(" "), fill: "none", stroke: cor, "stroke-width": 2.6, "stroke-linejoin": "round", "stroke-linecap": "round" }),
        pct.map((l, i) => sv("circle", { cx: x(i), cy: y(l[j]), r: 5, fill: tot[i] < 30 ? "#fff" : cor, stroke: cor, "stroke-width": 2.2 },
          sv("title", {}, `${nomeClasse(k)}, ${r.valores[i]}: ${num(l[j], 0)}% (${r.contagem[i][j]} de ${tot[i]})`))));
      g.addEventListener("pointerenter", () => foco(k)); g.addEventListener("pointerleave", () => foco(classe && fixa ? classe : 0));
      grupos.set(k, g); svg.append(g);
    });
  }
  let fixa = false;
  const leg = h("div", { class: "leg" }, r.classes.map(k => h("button", { style: `--c:${corClasse(k)}`, onmouseenter: () => foco(k), onmouseleave: () => foco(0),
    onclick: () => { classe = k; visao = "classe"; ir("resultados"); } }, h("i"), nomeClasse(k), tendenciaDe(k))));
  trocar(centro, topo(), h("div", { class: "tempo" }, svg), leg);
}

// ---------- tópicos: classes, palavras típicas e variáveis numa rede só
let termosRede = 6, variaveisRede = 1;
async function telaRede(centro, minha) {
  let r;
  try { r = await api(`${base()}/rede?termos=${termosRede}&variaveis=${variaveisRede}`); }
  catch (e) { if (minha !== vez) return; return trocar(centro, h("div", { class: "vazio" }, h("span", { style: "color:var(--alerta)" }, e.message))); }
  if (minha !== vez) return;
  const nos = r.nos.map((no, i) => ({ ...no, i, x: 0, y: 0, vx: 0, vy: 0 }));
  const por = new Map(nos.map(no => [no.id, no]));
  const ligs = r.ligacoes.map(l => ({ ...l, a: por.get(l.de), b: por.get(l.para) })).filter(l => l.a && l.b);
  const classesNo = nos.filter(no => no.tipo === "classe");
  classesNo.forEach((no, j) => { const t = 2 * Math.PI * j / classesNo.length; no.x = 260 * Math.cos(t); no.y = 260 * Math.sin(t); });
  nos.filter(no => no.tipo !== "classe").forEach((no, j) => { const pai = ligs.find(l => l.b === no)?.a || classesNo[0]; no.x = pai.x * 1.3 + Math.cos(j * 2.4) * 60; no.y = pai.y * 1.3 + Math.sin(j * 2.4) * 60; });
  const raio = no => no.tipo === "classe" ? 20 + Math.sqrt(no.peso) * 4.5 : no.tipo === "variavel" ? 7 : 4;
  const folga = l => l.entre ? 330 : l.a.tipo === "classe" && l.b.tipo === "variavel" ? 110 : 78;
  for (let it = 0; it < 420; it++) {
    const t = 1 - it / 420;
    for (const a of nos) for (const b of nos) {
      if (a.i >= b.i) continue;
      let dx = a.x - b.x, dy = a.y - b.y, d2 = dx * dx + dy * dy + 0.01, d = Math.sqrt(d2);
      const forca = (a.tipo === "classe" && b.tipo === "classe" ? 52000 : a.tipo === "classe" || b.tipo === "classe" ? 9000 : 2300) / d2;
      const minimo = raio(a) + raio(b) + 26;
      const extra = d < minimo ? (minimo - d) * 0.5 : 0;
      dx /= d; dy /= d;
      a.vx += dx * (forca + extra); a.vy += dy * (forca + extra); b.vx -= dx * (forca + extra); b.vy -= dy * (forca + extra);
    }
    for (const l of ligs) {
      const dx = l.b.x - l.a.x, dy = l.b.y - l.a.y, d = Math.sqrt(dx * dx + dy * dy) || 1, f = (d - folga(l)) * (l.entre ? 0.004 : 0.03) / (l.entre ? 1 : 1);
      l.a.vx += dx / d * f; l.a.vy += dy / d * f; l.b.vx -= dx / d * f; l.b.vy -= dy / d * f;
    }
    for (const no of nos) { no.vx -= no.x * 0.004; no.vy -= no.y * 0.004; no.x += no.vx * 0.4 * t; no.y += no.vy * 0.4 * t; no.vx *= 0.6; no.vy *= 0.6; }
  }
  const xs = nos.map(n => n.x), ys = nos.map(n => n.y), m = 90;
  const v0 = [Math.min(...xs) - m, Math.min(...ys) - m, Math.max(...xs) - Math.min(...xs) + 2 * m, Math.max(...ys) - Math.min(...ys) + 2 * m];
  let v = [...v0];
  const svg = sv("svg", { viewBox: v.join(" "), class: "rede" });
  const maxPeso = Math.max(...ligs.filter(l => !l.entre).map(l => l.peso));
  const gl = sv("g"), gn = sv("g");
  const traco = new Map();
  for (const l of ligs) {
    const cor = l.entre ? "#9aa0a8" : l.b.tipo === "variavel" ? "#6b7280" : corClasse(l.a.classe);
    const e = sv("line", { x1: l.a.x, y1: l.a.y, x2: l.b.x, y2: l.b.y, stroke: cor, "stroke-width": l.entre ? 1 + l.peso * 7 : 0.8 + 2.6 * l.peso / maxPeso,
      "stroke-dasharray": l.b.tipo === "variavel" ? "5 4" : l.entre ? "2 5" : null, "stroke-linecap": "round", opacity: l.entre ? .55 : .6 });
    gl.append(e); for (const no of [l.a, l.b]) (traco.get(no) || traco.set(no, []).get(no)).push([e, l]);
  }
  const els = new Map();
  for (const no of nos) {
    let g;
    if (no.tipo === "classe") {
      const cor = corClasse(no.classe), rr = raio(no);
      g = sv("g", { class: "no classe", style: "cursor:pointer" },
        sv("circle", { r: rr, fill: cor }), sv("text", { y: 6, "text-anchor": "middle", class: "num", fill: "#fff" }, String(no.classe)),
        sv("text", { y: rr + 18, "text-anchor": "middle", class: "rot", fill: "#1b1f24" }, nomeClasse(no.classe)));
      g.addEventListener("click", () => { classe = no.classe; visao = "classe"; ir("resultados"); });
    } else if (no.tipo === "termo") {
      g = sv("g", { class: "no termo", style: "cursor:pointer" },
        sv("circle", { r: 4, fill: corClasse(no.classe) }), sv("text", { x: 8, y: 4, class: "pal", fill: corClasse(no.classe) }, no.rotulo));
      g.addEventListener("click", tentar(() => contexto(no.rotulo)));
    } else {
      const larg = no.rotulo.length * 6.4 + 14;
      g = sv("g", { class: "no variavel" }, sv("circle", { r: 6.5, fill: "#1d2025" }),
        sv("rect", { class: "dica", x: -larg / 2, y: -34, width: larg, height: 22, rx: 11, fill: "#1d2025" }),
        sv("text", { class: "dica", y: -19, "text-anchor": "middle", fill: "#fff" }, no.rotulo));
    }
    g.setAttribute("transform", `translate(${no.x} ${no.y})`);
    g.addEventListener("pointerenter", () => realca(no)); g.addEventListener("pointerleave", () => realca(null));
    // arrastar um nó
    g.addEventListener("pointerdown", e => {
      e.stopPropagation(); const r0 = svg.getBoundingClientRect(), s = Math.min(r0.width / v[2], r0.height / v[3]); let moveu = false;
      const mv = ev => { moveu = true; no.x += ev.movementX / s; no.y += ev.movementY / s; g.setAttribute("transform", `translate(${no.x} ${no.y})`);
        for (const [e2, l] of traco.get(no) || []) { e2.setAttribute("x1", l.a.x); e2.setAttribute("y1", l.a.y); e2.setAttribute("x2", l.b.x); e2.setAttribute("y2", l.b.y); } };
      const up = () => { window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up); if (moveu) g.dataset.arrastou = "1"; setTimeout(() => delete g.dataset.arrastou, 0); };
      window.addEventListener("pointermove", mv); window.addEventListener("pointerup", up);
    });
    g.addEventListener("click", e => { if (g.dataset.arrastou) e.stopImmediatePropagation(); }, true);
    els.set(no, g); gn.append(g);
  }
  function realca(no) {
    const viz = new Set(no ? [no, ...(traco.get(no) || []).flatMap(([, l]) => [l.a, l.b])] : []);
    for (const [n2, g] of els) g.style.opacity = !no || viz.has(n2) ? "1" : ".12";
    for (const [n2, lista] of traco) for (const [e2, l] of lista) e2.style.opacity = !no ? (l.entre ? .55 : .6) : (l.a === no || l.b === no ? 1 : .05);
  }
  svg.append(gl, gn);
  const aplica = () => svg.setAttribute("viewBox", v.map(q => q.toFixed(1)).join(" "));
  const esc = () => { const rc = svg.getBoundingClientRect(), s = Math.min(rc.width / v[2], rc.height / v[3]); return { rc, s, ox: (rc.width - v[2] * s) / 2, oy: (rc.height - v[3] * s) / 2 }; };
  const zoom = (f, cx, cy) => { const nw = Math.max(v0[2] / 8, Math.min(v0[2] * 1.4, v[2] * f)), nh = nw * v0[3] / v0[2], fx = (cx - v[0]) / v[2], fy = (cy - v[1]) / v[3]; v = [cx - fx * nw, cy - fy * nh, nw, nh]; aplica(); };
  svg.addEventListener("wheel", e => { e.preventDefault(); const { rc, s, ox, oy } = esc(); zoom(e.deltaY < 0 ? .85 : 1 / .85, v[0] + (e.clientX - rc.left - ox) / s, v[1] + (e.clientY - rc.top - oy) / s); }, { passive: false });
  let arr = null;
  svg.addEventListener("pointerdown", e => { arr = { x: e.clientX, y: e.clientY, v: [...v] }; svg.setPointerCapture(e.pointerId); svg.classList.add("pega"); });
  svg.addEventListener("pointermove", e => { if (!arr) return; const { s } = esc(); v = [arr.v[0] - (e.clientX - arr.x) / s, arr.v[1] - (e.clientY - arr.y) / s, v[2], v[3]]; aplica(); });
  const solta = () => { arr = null; svg.classList.remove("pega"); };
  svg.addEventListener("pointerup", solta); svg.addEventListener("pointercancel", solta);
  const meio = () => [v[0] + v[2] / 2, v[1] + v[3] / 2];
  const bot = (icone, dica, f) => h("button", { class: "btn q", title: dica, "aria-label": dica, onclick: f }, ic(icone));
  const mais = (k, t) => h("button", { class: termosRede === k ? "on" : "", onclick: () => { termosRede = k; ir("resultados"); } }, t);
  const caixa = h("div", { class: "fig z" }, svg,
    h("div", { class: "ferr" }, bot("mais", "Aproximar", () => zoom(.7, ...meio())), bot("menos", "Afastar", () => zoom(1 / .7, ...meio())), bot("centrar", "Centralizar", () => { v = [...v0]; aplica(); })),
    h("div", { class: "ctrl-rede" },
      h("div", { class: "sv", title: "Palavras por classe" }, mais(3, "3"), mais(6, "6"), mais(10, "10")),
      resultado.variaveis_comparaveis?.length ? h("div", { class: "sv", title: "Variáveis por tópico" }, ic("tempo"), [0, 1, 2, 3].map(n => h("button", { class: variaveisRede === n ? "on" : "", onclick: () => { variaveisRede = n; ir("resultados"); } }, String(n)))) : null));
  trocar(centro, caixa);
}

async function exportar() {
  rodape("Preparando", "");
  const b = await api(base() + "/exportar", { binario: true });
  const a = h("a", { href: URL.createObjectURL(b), download: "resultados.zip" });
  document.body.append(a); a.click(); a.remove();
  rodape("Exportado", "");
}

// ---------- início
(async function iniciar() {
  try {
    const lista = await api("projetos");
    const pedido = new URLSearchParams(location.hash.slice(1)).get("p");
    const id = (lista.find(p => p.id === pedido) || lista[0])?.id || (await enviar("projetos", { nome: "Meu corpus" })).id;
    projeto = await api("projeto/" + id);
    const e = await api(base() + "/estado");
    if (e.estado === "calculando") { passo = "grupos"; desenharBarra(); return rodar(); }
    await ir(projeto.tem_resultado ? "resultados" : "textos");
  } catch (e) {
    trocar(corpo, h("div", { class: "vazio" }, e.message));
  }
})();

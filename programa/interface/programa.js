"use strict";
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
  baixar: "M12 4v11 M7 11l5 5 5-5 M5 20h14",
  rodar: "M7 4l12 8-12 8z",
  parar: "M6 6h12v12H6z",
  seta: "M5 12h14 M13 6l6 6-6 6",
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
let cacheFig = {}, foco = true;
const mudar = async d => { cacheFig = {}; projeto = await enviar(base(), d); };
const ajustar = (k, v) => mudar({ ajustes: { ...projeto.ajustes, [k]: v } });

// ---------- barra
function bt(icone, rotulo, o = {}) {
  return h("button", { class: "bt" + (o.on ? " on" : "") + (o.go ? " go" : ""), disabled: o.off, title: o.dica || rotulo, onclick: o.f && tentar(o.f) }, ic(icone), h("span", {}, rotulo));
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
    ped.push(bt("arquivo", "Arquivos", { f: () => arqs.click() }), bt("pasta", "Pasta", { f: () => pasta.click() }), arqs, pasta);
  }
  if (passo === "grupos") ped.push(bt("rodar", "Rodar", { go: true, cor: "#7b1fa2", off: !temArq, f: rodar }));
  if (passo === "resultados") {
    ped.push(bt("classe", "Classes", { cor: "#1d4ed8", on: visao === "classe", f: () => ver("classe") }),
      bt("arvore", "Árvore", { cor: "#2e7d32", on: visao === "dendrograma", f: () => ver("dendrograma") }),
      bt("mapa", "Mapa", { cor: "#b45309", on: visao === "afc", off: !resultado?.classes || resultado.classes.length < 3, f: () => ver("afc") }),
      bt("conexoes", "Conexões", { cor: "#00838f", on: visao === "similitude", f: () => ver("similitude") }),
      bt("nuvem", "Nuvem", { cor: "#ad1457", on: visao === "nuvem", f: () => ver("nuvem") }));
  }
  ped.push(mola());
  if (passo === "resultados") ped.push(bt("baixar", "Exportar", { f: exportar }));
  const prox = { textos: ["limpar", "Limpar"], limpar: ["grupos", "Grupos"] }[passo];
  if (prox && temArq) ped.push(bt("seta", prox[1], { go: true, cor: "#1e6b5c", f: () => ir(prox[0]) }));
  trocar(barra, h("input", { class: "nome", value: projeto.nome, "aria-label": "Nome do projeto", onchange: tentar(e => mudar({ nome: e.target.value.trim() || "Projeto" })) }), sep(), ped);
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
  trocar(corpo, h("div", { class: "cols dois" }, h("div", { class: "pn" }, h("div", { class: "tit" }, h("span", {}, "Ajustes")), controle),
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
  const n = h("input", { type: "number", min: 2, max: 20, value: (aj.divisoes ?? 9) + 1, "aria-label": "Número de classes",
    onchange: tentar(e => ajustar("divisoes", Math.max(1, Math.min(19, +e.target.value - 1)))) });
  const temArq = projeto.arquivos?.length > 0;
  trocar(corpo, h("div", { class: "cols dois" },
    h("div", { class: "pn" }, h("div", { class: "tit" }, h("span", {}, "Ajustes")),
      h("div", { class: "ctl" }, h("span", {}, "Classes"), n),
      h("div", { class: "ctl" }, h("span", {}, "Mínimo por classe"), h("input", { type: "number", min: 0, value: aj.minimo_por_classe ?? 0, "aria-label": "Mínimo por classe",
        onchange: tentar(e => ajustar("minimo_por_classe", Math.max(0, +e.target.value))) }))),
    h("div", { class: "pn centro" }, h("div", { class: "grande" },
      h("button", { class: "btn g", disabled: !temArq, onclick: tentar(rodar) }, ic("rodar"), "Rodar"),
      (projeto.tem_resultado ? h("button", { class: "btn", onclick: () => ir("resultados") }, ic("resultados"), projeto.desatualizado ? "Ver resultado anterior" : "Ver resultados") : null)))));
  rodape(projeto.tem_resultado ? (projeto.desatualizado ? "Resultado desatualizado" : "Resultado pronto") : "Sem resultado", "");
}

async function rodar() {
  await enviar(base() + "/analisar");
  const minha = ++vez;
  trocar(corpo, h("div", { class: "pn centro" }, h("div", { class: "grande" }, h("div", { class: "prog" }, h("div")),
    h("button", { class: "tg", onclick: tentar(async () => { await enviar(base() + "/cancelar"); await ir("grupos"); }) }, ic("parar"), "Parar"))));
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
  trocar(corpo, h("div", { class: "cols" }, trilho, centro, props));
  if (visao === "classe" || !c) paginaDaClasse(centro, c);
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
  const sv = h("div", { class: "sv" }, [["nuvem", "Nuvem"], ["tabela", "Tabela"]].map(([k, t]) => h("button", { class: modoVoc === k ? "on" : "", onclick: () => { modoVoc = k; paginaDaClasse(centro, c); } }, t)));
  centro.style.setProperty("--c", cor);
  trocar(centro, h("div", { class: "cab", style: `--c:${cor}` }, h("div", { class: "ponto" }, c.classe), h("div", {}, h("h2", {}, nomeClasse(c.classe)), h("div", { class: "cf" }, h("span", {}, `${c.segmentos} ${resultado.unidade || "trechos"}`), h("span", {}, num(c.percentual, 0) + "%"))), h("div", { class: "mola" }), sv),
    h("div", { style: `--c:${cor}` }, palavras),
    h("div", { class: "tit" }, h("span", {}, "Trechos")), trechos);
}

async function contexto(forma) {
  const r = await api(`${base()}/trechos?palavra=${encodeURIComponent(forma)}`);
  const centro = corpo.querySelector(".pn.centro");
  const marca = new Set(r.formas);
  trocar(centro, h("div", { class: "cab", style: `--c:${corClasse(classe)}` }, h("div", { class: "ponto" }, "“"), h("div", {}, h("h2", {}, forma), h("div", { class: "cf" }, h("span", {}, `${r.trechos.length} trechos`))), h("div", { class: "mola" }), h("button", { class: "btn c", onclick: () => ir("resultados") }, ic("seta"), "Voltar")),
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
    if (qual === "afc") caixa.append(h("button", { class: "chave foco" + (foco ? " on" : ""), role: "switch", "aria-checked": String(foco),
      onclick: e => { foco = !foco; e.currentTarget.classList.toggle("on", foco); e.currentTarget.setAttribute("aria-checked", String(foco)); aplicaFoco(); } }, h("i"), "Foco na classe"));
  }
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
    const id = lista[0]?.id || (await enviar("projetos", { nome: "Meu corpus" })).id;
    projeto = await api("projeto/" + id);
    const e = await api(base() + "/estado");
    if (e.estado === "calculando") { passo = "grupos"; desenharBarra(); return rodar(); }
    await ir(projeto.tem_resultado ? "resultados" : "textos");
  } catch (e) {
    trocar(corpo, h("div", { class: "vazio" }, e.message));
  }
})();

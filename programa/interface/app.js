"use strict";
const CHAVE = new URLSearchParams(location.hash.slice(1)).get("chave") || sessionStorage.getItem("chave") || "";
sessionStorage.setItem("chave", CHAVE);
history.replaceState(null, "", "/");

const topo = document.getElementById("topo"), tela = document.getElementById("tela");
let projeto = null, resultado = null, vista = "inicio", secao = "resumo", desfazer = [], salvo = "", vez = 0;
const CORES = ["#c62828", "#2e7d32", "#1d4ed8", "#7b1fa2", "#616161", "#b45309", "#00838f", "#ad1457", "#4e342e", "#33691e"];
const opcoes = {
  dendrograma: { orientacao: "horizontal", palavras: 20, proporcional: false, cinza: false },
  similitude: { formas: 60, indice: "cooc", halo: true, circulos: false, valores: false, limiar: 0, cinza: false, retirar: "", classe: "0", origem: "" },
  nuvem: { formas: 100, retirar: "", classe: "0" },
  afc: { formas: 80, cinza: false, variaveis: false, suplementares: false, eixos: "1x2" },
  afc_variavel: { variavel: "", formas: 80, cinza: false },
};

// ---------- utilidades (todo texto entra como texto, nunca como HTML)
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
// junta filhos aceitando listas e vazios (o append do navegador não aceita)
const juntar = (el, ...filhos) => el.append(...filhos.flat(Infinity).filter(f => f !== null && f !== undefined && f !== false));
const trocar = (el, ...filhos) => { el.replaceChildren(); juntar(el, ...filhos); };
const num = (x, c = 1) => x === null || x === undefined ? "–"
  : (Math.abs(x) < 0.5 / 10 ** c ? 0 : Number(x)).toLocaleString("pt-BR", { minimumFractionDigits: c, maximumFractionDigits: c });   // sem "-0,00"
const nomeClasse = k => projeto.nomes_das_classes[k] || `Classe ${k}`;

let relogioAviso;
function avisar(texto) {
  const a = document.getElementById("aviso");
  a.textContent = texto; a.hidden = false;
  clearTimeout(relogioAviso); relogioAviso = setTimeout(() => a.hidden = true, 6000);
}

async function api(caminho, opc = {}) {
  let r;
  try {
    r = await fetch("/api/" + caminho, { ...opc, headers: { "X-Chave": CHAVE } });
  } catch {
    throw new Error("o programa não está respondendo. Feche esta janela e abra de novo.");
  }
  if (opc.binario && r.ok) return r.blob();
  const d = await r.json();
  if (!r.ok) throw new Error(d.erro || "algo deu errado");
  return d;
}
const enviar = (caminho, dados) => api(caminho, { method: "POST", body: JSON.stringify(dados || {}) });
const base = () => "projeto/" + projeto.id;
const tentar = f => async (...a) => { try { await f(...a); } catch (e) { avisar(e.message); } };

async function mudar(dados, guardar = true) {
  if (guardar) desfazer.push({ ajustes: structuredClone(projeto.ajustes), nomes_das_classes: { ...projeto.nomes_das_classes }, cores_das_classes: { ...projeto.cores_das_classes }, nome: projeto.nome, tipo: projeto.tipo });
  projeto = await enviar(base(), dados);
  salvo = "salvo às " + new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  cabecalho();
}
const ajustar = (chave, valor) => {
  const a = { ...projeto.ajustes };
  const vazio = valor === undefined || valor === "" || (Array.isArray(valor) && !valor.length)
    || (valor && typeof valor === "object" && !Array.isArray(valor) && !Object.keys(valor).length);
  if (vazio) delete a[chave]; else a[chave] = valor;
  return mudar({ ajustes: a });
};

function baixar(blob, nome) {
  const a = h("a", { href: URL.createObjectURL(blob), download: nome });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  avisar(`“${nome}” foi para a sua pasta de downloads`);
}

// ---------- cabeçalho
const ACEITOS = ".txt,.md,.docx,.odt,.pdf,.csv,.tsv,.xlsx";

const GLOSSARIO = [
  ["Trecho", "Pedaço de texto (cerca de três linhas) que o programa classifica. Nos artigos: segmento de texto (ST)."],
  ["Classe", "Grupo de trechos com vocabulário parecido (método de Reinert, ou CHD). O nome é você quem dá, depois de ler os trechos."],
  ["Qui² (χ²)", "Quanto a palavra está ligada à classe. Quanto maior, mais característica. A partir de 3,84 costuma-se considerar significativa (p < 0,05)."],
  ["Dendrograma", "Desenho em árvore que mostra como as classes foram se separando. Classes no mesmo ramo se parecem mais."],
  ["Mapa fatorial (AFC)", "Plano em que classes e palavras próximas tendem a andar juntas."],
  ["Similitude", "Rede das palavras que aparecem nos mesmos trechos. As cores e halos marcam comunidades."],
  ["Prototípica", "Cruza a frequência e a ordem de evocação das palavras (Vergès), usada em representações sociais."],
  ["Especificidades", "Palavras que um grupo (por exemplo, uma etapa) usa mais ou menos que o esperado."],
];

// siglas das classes gramaticais, por extenso
const GRAMATICA = { nom: "substantivo", ver: "verbo", adj: "adjetivo", adv: "advérbio", ver_sup: "verbo (suplementar)",
  nom_sup: "substantivo (suplementar)", adj_sup: "adjetivo (suplementar)", adv_sup: "advérbio (suplementar)",
  adj_num: "numeral", pre: "preposição", con: "conjunção", aux: "verbo auxiliar", art_def: "artigo definido", art_ind: "artigo indefinido",
  pro_ind: "pronome indefinido", pro_per: "pronome pessoal", pro_dem: "pronome demonstrativo",
  pro_pos: "pronome possessivo", pro_rel: "pronome relativo", pro_int: "pronome interrogativo", ono: "onomatopeia",
  num: "número", nr: "não reconhecida", sw: "palavra instrumental" };

// janela simples; devolve o <dialog> já aberto
function janela(titulo, ...corpo) {
  const d = h("dialog", { "aria-label": titulo }, h("h2", {}, titulo), corpo);
  d.addEventListener("close", () => d.remove()); document.body.append(d); d.showModal();
  const t = d.querySelector("h2"); t.tabIndex = -1; t.focus(); d.scrollTop = 0;
  return d;
}

function ajuda() {
  const d = janela("Ajuda", h("dl", {}, GLOSSARIO.map(([t, x]) => [h("dt", {}, h("b", {}, t)), h("dd", {}, x)])),
    h("h3", {}, "Sobre o LexWorlds"),
    h("p", {}, "© 2026 Gerlan Silva da Silva. Concepção e desenvolvimento: Gerlan Silva da Silva, com assistência de inteligência artificial."),
    h("p", {}, "Inspirado no IRaMuTeQ, de Pierre Ratinaud. O LexWorlds é um programa independente, sem vínculo com o autor do IRaMuTeQ."),
    h("p", {}, "Léxico do português derivado do MorphoBr (licença Apache 2.0)."),
    h("p", { class: "sec pequeno" }, "Software livre sob a GNU GPL, versão 3, sem nenhuma garantia. O texto da licença está no arquivo LICENSE, junto do código-fonte."),
    h("button", { onclick: () => d.close() }, "Fechar"));
}

function cabecalho() {
  trocar(topo, h("button", { class: "marca", onclick: tentar(inicio) },
    h("img", { src: "/logo.svg", alt: "", width: 32, height: 32 }), "Lex", h("span", {}, "Worlds")),
    h("button", { class: "ajuda", onclick: ajuda }, "Ajuda"));
  if (!projeto) return;
  juntar(topo,
    h("input", { type: "text", class: "nome-projeto", "aria-label": "Nome do projeto", value: projeto.nome,
      onchange: tentar(e => mudar({ nome: e.target.value })) }),
    h("span", { class: "pequeno sec" }, salvo || "salva sozinho"),
    h("div", { class: "etapas" },
      [["arquivos", "1 · Textos"], ["conferir", "2 · Conferir"], ["resultado", "3 · Resultados"]].map(([v, t]) =>
        h("button", { class: "etapa", "aria-current": vista === v ? "step" : null,
          disabled: (v === "conferir" && !projeto.arquivos.length) || (v === "resultado" && !projeto.tem_resultado),
          onclick: tentar(() => ir(v)) }, t))),
    h("button", { disabled: !desfazer.length, onclick: tentar(async () => {
      const antes = desfazer.pop(); await mudar(antes, false); await ir(vista);
    }) }, "Desfazer"),
    h("button", { onclick: tentar(inicio) }, "Projetos"));
}

// depois de redesenhar, devolve o foco do teclado ao mesmo controle
const rotuloDe = e => e?.getAttribute("aria-label") || e?.textContent || "";
function focar(tag, rotulo, onde = document) {
  [...onde.querySelectorAll(tag)].find(e => rotuloDe(e) === rotulo)?.focus();
}
async function ir(v) {
  const antes = document.activeElement, tag = antes?.tagName, rotulo = rotuloDe(antes);
  const mesma = vista === v;
  vista = v; vez++; cabecalho(); if (!mesma) window.scrollTo(0, 0);
  await ({ arquivos: telaArquivos, conferir: telaConferir, resultado: telaResultado, calculando: telaCalculando })[v]();
  if (tag === "BUTTON" && rotulo) focar("button", rotulo);
}

// ---------- início
// desenhos pequenos de cada análise, para reconhecer de relance
const DESENHOS = {
  classes: "M6 10h10v14M6 38h10V24M16 24h12M28 24v-10h14M28 24v12h14",
  afc: "M8 40V8M8 40h34 M17 18h.1M22 24h.1M15 27h.1M33 14h.1M36 20h.1M28 31h.1M34 34h.1",
  rede: "M24 24L11 12M24 24l14-10M24 24L12 36M24 24l13 13M11 12h.1M38 14h.1M12 36h.1M37 37h.1M24 24h.1",
  nuvem: "M10 18h18M32 18h6M8 26h8M20 26h20M14 34h14M32 34h4M18 10h12",
  grupos: "M10 40V24M18 40V14M30 40V30M38 40V20M6 40h36",
  quadrantes: "M8 8h32v32H8zM24 8v32M8 24h32M13 16h6M29 16h5M13 32h5",
  tabela: "M8 10h32v28H8zM8 19h32M8 28h32M21 10v28",
};
function desenho(nome) {
  const ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), c = document.createElementNS(ns, "path");
  for (const [k, v] of Object.entries({ viewBox: "0 0 48 48", width: 40, height: 40, "aria-hidden": "true" })) s.setAttribute(k, v);
  c.setAttribute("d", DESENHOS[nome]); s.append(c);
  return s;
}
const ANALISES = [
  ["Textos", [
    ["classes", "Classes e dendrograma", "Agrupa os trechos por assunto (método de Reinert) e mostra as palavras e os trechos típicos de cada classe."],
    ["afc", "Mapa fatorial", "Coloca classes e palavras num plano para ver o que se aproxima e o que se opõe."],
    ["rede", "Similitude", "Rede das palavras que aparecem juntas, com comunidades e halos."],
    ["nuvem", "Frequências e nuvem", "As palavras mais usadas, com acesso aos trechos onde aparecem."],
    ["grupos", "Especificidades", "O que cada grupo (etapa, escola, perfil) fala mais ou menos que os outros."]]],
  ["Questionários e evocações", [
    ["quadrantes", "Análise prototípica", "Núcleo e periferias das palavras evocadas, pela frequência e pela ordem."],
    ["tabela", "Frequências e cruzamentos", "Tabelas das respostas, qui-quadrado e V de Cramér."]]],
];

async function inicio() {
  projeto = null; resultado = null; vista = "inicio"; desfazer = []; salvo = ""; vez++;
  cabecalho();
  const lista = await api("projetos");
  const criar = async () => abrir((await enviar("projetos", { nome: "Novo projeto" })).id);
  const comArquivos = async arquivos => {
    if (!arquivos.length) return;
    const nome = arquivos[0].name.replace(/\.[^.]+$/, "");
    await abrir((await enviar("projetos", { nome })).id);
    await receber(arquivos);
  };
  const entrada = h("input", { type: "file", multiple: true, hidden: true, accept: ACEITOS,
    onchange: tentar(e => comArquivos([...e.target.files])) });
  const area = h("div", { class: "soltar",
    ondragover: e => { e.preventDefault(); area.classList.add("sobre"); },
    ondragleave: () => area.classList.remove("sobre"),
    ondrop: tentar(async e => { e.preventDefault(); area.classList.remove("sobre"); await comArquivos([...e.dataTransfer.files]); }) },
    h("h2", {}, "Arraste seus textos ou planilhas"),
    h("p", { class: "sec pequeno" }, "DOCX, ODT, PDF, TXT, XLSX ou CSV. Não precisa formatar."),
    h("button", { class: "principal", onclick: () => entrada.click() }, "Escolher arquivos"), entrada);
  const projetos = h("section", { "aria-label": "Seus projetos" }, h("h2", {}, "Seus projetos"),
    lista.length ? h("ul", { class: "lista" }, lista.map(p => h("li", {},
      h("button", { class: "texto", onclick: tentar(() => abrir(p.id)) }, p.nome),
      h("span", { class: "sec pequeno" }, `${p.arquivos} arquivo(s) · ${new Date(p.salvo * 1000).toLocaleDateString("pt-BR")}`))))
      : h("p", { class: "sec" }, "Ainda não há projetos."));
  trocar(tela, h("div", { class: "inicio" },
    h("div", { class: "abertura" },
      h("div", {},
        h("h1", {}, "Do texto aos mundos de palavras"),
        h("p", { class: "sec chamada" }, "Análise de entrevistas, respostas abertas, documentos e questionários, em português. Tudo fica neste computador, e os arquivos originais não são alterados."),
        h("div", { class: "linha" }, h("button", { onclick: tentar(criar) }, "Começar um projeto vazio"),
          h("button", { class: "texto", onclick: tentar(async () => abrir((await enviar("exemplo")).id)) }, "Ver um exemplo pronto"))),
      area),
    lista.length ? projetos : null,
    h("ol", { class: "passos" }, [["Traga o material", "Solte os arquivos como estão."],
      ["Confira", "O programa mostra o que reconheceu e o que decidiu; você ajusta."],
      ["Interprete", "Leia os trechos, nomeie as classes e exporte figuras e tabelas."]].map(([t, x]) =>
      h("li", {}, h("b", {}, t), h("span", { class: "sec" }, x)))),
    ANALISES.map(([grupo, itens]) => h("section", {}, h("h2", {}, grupo),
      h("div", { class: "analises" }, itens.map(([d, t, x]) => h("div", {}, desenho(d), h("h3", {}, t), h("p", { class: "sec pequeno" }, x)))))),
    lista.length ? null : projetos));
}

const PADRAO = structuredClone(opcoes);
async function abrir(id) {
  projeto = await api("projeto/" + id); resultado = null; desfazer = []; salvo = ""; secao = "resumo";
  // as opções das figuras ficam guardadas no projeto, e a exportação usa as mesmas
  for (const k of Object.keys(opcoes)) Object.assign(opcoes[k], PADRAO[k], projeto.opcoes?.[k] || {});
  const e = await api(base() + "/estado");
  await ir(e.estado === "calculando" ? "calculando" : projeto.tem_resultado ? "resultado" : "arquivos");
}

// ---------- 1. arquivos
async function receber(arquivos) {
  const erros = [];
  for (const [i, f] of [...arquivos].entries()) {
    avisar(`Lendo ${i + 1} de ${arquivos.length}: ${f.name}`);
    try { projeto = await api(`${base()}/arquivo?nome=${encodeURIComponent(f.name)}`, { method: "POST", body: f }); }
    catch (e) { erros.push(e.message); }
  }
  document.getElementById("aviso").hidden = true;
  await ir("arquivos");
  if (erros.length) juntar(tela.firstChild, h("div", { class: "erro", role: "alert" }, erros.map(e => h("p", {}, e))));
}

async function telaArquivos() {
  const entrada = h("input", { type: "file", multiple: true, hidden: true, accept: ACEITOS,
    onchange: tentar(e => receber(e.target.files)) });
  const area = h("div", { class: "soltar",
    ondragover: e => { e.preventDefault(); area.classList.add("sobre"); },
    ondragleave: () => area.classList.remove("sobre"),
    ondrop: tentar(async e => { e.preventDefault(); area.classList.remove("sobre"); await receber(e.dataTransfer.files); }) },
    h("h2", {}, "Arraste os arquivos para cá"),
    h("p", { class: "sec" }, "DOCX, ODT, TXT, XLSX, CSV ou PDF com texto, ou um corpus já marcado com ****. Não precisa formatar nada."),
    h("button", { class: "principal", onclick: () => entrada.click() }, "Escolher arquivos"), entrada);
  const colado = h("textarea", { rows: 5, style: "width:100%", "aria-label": "Texto colado" });
  trocar(tela, h("div", { class: "centro" },
    h("h1", {}, "Textos"), area,
    h("details", { class: "cartao" }, h("summary", {}, "Ou cole um texto"), colado,
      h("button", { onclick: tentar(async () => {
        if (!colado.value.trim()) return avisar("Cole um texto primeiro");
        await receber([new File([colado.value], "texto colado.txt")]);
      }) }, "Adicionar texto")),
    projeto.arquivos.length ? h("div", { class: "cartao" },
      h("ul", { class: "lista" }, projeto.arquivos.map(a => h("li", {}, h("span", {}, a.nome),
        h("button", { class: "texto", "aria-label": "Retirar " + a.nome, onclick: tentar(async () => {
          projeto = await api(`${base()}/arquivo?nome=${encodeURIComponent(a.nome)}`, { method: "DELETE" });
          await ir("arquivos");
        }) }, "retirar do projeto")))),
      h("div", { class: "linha entre" },
        h("label", { class: "linha" }, "Estes arquivos são",
          h("select", { value: projeto.tipo, onchange: tentar(e => mudar({ tipo: e.target.value, ajustes: {} })) },
            h("option", { value: "textos", selected: projeto.tipo === "textos" }, "textos (entrevistas, respostas, documentos)"),
            h("option", { value: "questionario", selected: projeto.tipo === "questionario" }, "questionário ou palavras evocadas"))),
        h("button", { class: "principal", onclick: tentar(() => ir("conferir")) }, "Conferir"))) : null));
}

// ---------- 2. conferir
function decisoes(lista) {
  const titulos = { perguntar: "Preciso que você decida", conferir: "Decidi, mas vale conferir", decidido: "Decidido" };
  return Object.entries(titulos).map(([nivel, titulo]) => {
    const grupos = new Map();
    for (const d of lista.filter(d => d.nivel === nivel)) {
      const k = d.decisao + "|" + d.motivo;
      if (!grupos.has(k)) grupos.set(k, { ...d, assuntos: [] });
      grupos.get(k).assuntos.push(d.assunto);
    }
    if (!grupos.size) return null;
    const itens = [...grupos.values()].map(d => h("p", {},
      h("b", {}, d.assuntos.length > 2 ? `${d.assuntos.length} arquivos` : d.assuntos.join(", ")), ": ", d.decisao,
      d.motivo ? h("span", { class: "sec" }, ` (${d.motivo})`) : null));
    const caixa = h("div", { class: "nivel-" + nivel }, itens);
    return nivel === "decidido" ? h("details", { class: "cartao" }, h("summary", {}, `${titulo} (${grupos.size})`), caixa)
      : h("div", { class: "cartao" }, h("h2", {}, titulo), caixa);
  });
}

const campoNumero = (rotulo, chave, padrao, min, max) => h("label", {}, rotulo,
  h("input", { type: "number", min, max, value: projeto.ajustes[chave] ?? padrao, onchange: tentar(async e => {
    const v = Math.min(max, Math.max(min, Math.round(Number(e.target.value) || padrao)));
    e.target.value = v; await ajustar(chave, v === padrao ? undefined : v);
  }) }));
const listaTexto = v => v.split(",").map(x => x.trim()).filter(Boolean);

// seções que se abrem; continuam abertas quando a tela é redesenhada
const abertas = new Set();
function dobra(titulo, ...conteudo) {
  const d = h("details", { class: "cartao", open: abertas.has(titulo) }, h("summary", {}, titulo), conteudo);
  d.addEventListener("toggle", () => d.open ? abertas.add(titulo) : abertas.delete(titulo));
  return d;
}
function marcas(titulo, itens, marcadas, aoMudar) {
  const escolhidas = new Set(marcadas);
  return h("fieldset", {}, h("legend", {}, titulo), itens.map(([v, t]) => h("label", { class: "marca-caixa" },
    h("input", { type: "checkbox", checked: escolhidas.has(v), "aria-label": `${titulo}: ${t}`, onchange: tentar(async e => {
      e.target.checked ? escolhidas.add(v) : escolhidas.delete(v);
      await aoMudar(itens.map(i => i[0]).filter(i => escolhidas.has(i)));
    }) }), t)));
}
const escolhaAj = (rotulo, chave, itens, padrao, depois) => h("label", {}, rotulo,
  h("select", { "aria-label": rotulo, onchange: tentar(async e => {
    await ajustar(chave, e.target.value === padrao ? undefined : e.target.value);
    if (depois) await depois();
  }) }, itens.map(([v, t]) => h("option", { value: v, selected: (projeto.ajustes[chave] ?? padrao) === v }, t))));
// um ajuste que é um mapa (por arquivo, por variável): grava uma entrada, apagando as que voltam ao padrão
function noMapa(chave, item, valor) {
  const m = { ...(projeto.ajustes[chave] || {}) };
  if (valor === undefined || valor === "" || (Array.isArray(valor) && !valor.length)) delete m[item]; else m[item] = valor;
  return ajustar(chave, m);
}
const GRAMATICAIS = ["nom", "ver", "adj", "adv", "nr", "num", "ver_sup", "nom_sup", "adj_sup", "adv_sup", "adj_num", "pre",
  "con", "aux", "art_def", "art_ind", "pro_ind", "pro_per", "pro_dem", "pro_pos", "pro_rel", "pro_int", "ono", "sw"];
const ATIVAS_PADRAO = ["adj", "adv", "ver", "nom", "nr"];

function opcoesDaAnalise(p) {
  const aj = projeto.ajustes;
  const campos = h("div", { class: "opcoes" });
  const desenhar = () => trocar(campos,
    escolhaAj("O que classificar", "classificacao", [["segmentos", "trechos (padrão)"], ["textos", "textos inteiros (respostas curtas)"]], "segmentos", desenhar),
    campoNumero("Palavras por trecho", "tamanho_segmento", 40, 10, 200),
    campoNumero("Divisões no máximo", "divisoes", 9, 1, 20),
    campoNumero("Trechos mínimos por classe (0 = automático)", "minimo_por_classe", 0, 0, 1000),
    campoNumero("Máximo de palavras ativas", "maximo_ativas", 20000, 100, 100000),
    campoNumero("Frequência mínima nas especificidades", "frequencia_minima_especificidades", 10, 1, 10000),
    h("label", { class: "marca-caixa" }, h("input", { type: "checkbox", checked: projeto.ajustes.lematizar !== false,
      onchange: tentar(e => ajustar("lematizar", e.target.checked ? undefined : false)) }), "Juntar flexões (aluno, alunos → aluno)"));
  desenhar();
  const gram = h("div", { class: "opcoes" }, GRAMATICAIS.map(g => {
    const padrao = ATIVAS_PADRAO.includes(g) ? 1 : 2, atual = aj.classes_gramaticais?.[g] ?? padrao;
    return h("label", {}, GRAMATICA[g] || g, h("select", { "aria-label": "Uso de " + (GRAMATICA[g] || g),
      onchange: tentar(e => noMapa("classes_gramaticais", g, Number(e.target.value) === padrao ? undefined : Number(e.target.value))) },
      [[1, "ativa (entra na classificação)"], [2, "suplementar (só descreve)"], [0, "fora"]].map(([v, t]) => h("option", { value: v, selected: atual === v }, t))));
  }));
  const lemas = Object.entries(aj.lemas || {});
  return [dobra("Opções da análise (o padrão serve para a maioria)", campos),
    p.variaveis.length ? dobra("Quais variáveis comparar (especificidades)",
      h("p", { class: "pequeno sec" }, "Nenhuma marcada: o programa escolhe as que formam grupos."),
      marcas("Variáveis", p.variaveis.map(v => [v, v]), aj.especificidades || [], l => ajustar("especificidades", l))) : null,
    dobra("Quais classes de palavras entram", gram),
    lemas.length ? dobra(`Correções do dicionário (${lemas.length})`, h("ul", { class: "lista" }, lemas.map(([f, v]) => h("li", {},
      h("span", {}, `${f} → ${v.lema || f}${v.classe ? " (" + (GRAMATICA[v.classe] || v.classe) + ")" : ""}`),
      h("button", { class: "texto", "aria-label": "Desfazer correção de " + f, onclick: tentar(async () => { await noMapa("lemas", f, undefined); await ir("conferir"); }) }, "desfazer"))))) : null];
}

function opcoesDeRecorte(p, refazer) {
  const aj = projeto.ajustes, sub = aj.subcorpus || {};
  const gravar = (variaveis, tematicas) => {
    const novo = {};
    if (Object.keys(variaveis).length) novo.variaveis = variaveis;
    if (tematicas.length) novo.tematicas = tematicas;
    return ajustar("subcorpus", novo);
  };
  const vars = Object.entries(p.valores).filter(([, v]) => v.length > 1 && v.length <= 60);
  const depois = async f => { await f; await ir("conferir"); };
  const partes = [
    vars.map(([nome, valores]) => marcas(nome, valores.map(v => [v, v]), sub.variaveis?.[nome] || [], l => {
      const m = { ...(sub.variaveis || {}) };
      if (l.length) m[nome] = l; else delete m[nome];
      return depois(gravar(m, sub.tematicas || []));
    })),
    p.tematicas.length ? marcas("Temáticas", p.tematicas.map(t => [t, t.replace(/^-\*/, "")]), sub.tematicas || [],
      l => depois(gravar(sub.variaveis || {}, l))) : null];
  const nomes = Object.keys(p.valores);
  const antigo = novo => Object.entries(aj.renomear_variaveis || {}).find(([, n]) => n === novo)?.[0] || novo;
  return [
    vars.length || p.tematicas.length ? dobra("Analisar só uma parte do material",
      h("p", { class: "pequeno sec" }, "Marque o que deve ficar. Nada marcado numa lista: ela não restringe."), partes) : null,
    nomes.length ? dobra("Renomear variáveis", h("div", { class: "opcoes" }, nomes.map(n => h("label", {}, antigo(n),
      h("input", { type: "text", "aria-label": "Novo nome de " + antigo(n), value: n === antigo(n) ? "" : n, placeholder: n,
        onchange: refazer(e => renomear(antigo(n), n, e.target.value.trim())) }))))) : null];
}

// o recorte e a escolha de variáveis usam o nome; ao renomear, acompanham o nome novo
function renomear(original, atual, escrito) {
  const novo = escrito || original, a = structuredClone(projeto.ajustes);
  a.renomear_variaveis = { ...a.renomear_variaveis, [original]: escrito };
  if (!escrito) delete a.renomear_variaveis[original];
  if (!Object.keys(a.renomear_variaveis).length) delete a.renomear_variaveis;
  const sub = a.subcorpus?.variaveis;
  if (sub?.[atual]) { sub[novo] = sub[atual]; if (novo !== atual) delete sub[atual]; }
  if (a.especificidades) a.especificidades = a.especificidades.map(v => v === atual ? novo : v);
  return mudar({ ajustes: a });
}

function opcoesDeLeitura(p, refazer) {
  const aj = projeto.ajustes;
  const porArquivo = (chave, d) => aj[chave]?.[d.nome] !== false;
  const caixa = (chave, d, rotulo) => h("label", { class: "marca-caixa" }, h("input", { type: "checkbox", checked: porArquivo(chave, d),
    "aria-label": `${rotulo} em ${d.nome}`, onchange: refazer(e => noMapa(chave, d.nome, e.target.checked ? undefined : false)) }), rotulo);
  return dobra("Como ler cada arquivo",
    h("label", { class: "marca-caixa" }, h("input", { type: "checkbox", checked: aj.variaveis_do_nome !== false,
      onchange: refazer(e => ajustar("variaveis_do_nome", e.target.checked ? undefined : false)) }), "Criar variáveis a partir dos nomes dos arquivos"),
    p.documentos.map(d => h("div", { class: "opcoes" }, h("b", { class: "pequeno" }, d.nome),
      [".txt", ".md", ".docx", ".odt", ".pdf"].includes(d.tipo) ? [caixa("separar_falantes", d, "separar as falas por pessoa"),
        caixa("remover_anotacoes", d, "retirar anotações de transcrição")] : null,
      [".txt", ".md", ".csv", ".tsv"].includes(d.tipo) ? h("label", {}, "Codificação", h("select", { "aria-label": "Codificação de " + d.nome,
        onchange: refazer(e => noMapa("codificacao", d.nome, e.target.value)) },
        [["", "automática"], ["utf-8", "UTF-8"], ["cp1252", "Windows (cp1252)"], ["mac_roman", "Mac antigo"], ["utf-16", "UTF-16"]]
          .map(([v, t]) => h("option", { value: v, selected: (aj.codificacao?.[d.nome] || "") === v }, t)))) : null)));
}

function avisoDeSelecao() {
  const t = projeto.ajustes.trechos;
  return t ? h("div", { class: "cartao" }, h("b", {}, `Este projeto analisa só ${t.length} trechos: ${projeto.ajustes.origem_dos_trechos || "selecionados"}.`), " ",
    h("button", { class: "texto", onclick: tentar(async () => {
      const a = { ...projeto.ajustes };
      for (const k of ["trechos", "origem_dos_trechos", "assinatura_dos_trechos"]) delete a[k];
      await mudar({ ajustes: a }); await ir("conferir");
    }) }, "Usar o material inteiro")) : null;
}

function opcoesDoQuestionario(p, refazer) {
  const aj = projeto.ajustes, filtro = aj.filtro || {};
  const juntas = Object.entries(aj.juntar_palavras || {}).reduce((m, [de, para]) => ((m[para] ||= []).push(de), m), {});
  const area = h("textarea", { rows: 4, style: "width:100%", "aria-label": "Palavras que contam como uma só",
    placeholder: "professor = professora, docente", onchange: tentar(e => {
      const m = {};
      for (const linha of e.target.value.split("\n")) {
        const [para, de] = linha.split("=");
        if (de !== undefined && para.trim()) for (const d of listaTexto(de)) m[d.toLowerCase()] = para.trim().toLowerCase();
      }
      return ajustar("juntar_palavras", m);
    }) });
  area.value = Object.entries(juntas).map(([para, de]) => `${para} = ${de.join(", ")}`).join("\n");
  const decimal = (rotulo, chave) => h("label", {}, rotulo, h("input", { type: "number", step: "0.1", min: 0, "aria-label": rotulo,
    value: aj[chave] ?? "", placeholder: "média", onchange: tentar(e => ajustar(chave, e.target.value === "" ? undefined : Number(e.target.value))) }));
  return [
    dobra("Palavras evocadas", h("p", { class: "pequeno sec" }, "Uma linha por grupo: a palavra que fica, sinal de igual, e as variantes que contam como ela."),
      area, h("div", { class: "opcoes" }, decimal("Corte de frequência", "limite_frequencia"), decimal("Corte de ordem média", "limite_ordem"))),
    dobra("Perguntas de múltipla escolha", h("p", { class: "pequeno sec" }, "Marque as colunas que são a mesma pergunta. Nenhuma marcada: o programa procura colunas numeradas."),
      marcas("Colunas", p.colunas.map(c => [c, c]), aj.multiplas || [], l => ajustar("multiplas", l))),
    Object.keys(p.valores).length ? dobra("Analisar só uma parte das linhas",
      Object.entries(p.valores).map(([nome, valores]) => marcas(nome, valores.map(v => [v, v]), filtro[nome] || [], l => noMapa("filtro", nome, l)))) : null];
}

async function telaConferir() {
  const minha = vez;
  if (!tela.querySelector("[data-conferir]"))   // ao redesenhar, mantém a tela anterior (e a posição) enquanto lê
    trocar(tela, h("div", { class: "centro" }, h("div", { class: "girando" }), h("p", { class: "sec" }, "Lendo os arquivos…")));
  const p = await api(base() + "/previa");
  if (minha !== vez) return;
  const refazer = f => tentar(async e => { await f(e); await ir("conferir"); });
  const analisar = h("button", { class: "principal", disabled: !p.total, onclick: tentar(async () => {
    await enviar(base() + "/analisar"); await ir("calculando");
  }) }, "Está certo, analisar");
  const corpo = h("div", { class: "centro", "data-conferir": true }, h("h1", {}, "Conferir o que foi reconhecido"), avisoDeSelecao());
  if (p.tipo === "textos") {
    juntar(corpo, h("p", {}, `${p.total} texto(s), cerca de ${p.palavras.toLocaleString("pt-BR")} palavras.`),
      h("div", {}, p.variaveis.map(v => h("span", { class: "chip" }, "variável: " + v))), decisoes(p.decisoes));
    const op = h("div", { class: "opcoes" });
    for (const pl of p.planilhas) {
      const atual = (projeto.ajustes.coluna_texto || {})[pl.nome] || "";
      juntar(op, h("label", {}, `Coluna com o texto em ${pl.nome}`, h("select", { onchange: refazer(e => {
        const m = { ...(projeto.ajustes.coluna_texto || {}) };
        if (e.target.value) m[pl.nome] = e.target.value; else delete m[pl.nome];
        return ajustar("coluna_texto", Object.keys(m).length ? m : undefined);
      }) }, h("option", { value: "" }, "escolha automática"), pl.colunas.map(c => h("option", { value: c, selected: c === atual }, c)))));
    }
    if (p.falantes.length) {
      const fora = new Set((projeto.ajustes.falantes_fora || []).map(x => x.toLowerCase()));
      const dentro = new Set((projeto.ajustes.falantes_dentro || []).map(x => x.toLowerCase()));
      juntar(op, h("label", {}, "Quem fica de fora, além do automático (separe por vírgulas)",
        h("input", { type: "text", size: 30, value: [...fora].join(", "), onchange: refazer(e => ajustar("falantes_fora", listaTexto(e.target.value))) })),
        h("label", {}, "Quem deve entrar mesmo sendo entrevistador",
          h("input", { type: "text", size: 30, value: [...dentro].join(", "), onchange: refazer(e => ajustar("falantes_dentro", listaTexto(e.target.value))) })),
        h("p", { class: "pequeno sec" }, "Falantes encontrados: " + p.falantes.join(", ")));
    }
    if (op.children.length) juntar(corpo, op);
    juntar(corpo, opcoesDeRecorte(p, refazer), opcoesDeLeitura(p, refazer), opcoesDaAnalise(p),
      h("h2", {}, "Como os textos ficaram"),
      h("p", { class: "pequeno sec" }, "Confira se há nomes de participantes antes de publicar qualquer trecho."),
      p.textos.map(t => h("div", { class: "trecho" }, h("b", { class: "pequeno" }, t.origem), " ",
        Object.entries(t.variaveis).map(([k, v]) => h("span", { class: "chip" }, `${k}: ${v}`)), h("p", {}, t.inicio + (t.inicio.length >= 400 ? "…" : "")))));
  } else {
    const [cab = [], ...linhas] = p.linhas;
    juntar(corpo, h("p", {}, `${p.total} linha(s). Mostrando as primeiras.`), decisoes(p.decisoes),
      h("div", { class: "rolagem" }, h("table", {}, h("thead", {}, h("tr", {}, cab.map(c => h("th", {}, c)))),
        h("tbody", {}, linhas.map(l => h("tr", {}, cab.map((_, i) => h("td", {}, l[i] || ""))))))),
      h("p", { class: "sec pequeno" }, "O programa reconhece sozinho quais colunas são palavras evocadas e quais são variáveis. Para mudar, escreva os nomes abaixo, separados por vírgulas."),
      h("div", { class: "opcoes" }, [["Colunas de palavras evocadas", "colunas_evocacao"], ["Colunas de ordem", "colunas_ordem"],
        ["Colunas de variáveis", "colunas_variaveis"]].map(([r, k]) =>
        h("label", {}, r, h("input", { type: "text", size: 28, value: (projeto.ajustes[k] || []).join(", "),
          onchange: tentar(e => ajustar(k, listaTexto(e.target.value))) }))),
        campoNumero("Frequência mínima das evocações", "frequencia_minima", 2, 1, 1000)),
      opcoesDoQuestionario(p, refazer));
  }
  juntar(corpo, h("div", { class: "linha entre" }, h("button", { onclick: tentar(() => ir("arquivos")) }, "Voltar aos arquivos"), analisar));
  trocar(tela, corpo);
}

async function telaCalculando() {
  const minha = vez, passo = h("p", { class: "sec" }, "começando");
  trocar(tela, h("div", { class: "centro", style: "text-align:center" }, h("h1", {}, "Analisando"), h("div", { class: "girando" }), passo,
    h("button", { onclick: tentar(async () => { await enviar(base() + "/cancelar"); await ir("conferir"); }) }, "Cancelar")));
  while (minha === vez) {
    const e = await api(base() + "/estado");
    if (minha !== vez) return;
    if (e.estado === "pronto") { projeto = await api(base()); resultado = null; secao = "resumo"; return ir("resultado"); }
    if (e.estado !== "calculando") {
      trocar(tela, h("div", { class: "centro" }, h("h1", {}, "Não foi possível analisar"),
        h("p", { class: "erro", role: "alert" }, e.erro || "o cálculo parou"),
        h("p", {}, "Os seus arquivos continuam no projeto. Confira o que foi reconhecido ou mude as opções."),
        h("button", { class: "principal", onclick: tentar(() => ir("conferir")) }, "Voltar")));
      return;
    }
    passo.textContent = e.passo;
    await new Promise(r => setTimeout(r, 600));
  }
}

// ---------- 3. resultados
async function telaResultado() {
  const minha = vez;
  resultado = resultado || await api(base() + "/resultado");
  if (minha !== vez) return;
  const temClasses = !!resultado.classes;
  const itens = resultado.tipo === "textos" ? [
    ["resumo", "Resumo"], ["classes", "Classes", temClasses],
    ["especificidades", "Especificidades", !!resultado.variaveis_comparaveis?.length], ["dendrograma", "Dendrograma", temClasses],
    ["afc", "Mapa fatorial (AFC)", temClasses && resultado.classes.length > 2], ["similitude", "Similitude", !!resultado.corpus],
    ["nuvem", "Nuvem de palavras", !!resultado.corpus], ["palavras", "Palavras", !!resultado.corpus],
    ["decisoes", "O que foi decidido"]]
    : [["resumo", "Resumo"], ["prototipica", "Análise prototípica", !!resultado.prototipica],
      ["similitude", "Similitude", !!resultado.redes?.length],
      ["tabelas", "Frequências e cruzamentos", !!Object.keys(resultado.tabelas || {}).length], ["decisoes", "O que foi decidido"]];
  if (!itens.some(i => i[0] === secao && i[2] !== false)) secao = "resumo";
  const area = h("section", {});
  const nav = h("nav", { class: "lateral", "aria-label": "Resultados" },
    itens.map(([k, t, ok]) => h("button", { "aria-current": k === secao ? "page" : null, disabled: ok === false,
      title: ok === false ? "Não disponível para estes dados; veja “O que foi decidido”" : null,
      onclick: tentar(() => { secao = k; return ir("resultado"); }) }, t)),
    h("button", { class: "principal", onclick: () => {
      const d = janela("Antes de exportar",
        h("p", {}, "O arquivo leva trechos dos textos. Confira se há nomes de pessoas, escolas ou lugares antes de compartilhar."),
        h("div", { class: "linha entre" }, h("button", { onclick: () => d.close() }, "Cancelar"),
          h("button", { class: "principal", onclick: tentar(async () => {
            d.close();
            baixar(await api(base() + "/exportar", { binario: true }), "resultados.zip");
          }) }, "Exportar")));
    } }, "Exportar tudo"));
  trocar(tela, projeto.desatualizado ? h("p", { class: "erro" }, "Você mudou arquivos ou opções. Estes resultados são os anteriores. ",
    h("button", { onclick: tentar(async () => { await enviar(base() + "/analisar"); await ir("calculando"); }) }, "Recalcular")) : "",
    h("div", { class: "colunas" }, nav, area));
  await SECOES[secao](area);
}

const tabela = (cabecalhos, linhas) => h("div", { class: "rolagem" }, h("table", {},
  h("thead", {}, h("tr", {}, cabecalhos.map(([t, n]) => h("th", { class: n ? "num" : null }, t)))),
  h("tbody", {}, linhas.map(l => h("tr", {}, l.map((v, i) => h("td", { class: cabecalhos[i][1] ? "num" : null }, v)))))));

async function separar(dados) {
  const r = await enviar(base() + "/subprojeto", dados);
  document.querySelectorAll("dialog").forEach(d => d.close());
  await abrir(r.id);
  await ir("conferir");
  avisar("Projeto novo criado; o anterior continua como estava.");
}

function verPalavra(forma) {
  return h("button", { class: "palavra", title: "Ver nos trechos", onclick: tentar(async () => {
    const r = await api(`${base()}/trechos?palavra=${encodeURIComponent(forma)}`);
    const d = h("dialog", { "aria-label": "Trechos com " + forma },
      h("div", { class: "linha entre" }, h("h2", {}, `“${forma}”: ${r.total} trecho(s)`), h("button", { onclick: () => d.close() }, "Fechar")),
      r.total > r.trechos.length ? h("p", { class: "sec pequeno" }, `Mostrando os primeiros ${r.trechos.length}.`) : null,
      r.formas.length > 1 ? h("p", { class: "sec pequeno" }, "Inclui: " + r.formas.join(", ")) : null,
      r.por_classe.length ? h("details", { class: "cartao" }, h("summary", {}, "Em cada classe (qui²)"),
        tabela([["Classe"], [`Com a palavra`, 1], [`Total`, 1], ["qui²", 1], ["p", 1]], r.por_classe.map(c => [nomeClasse(c.classe), c.com_a_palavra,
          c.unidades, num(c.qui2, 2), c.p === null ? "–" : c.p < 0.001 ? "< 0,001" : num(c.p, 3)]))) : null,
      r.total ? h("button", { onclick: tentar(() => separar({ palavra: forma })) }, "Analisar só estes trechos, num projeto novo") : null,
      r.trechos.map(t => h("div", { class: "trecho" }, h("b", { class: "pequeno" }, `${t.origem}${t.classe ? " · " + nomeClasse(t.classe) : ""}`),
        h("p", {}, t.texto.split(" ").map(p => [r.formas.includes(p) ? h("mark", {}, p) : p, " "])))));
    d.addEventListener("close", () => d.remove()); document.body.append(d); d.showModal();
  }) }, forma);
}

async function figura(area, qual, controles, nota) {
  const caixa = h("div", { class: "figura ajustar" }), info = h("p", { class: "sec pequeno" });
  let svg = "", pedido = 0;
  let primeira = true;
  const desenhar = tentar(async () => {
    const meu = ++pedido;
    if (!primeira) await mudar({ opcoes: { ...projeto.opcoes, [qual]: { ...opcoes[qual] } } }, false);
    primeira = false;
    trocar(caixa, h("div", { class: "girando" }));
    const o = opcoes[qual], q = new URLSearchParams({ qual });
    for (const [k, v] of Object.entries(o)) q.set(k, typeof v === "boolean" ? +v : v);
    let r;
    try { r = await api(`${base()}/grafico?${q}`); }
    catch (e) { if (meu === pedido) { svg = ""; info.textContent = ""; trocar(caixa, h("p", { class: "erro" }, e.message)); } return; }
    if (meu !== pedido) return;
    svg = r.svg;
    trocar(caixa, document.importNode(new DOMParser().parseFromString(svg, "image/svg+xml").documentElement, true));
    info.textContent = (nota ? nota(r.info) : "")
      + (r.info.nao_achadas?.length ? ` Não achei para retirar: ${r.info.nao_achadas.join(", ")}.` : "");
  });
  const salvar = tipo => tentar(async () => {
    if (!svg) return;
    if (tipo === "svg") return baixar(new Blob([svg], { type: "image/svg+xml" }), qual + ".svg");
    const img = new Image();
    img.src = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
    await img.decode();
    const c = h("canvas", { width: img.width * 3, height: img.height * 3 });
    c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
    URL.revokeObjectURL(img.src);
    c.toBlob(b => baixar(b, qual + ".png"));
  });
  const ops = controles(opcoes[qual], desenhar);
  juntar(area, ops.length ? h("div", { class: "opcoes" }, ops) : null, info, caixa,
    h("div", { class: "linha" },
      h("button", { onclick: salvar("png") }, "Salvar imagem (PNG, alta resolução)"),
      h("button", { onclick: salvar("svg") }, "Salvar vetorial (SVG)"),
      h("button", { class: "texto", onclick: () => caixa.classList.toggle("ajustar") }, "Alternar tamanho real / ajustado")));
  await desenhar();
}

const caixaOp = (o, k, rotulo, redesenhar) => h("label", { class: "marca-caixa" },
  h("input", { type: "checkbox", checked: o[k], onchange: e => { o[k] = e.target.checked; redesenhar(); } }), rotulo);
const numOp = (o, k, rotulo, min, max, redesenhar) => h("label", {}, rotulo,
  h("input", { type: "number", min, max, value: o[k], onchange: e => { o[k] = Math.min(max, Math.max(min, Number(e.target.value) || min)); e.target.value = o[k]; redesenhar(); } }));
const textoOp = (o, k, rotulo, redesenhar) => h("label", {}, rotulo,
  h("input", { type: "text", size: 30, value: o[k], onchange: e => { o[k] = e.target.value; redesenhar(); } }));
const escolhaOp = (o, k, rotulo, itens, redesenhar) => h("label", {}, rotulo,
  h("select", { onchange: e => { o[k] = e.target.value; redesenhar(); } }, itens.map(([v, t]) => h("option", { value: v, selected: o[k] === v }, t))));

const escolhaDeClasse = (o, d) => {
  if (!resultado.classes) { o.classe = "0"; return null; }
  if (!resultado.classes.some(c => String(c.classe) === o.classe)) o.classe = "0";
  return escolhaOp(o, "classe", "Trechos", [["0", "todos"], ...resultado.classes.map(c => [String(c.classe), "só " + nomeClasse(c.classe)])], d);
};

function corrigir(f) {
  const escolhidas = new Set(f.formas);
  const lema = h("input", { type: "text", "aria-label": "Palavra certa", value: f.forma });
  const classe = h("select", { "aria-label": "Classe gramatical certa" }, GRAMATICAIS.map(g => h("option", { value: g, selected: g === f.classe_gramatical.trim() }, GRAMATICA[g] || g)));
  const d = janela(`Corrigir “${f.forma}”`,
    h("p", { class: "sec" }, "Vale para este projeto. Depois de corrigir, recalcule."),
    f.formas.length > 1 ? h("fieldset", {}, h("legend", {}, "Quais formas corrigir"), f.formas.map(x => h("label", { class: "marca-caixa" },
      h("input", { type: "checkbox", checked: true, onchange: e => e.target.checked ? escolhidas.add(x) : escolhidas.delete(x) }), x))) : null,
    h("div", { class: "opcoes" }, h("label", {}, "Palavra certa", lema), h("label", {}, "Classe gramatical", classe)),
    h("div", { class: "linha entre" }, h("button", { onclick: () => d.close() }, "Cancelar"),
      h("button", { class: "principal", onclick: tentar(async () => {
        const m = { ...(projeto.ajustes.lemas || {}) };
        for (const x of escolhidas) m[x] = { lema: lema.value.trim() || x, classe: classe.value };
        await ajustar("lemas", m);
        d.close(); projeto = await api(base()); await ir("resultado");
      }) }, "Guardar correção")));
}

const SECOES = {
  resumo(area) {
    const r = resultado;
    juntar(area, h("h1", {}, "Resumo"));
    if (r.corpus) juntar(area, h("div", { class: "indicadores" },
      [["textos", r.corpus.textos], ["trechos", r.corpus.segmentos], ["palavras no total", r.corpus.ocorrencias],
        ["palavras diferentes", r.corpus.formas], ["aparecem uma só vez", r.corpus.hapax],
        [`${r.unidade || "trechos"} classificados`, r.aproveitamento === undefined ? "–" : num(r.aproveitamento, 0) + "%"]].map(([t, v]) =>
        h("div", {}, h("b", {}, typeof v === "number" ? v.toLocaleString("pt-BR") : v), t))));
    if (r.classes) juntar(area, h("h2", {}, `${r.classes.length} classes de assunto`),
      r.classes.map(c => h("div", { class: "cartao" }, h("b", {}, `${nomeClasse(c.classe)} · ${num(c.percentual)}%`),
        h("p", {}, c.palavras.slice(0, 10).map(p => [verPalavra(p.forma), " "])))),
      h("p", { class: "sec" }, "Os nomes das classes são seus: em “Classes”, leia os trechos e dê um nome a cada uma."));
    if (r.prototipica) juntar(area, h("p", {}, `Análise prototípica: ${r.prototipica.respondentes} respondentes.`));
    juntar(area, decisoes(r.decisoes.filter(d => d.nivel !== "decidido")));
  },
  classes(area) {
    let atual = SECOES.classeAtual || 1;
    const corpo = h("div", {});
    const abas = h("div", { class: "abas" });
    const mostrar = k => {
      atual = SECOES.classeAtual = k;
      const c = resultado.classes.find(x => x.classe === k) || resultado.classes[0];
      const naAba = abas.contains(document.activeElement);
      trocar(abas, ...resultado.classes.map(x => h("button", { "aria-current": x.classe === c.classe ? "true" : null,
        onclick: () => mostrar(x.classe) }, nomeClasse(x.classe))));
      if (naAba) abas.querySelector('[aria-current="true"]')?.focus();
      trocar(corpo, 
        h("div", { class: "linha" }, h("span", {}, "Nome desta classe"),
          h("input", { type: "text", "aria-label": "Nome desta classe", size: 32, value: projeto.nomes_das_classes[c.classe] || "", placeholder: `Classe ${c.classe}`,
            onchange: tentar(async e => {
              const n = { ...projeto.nomes_das_classes };
              if (e.target.value.trim()) n[c.classe] = e.target.value.trim(); else delete n[c.classe];
              await mudar({ nomes_das_classes: n });
              const f = document.activeElement, t = f?.tagName, r = rotuloDe(f);   // para onde o Tab levou
              mostrar(c.classe); if (t === "INPUT" || t === "BUTTON") focar(t, r, corpo);
            }) }),
          h("label", { class: "linha" }, "Cor ", h("input", { type: "color", "aria-label": "Cor desta classe", value: projeto.cores_das_classes?.[c.classe] || CORES[(c.classe - 1) % CORES.length],
            onchange: tentar(async e => mudar({ cores_das_classes: { ...projeto.cores_das_classes, [c.classe]: e.target.value } })) })),
          h("span", { class: "sec" }, `${c.segmentos} ${resultado.unidade} · ${num(c.percentual)}% dos classificados`)),
        h("button", { onclick: tentar(() => separar({ classe: c.classe })) }, "Analisar só esta classe, num projeto novo"),
        h("div", {}, c.variaveis.map(v => h("span", { class: "chip" }, `${num(v.percentual, 0)}% dos trechos de ${v.nome.replace("_", ": ")} estão nesta classe`))),
        h("h2", {}, "Trechos que mais representam a classe"),
        h("p", { class: "sec pequeno" }, "Como o programa os preparou: sem pontuação nem maiúsculas."),
        c.trechos.slice(0, 5).map(t => h("div", { class: "trecho" }, h("b", { class: "pequeno" }, t.origem), h("p", {}, t.texto))),
        h("h2", {}, "Palavras características"),
        h("p", { class: "sec pequeno" }, "Quanto maior o qui², mais a palavra é própria desta classe. Clique para ver os trechos."),
        tabela([["Palavra"], ["Trechos nesta classe", 1], ["Trechos no total", 1], ["% deles nesta classe", 1], ["qui²", 1]],
          c.palavras.map(p => [verPalavra(p.forma), p.na_classe, p.no_total, num(p.percentual), num(p.qui2, 2)])),
        c.ausentes?.length ? h("details", { class: "cartao" }, h("summary", {}, `Palavras que aparecem menos que o esperado nesta classe (${c.ausentes.length})`),
          tabela([["Palavra"], ["Trechos nesta classe", 1], ["Trechos no total", 1], ["qui²", 1]],
            c.ausentes.map(p => [verPalavra(p.forma), p.na_classe, p.no_total, num(p.qui2, 2)]))) : null);
    };
    juntar(area, h("h1", {}, "Classes"), abas, corpo);
    mostrar(atual);
  },
  dendrograma(area) {
    juntar(area, h("h1", {}, "Dendrograma"), h("p", { class: "sec" }, "Mostra como o conjunto foi se dividindo. Os nomes das classes vêm da tela “Classes”."));
    return figura(area, "dendrograma", (o, d) => {
      const quantas = numOp(o, "palavras", "Palavras por classe (em pé)", 5, 40, d);
      const tamanho = caixaOp(o, "proporcional", "Tamanho conforme o qui² (em pé)", d);
      const sincronizar = () => [quantas, tamanho].forEach(l => l.querySelector("input").disabled = o.orientacao !== "vertical");
      sincronizar();
      return [escolhaOp(o, "orientacao", "Formato", [["horizontal", "deitado, com percentuais"], ["vertical", "em pé, com palavras"]],
        () => { sincronizar(); d(); }), quantas, tamanho, caixaOp(o, "cinza", "Tons de cinza", d)];
    });
  },
  similitude(area) {
    const planilha = resultado.tipo === "questionario";
    juntar(area, h("h1", {}, "Similitude"), h("p", { class: "sec" }, planilha
      ? "Palavras evocadas, ou respostas, que vêm das mesmas pessoas ficam ligadas. Cada cor é uma comunidade."
      : "Palavras que aparecem nos mesmos trechos ficam ligadas. Cada cor é uma comunidade."));
    if (planilha && !resultado.redes.includes(opcoes.similitude.origem)) opcoes.similitude.origem = resultado.redes[0];
    return figura(area, "similitude", (o, d) => [
      planilha ? escolhaOp(o, "origem", "Rede de", resultado.redes.map(r => [r, r === "evocacoes" ? "palavras evocadas" : "respostas"]), d)
        : escolhaDeClasse(o, d),
      numOp(o, "formas", "Quantas palavras", 5, 200, d),
      escolhaOp(o, "indice", "Força da ligação", [["cooc", "vezes juntas (coocorrência)"], ["jaccard", "Jaccard"]], d),
      textoOp(o, "retirar", "Retirar palavras (vírgulas)", d),
      numOp(o, "limiar", "Esconder ligações até", 0, 100000, d),
      caixaOp(o, "halo", "Halos", d), caixaOp(o, "circulos", "Círculos", d), caixaOp(o, "valores", "Valores nas ligações", d), caixaOp(o, "cinza", "Tons de cinza", d)],
      i => `${i.formas} de ${i.disponiveis} ${planilha ? "itens" : "palavras"} · ${i.comunidades} comunidade(s).`
        + (i.quase_sempre.length ? ` Aparecem em quase todos os trechos e escondem os grupos: ${i.quase_sempre.join(", ")}. Você pode retirá-las.` : "")
        + (i.empates ? " Há empates: não interprete uma ligação isolada." : ""));
  },
  nuvem(area) {
    juntar(area, h("h1", {}, "Nuvem de palavras"));
    return figura(area, "nuvem", (o, d) => [escolhaDeClasse(o, d), numOp(o, "formas", "Quantas palavras", 10, 600, d), textoOp(o, "retirar", "Retirar palavras (vírgulas)", d)],
      i => i.desenhadas < i.pedidas ? `${i.pedidas - i.desenhadas} palavras não couberam.` : "");
  },
  afc(area) {
    juntar(area, h("h1", {}, "Mapa fatorial"), h("p", { class: "sec" }, "Classes e palavras próximas no mapa tendem a andar juntas. O lado (esquerda ou direita) de um eixo não tem significado próprio."));
    const fatores = resultado.classes.length - 1;
    if (!opcoes.afc.eixos.split("x").every(e => Number(e) <= fatores)) opcoes.afc.eixos = "1x2";
    return figura(area, "afc", (o, d) => [numOp(o, "formas", "Palavras que mais pesam", 10, 300, d),
      escolhaOp(o, "eixos", "Fatores", [["1x2", "1 e 2"], ["1x3", "1 e 3"], ["2x3", "2 e 3"]].filter(([v]) => v.split("x").every(e => Number(e) <= fatores)), d),
      caixaOp(o, "variaveis", "Mostrar variáveis (negrito)", d), caixaOp(o, "suplementares", "Mostrar palavras suplementares (itálico)", d),
      caixaOp(o, "cinza", "Tons de cinza", d)],
      i => `Os dois fatores explicam ${num(i.inercia)}% da inércia. Em cinza, palavras que não são características de nenhuma classe.` + (i.omitidas ? ` ${i.omitidas} palavras viraram pontos para não se sobrepor (passe o mouse).` : ""));
  },
  palavras(area) {
    const busca = h("input", { type: "text", "aria-label": "Procurar palavra", placeholder: "Procurar palavra" }), corpo = h("div", {});
    const mostrar = () => {
      const t = busca.value.trim().toLowerCase(), achadas = resultado.formas.filter(f => f.forma.includes(t));
      trocar(corpo, h("p", { class: "sec pequeno" }, `${achadas.length} palavras` + (achadas.length > 500 ? "; mostrando 500. A lista inteira está em “Exportar tudo”." : "")),
        tabela([["Palavra"], ["Frequência", 1], ["Classe gramatical"], ["Formas que junta"], ["Uso"], [""]], achadas.slice(0, 500).map(f => [
          verPalavra(f.forma), f.freq, GRAMATICA[f.classe_gramatical.trim()] || f.classe_gramatical,
          f.formas.length > 6 ? f.formas.slice(0, 6).join(", ") + "…" : f.formas.join(", "),
          f.tipo === 1 ? "ativa" : f.tipo === 2 ? "suplementar" : "fora",
          h("button", { class: "texto", "aria-label": "Corrigir " + f.forma, onclick: () => corrigir(f) }, "corrigir")])));
    };
    busca.addEventListener("input", mostrar);
    juntar(area, h("h1", {}, "Palavras"), busca, corpo); mostrar();
  },
  prototipica(area) {
    const p = resultado.prototipica;
    const nomes = { nucleo: "Zona do núcleo", primeira: "Primeira periferia", contraste: "Elementos contrastados", segunda: "Segunda periferia" };
    juntar(area, h("h1", {}, "Análise prototípica"),
      h("p", { class: "sec" }, `Frequência alta: ${num(p.limite_frequencia, 2)} ou mais. Evocada cedo: ordem média até ${num(p.limite_ordem, 2)}.`),
      h("div", { style: "display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px" },
        Object.entries(nomes).map(([k, t]) => h("div", { class: "cartao" }, h("h2", {}, t),
          tabela([["Palavra"], ["Freq.", 1], ["Ordem", 1]], p.quadrantes[k].map(([w, f, o]) => [w, f, num(o, 2)]))))));
  },
  async especificidades(area) {
    const variaveis = resultado.variaveis_comparaveis;
    let variavel = variaveis[0], grupo = 0, dados;
    const corpo = h("div", {}), controles = h("div", { class: "opcoes" });
    const mostrar = () => {
      const linhas = dados.linhas.filter(l => l.escores[grupo] !== null).sort((a, b) => b.escores[grupo] - a.escores[grupo]);
      const parte = (titulo, lista) => [h("h2", {}, titulo), lista.length
        ? tabela([["Palavra"], ["Ocorrências no grupo", 1], ["Por mil", 1], ["Escore", 1]],
          lista.map(l => [verPalavra(l.forma), l.efetivos[grupo], num(l.por_mil[grupo]), num(l.escores[grupo], 2)]))
        : h("p", { class: "sec" }, "Nenhuma palavra se destaca.")];
      trocar(corpo, parte("Usadas mais que o esperado", linhas.filter(l => l.escores[grupo] >= 1.3)),
        parte("Usadas menos que o esperado", linhas.filter(l => l.escores[grupo] <= -1.3).reverse()));
    };
    const carregar = tentar(async () => {
      dados = await api(`${base()}/especificidades?variavel=${encodeURIComponent(variavel)}`);
      grupo = 0;
      trocar(controles, h("label", {}, "Comparar por", h("select", { onchange: e => { variavel = e.target.value; carregar(); } },
        variaveis.map(v => h("option", { value: v, selected: v === variavel }, v)))),
        h("label", {}, "Grupo", h("select", { onchange: e => { grupo = Number(e.target.value); mostrar(); } },
          dados.modalidades.map((m, i) => h("option", { value: i }, m)))));
      mostrar();
    });
    juntar(area, h("h1", {}, "Especificidades"), h("p", { class: "sec" },
      "Escore hipergeométrico, em escala logarítmica: a partir de 1,3 (ou −1,3), p fica abaixo de 0,05. Entram palavras com a frequência mínima definida na análise."),
      controles, corpo);
    await carregar();
    const mapas = variaveis.filter(v => (resultado.valores[v]?.length || 0) >= 3 && resultado.valores[v].length <= 30);
    if (!mapas.length) return;
    if (!mapas.includes(opcoes.afc_variavel.variavel)) opcoes.afc_variavel.variavel = mapas[0];
    juntar(area, h("h2", {}, "Mapa fatorial dos grupos"), h("p", { class: "sec pequeno" }, "Coloca os grupos e as palavras no mesmo plano; a cor da palavra é a do grupo que mais a usa."));
    await figura(area, "afc_variavel", (o, d) => [escolhaOp(o, "variavel", "Variável do mapa", mapas.map(v => [v, v]), d),
      numOp(o, "formas", "Palavras que mais pesam", 10, 300, d), caixaOp(o, "cinza", "Tons de cinza", d)],
      i => `Os dois fatores explicam ${num(i.inercia)}% da inércia.` + (i.omitidas ? ` ${i.omitidas} palavras viraram pontos.` : ""));
  },
  tabelas(area) {
    // na tela, poucas casas; a planilha exportada guarda o número completo
    const curto = (coluna, v) => {
      const x = Number(v.replace(",", "."));
      if (v === "" || /^(variavel|resposta|pergunta)/.test(coluna) || Number.isNaN(x)) return v;
      if (coluna === "p") return x < 0.001 ? "< 0,001" : num(x, 3);
      return /^(percentual|qui2|v_de)/.test(coluna) ? num(x, coluna.startsWith("percentual") ? 1 : 2) : v;
    };
    const titulos = { frequencias: "Frequências", cruzamentos_resumo: "Cruzamentos (qui², p e V de Cramér)",
      frequencias_multiplas: "Perguntas de múltipla escolha" };
    const nomes = { variavel: "Variável", resposta: "Resposta", n: "n", percentual: "%", variavel_a: "Variável A", variavel_b: "Variável B",
      pergunta: "Pergunta", percentual_das_marcacoes: "% das marcações", percentual_de_quem_respondeu: "% de quem respondeu",
      qui2: "qui²", gl: "graus de liberdade", p: "p", v_de_cramer: "V de Cramér", celulas_esperado_menor_5: "células com esperado < 5", celulas: "células" };
    juntar(area, h("h1", {}, "Frequências e cruzamentos"), Object.entries(resultado.tabelas).map(([k, [cab, ...linhas]]) =>
      [h("h2", {}, titulos[k]), tabela(cab.map(c => [nomes[c] || c, !/^(variavel|resposta|pergunta)/.test(c)]),
        linhas.map(l => l.map((v, i) => curto(cab[i], v))))]));
  },
  decisoes(area) {
    juntar(area, h("h1", {}, "O que foi decidido"), h("p", { class: "sec" }, "Estas escolhas podem ser mudadas na etapa “Conferir” ou, para o dicionário, em “Palavras” (depois, recalcule)."), decisoes(resultado.decisoes));
  },
};

inicio().catch(e => avisar(e.message));

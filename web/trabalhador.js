// Roda o motor Python (Pyodide) fora da tela, para a interface continuar respondendo.
importScripts("pyodide/pyodide.js");

const pronto = (async () => {
  const py = await loadPyodide({ indexURL: "pyodide/" });
  await py.loadPackage("numpy");
  const lista = await (await fetch("arquivos.json")).json();
  for (const [origem, destino] of lista) {
    const dir = destino.slice(0, destino.lastIndexOf("/"));
    py.FS.mkdirTree(dir);
    py.FS.writeFile(destino, new Uint8Array(await (await fetch(origem)).arrayBuffer()));
  }
  py.FS.mkdirTree("/projetos");
  let guardado = true;
  try {
    py.FS.mount(py.FS.filesystems.IDBFS, {}, "/projetos");
    await new Promise((ok, no) => py.FS.syncfs(true, (e) => (e ? no(e) : ok())));
  } catch (e) { guardado = false; }
  py.runPython("import sys; sys.path.insert(0, \"/app/programa\"); import ponte");
  return { py, guardado };
})();

const gravar = (py) => new Promise((ok) => py.FS.syncfs(false, () => ok()));

self.onmessage = async (ev) => {
  const { id, metodo, caminho, corpo } = ev.data;
  try {
    const { py, guardado } = await pronto;
    const ponte = py.pyimport("ponte");
    const r = ponte.chamar(metodo, caminho, corpo ? new Uint8Array(corpo) : new Uint8Array(0));
    const [codigo, tipo, bytes] = r.toJs();
    r.destroy();
    const saida = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
    if (guardado && metodo !== "GET") await gravar(py);
    self.postMessage({ id, codigo, tipo, corpo: saida.buffer }, [saida.buffer]);
  } catch (e) {
    self.postMessage({ id, codigo: 500, tipo: "application/json",
      corpo: new TextEncoder().encode(JSON.stringify({ erro: "algo deu errado: " + e.message })).buffer });
  }
};
pronto.then(() => self.postMessage({ pronto: true }), (e) => self.postMessage({ falhou: String(e) }));

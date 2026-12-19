"""Servidor local do programa: só atende neste computador (127.0.0.1) e exige a chave da sessão.

Uso: python3 servidor.py [--dicionarios PASTA] [--projetos PASTA] [--porta N] [--sem-navegador]
"""
import argparse, csv, io, json, os, pickle, re, secrets, shutil, subprocess, sys, threading, time, webbrowser, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "motor"))

from entrada import Registro, decodificar, ler, ler_csv, ler_xlsx
from analisar import filtrar_textos, marcar_idioma
from estatisticas import (afc, especificidades, p_qui, partes_do_corpus, perfis,
                          qui_por_classe, tabela_lexical, tabelas_de_perfil)
from lexico import achar as achar_lexico
from graficos import dendrograma, grafo, nuvem, plano_fatorial
from preparo import preparar, recortar
from lexico import Lexico
from similitude import similitude, similitude_de_matriz
from relatorios import _csv, variaveis_comparaveis
from trabalho import VERSAO, assinatura_entrada

import numpy as np

CHAVE = secrets.token_urlsafe(24)
EXTENSOES = {".txt", ".md", ".docx", ".odt", ".pdf", ".csv", ".tsv", ".xlsx"}
LIMITE = 200 * 1024 * 1024
processos, trava = {}, threading.Lock()


class Falha(Exception):
    pass


def achar_dicionarios(pedida):
    candidatos = [pedida] if pedida else []
    candidatos += [AQUI / "dicionarios", AQUI.parent / "dicionarios", AQUI.parent / "app" / "dicionarios"]
    for c in candidatos:
        if c and achar_lexico(c):
            return str(Path(c).resolve())
    sys.exit("Não achei o léxico de português (lexico_pt.tsv.gz). Use --dicionarios PASTA.")


def nome_seguro(nome):
    nome = re.sub(r"[\x00-\x1f/\\:]", "_", Path(nome).name).strip(". ")
    if not nome:
        raise Falha("nome de arquivo inválido")
    return nome[:150]


def cfg_variaveis(c):
    """Variáveis que formam grupos (identificadores de entrevista ficam fora do mapa)."""
    return set(variaveis_comparaveis(c, Registro()))


class Programa:
    def __init__(self, projetos, dicionarios):
        self.base, self.dicionarios = Path(projetos), dicionarios
        self.base.mkdir(parents=True, exist_ok=True)

    def pasta(self, pid):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", pid or ""):
            raise Falha("projeto inválido")
        p = self.base / pid
        if not (p / "projeto.json").exists():
            raise Falha("projeto não encontrado")
        return p

    def cfg(self, p):
        try:
            return json.loads((p / "projeto.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise Falha("o arquivo do projeto está danificado")

    def gravar_cfg(self, p, cfg):
        cfg["salvo"] = time.time()
        tmp = p / "projeto.tmp"
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, p / "projeto.json")

    def listar(self):
        saida = []
        for p in self.base.iterdir():
            if (p / "projeto.json").exists():
                try:
                    c = self.cfg(p)
                except Falha:
                    continue
                saida.append({"id": p.name, "nome": c.get("nome", p.name), "salvo": c.get("salvo", 0),
                              "arquivos": len(list((p / "originais").glob("*")))})
        return sorted(saida, key=lambda x: -x["salvo"])

    def criar(self, nome):
        pid = time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)
        p = self.base / pid
        (p / "originais").mkdir(parents=True)
        self.gravar_cfg(p, {"nome": nome or "Projeto sem nome", "tipo": "textos", "ajustes": {},
                            "nomes_das_classes": {}, "cores_das_classes": {}, "opcoes": {}})
        return pid

    def desatualizado(self, p, cfg):
        """O resultado guardado ainda corresponde aos arquivos e ajustes de agora?"""
        try:
            feito = json.loads((p / "resultado" / "resumo.json").read_text(encoding="utf-8")).get("entrada")
        except (OSError, ValueError):
            return False
        return feito != assinatura_entrada(p, cfg)

    def ver(self, pid):
        p = self.pasta(pid)
        c = self.cfg(p)
        c["desatualizado"] = self.desatualizado(p, c)
        c.update(id=pid, arquivos=[{"nome": a.name, "bytes": a.stat().st_size}
                                   for a in sorted((p / "originais").iterdir())],
                 tem_resultado=(p / "resultado" / "resumo.json").exists())
        c.pop("dicionarios", None)      # projetos de versões anteriores guardavam este caminho
        return c

    def mudar(self, pid, dados):
        p = self.pasta(pid)
        c = self.cfg(p)
        for chave, tipo in (("nome", str), ("tipo", str), ("ajustes", dict), ("nomes_das_classes", dict), ("cores_das_classes", dict), ("opcoes", dict)):
            if chave in dados:
                if not isinstance(dados[chave], tipo):
                    raise Falha(f"valor inválido em {chave}")
                if chave == "tipo" and dados[chave] not in ("textos", "questionario"):
                    raise Falha("tipo de projeto desconhecido")
                c[chave] = dados[chave]
        self.gravar_cfg(p, c)
        return self.ver(pid)

    def receber(self, pid, nome, dados):
        p = self.pasta(pid)
        nome = nome_seguro(nome)
        if Path(nome).suffix.lower() not in EXTENSOES:
            raise Falha(f"“{nome}”: formato não aceito. Use DOCX, ODT, TXT, XLSX, CSV ou PDF.")
        destino, i = p / "originais" / nome, 2
        while destino.exists() and destino.read_bytes() != dados:
            destino = p / "originais" / f"{Path(nome).stem} ({i}){Path(nome).suffix}"
            i += 1
        destino.write_bytes(dados)
        if len(list((p / "originais").iterdir())) == 1:
            self._adivinhar_tipo(p, destino)
        return self.ver(pid)

    def _adivinhar_tipo(self, p, arquivo):
        """Planilha sem coluna de respostas longas é questionário ou lista de evocações."""
        if arquivo.suffix.lower() not in (".csv", ".tsv", ".xlsx"):
            return
        try:
            reg = Registro()
            linhas = (ler_xlsx(arquivo, reg) if arquivo.suffix.lower() == ".xlsx"
                      else ler_csv(decodificar(arquivo.read_bytes(), arquivo.name, reg, {})))
            dados = linhas[1:]
            media = [sum(len(l[i].split()) for l in dados if i < len(l)) / len(dados) for i in range(len(linhas[0]))]
        except Exception:
            return
        if max(media) < 3:
            c = self.cfg(p)
            c["tipo"] = "questionario"
            self.gravar_cfg(p, c)

    def retirar(self, pid, nome):
        alvo = self.pasta(pid) / "originais" / nome_seguro(nome)
        if alvo.exists():
            alvo.unlink()            # apaga a cópia do projeto, nunca o original da pessoa
        return self.ver(pid)

    def previa(self, pid):
        p = self.pasta(pid)
        c = self.cfg(p)
        if c["tipo"] == "questionario":
            a = next(iter(sorted((p / "originais").iterdir())), None)
            if not a:
                raise Falha("adicione um arquivo")
            reg = Registro()
            linhas = (ler_xlsx(a, reg) if a.suffix.lower() == ".xlsx"
                      else ler_csv(decodificar(a.read_bytes(), a.name, reg, c["ajustes"])))
            cab = linhas[0] if linhas else []
            valores = {}
            for i, nome in enumerate(cab):
                v = {l[i].strip() for l in linhas[1:] if i < len(l) and l[i].strip()}
                if nome.strip() and 1 < len(v) <= 40:
                    valores[nome.strip()] = sorted(v)
            return {"tipo": "questionario", "linhas": linhas[:21], "total": max(len(linhas) - 1, 0), "decisoes": reg.itens,
                    "valores": valores, "colunas": [x.strip() for x in cab if x.strip()]}
        textos, reg = ler([p / "originais"], c["ajustes"])
        # as opções de recorte são montadas antes do filtro, para dar para voltar atrás
        inteiros = filtrar_textos(textos, {"renomear_variaveis": c["ajustes"].get("renomear_variaveis")}, Registro())
        valores = {v: sorted({t.variaveis[v] for t in inteiros if v in t.variaveis})
                   for v in dict.fromkeys(v for t in inteiros for v in t.variaveis)}
        tematicas = sorted({t.tematica for t in inteiros if t.tematica})
        textos = filtrar_textos(inteiros, {"subcorpus": c["ajustes"].get("subcorpus")}, reg)
        if c["ajustes"].get("idioma"):
            textos = marcar_idioma(textos, c["ajustes"], reg)
        documentos = [{"nome": a.name, "tipo": a.suffix.lower()} for a in sorted((p / "originais").iterdir())]
        planilhas, falantes = [], []
        for a in sorted((p / "originais").iterdir()):
            if a.suffix.lower() in (".csv", ".tsv", ".xlsx"):
                try:
                    r = Registro()
                    l = (ler_xlsx(a, r) if a.suffix.lower() == ".xlsx"
                         else ler_csv(decodificar(a.read_bytes(), a.name, r, c["ajustes"])))
                    planilhas.append({"nome": a.name, "colunas": [x for x in l[0] if x.strip()]})
                except Exception:
                    pass              # o motivo já aparece nas decisões
        for d in reg.itens:
            if d["motivo"].startswith("falantes: "):
                falantes += [f for f in d["motivo"][10:].split(", ") if f not in falantes]
        idiomas = {}
        if c["ajustes"].get("detectar_idioma") is not False:
            from idioma import detectar
            for t in inteiros:
                k = detectar(t.conteudo[:4000])[0]
                idiomas[k] = idiomas.get(k, 0) + 1
        total_palavras = sum(len(t.conteudo.split()) for t in textos)
        if total_palavras > 150_000:
            reg("conferir", "tamanho", "corpus grande: a análise pode demorar vários minutos e usar muita memória",
                "nesta versão, corpora muito grandes podem não caber; feche outros programas")
        return {"planilhas": planilhas, "falantes": falantes, "valores": valores, "tematicas": tematicas,
                "documentos": documentos, "idiomas": idiomas,
                "tipo": "textos", "total": len(textos), "decisoes": reg.itens,
                "palavras": sum(len(t.conteudo.split()) for t in textos),
                "variaveis": sorted({v for t in textos for v in t.variaveis}),
                "textos": [{"origem": t.origem, "variaveis": t.variaveis, "inicio": t.conteudo[:400]}
                           for t in textos[:60]]}

    # ---------------- análise em segundo plano
    def analisar(self, pid):
        p = self.pasta(pid)
        if not any((p / "originais").iterdir()):
            raise Falha("adicione ao menos um arquivo")
        with trava:
            atual = processos.get(pid)
            if atual and atual.poll() is None:
                return {"estado": "calculando"}
            log = open(p / "andamento.log", "wb")
            comando = ([sys.executable, "--trabalho", str(p)] if getattr(sys, "frozen", False)
                       else [sys.executable, str(AQUI / "trabalho.py"), str(p)])
            # o léxico é o desta instalação: o caminho muda entre versões e entre computadores
            comando.append(str(self.dicionarios))
            processos[pid] = subprocess.Popen(comando, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8"))
            log.close()
        return {"estado": "calculando"}

    def estado(self, pid):
        p = self.pasta(pid)
        proc = processos.get(pid)
        texto = (p / "andamento.log").read_text("utf-8", "replace") if (p / "andamento.log").exists() else ""
        if proc and proc.poll() is None:
            passos = [l for l in texto.splitlines() if l.strip()]
            return {"estado": "calculando", "passo": passos[-1] if passos else "começando"}
        if proc and proc.returncode not in (0, None):
            erro = next((l[5:] for l in reversed(texto.splitlines()) if l.startswith("ERRO ")), "o cálculo foi interrompido")
            return {"estado": "falhou", "erro": erro}
        return {"estado": "pronto" if (p / "resultado" / "resumo.json").exists() else "sem resultado"}

    def cancelar(self, pid):
        proc = processos.pop(pid, None)
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait()
        return self.estado(pid)

    def resultado(self, pid):
        arq = self.pasta(pid) / "resultado" / "resumo.json"
        if not arq.exists():
            raise Falha("ainda não há resultado")
        return json.loads(arq.read_text(encoding="utf-8"))

    def objetos(self, pid):
        arq = self.pasta(pid) / "resultado" / "objetos.pickle"
        if not arq.exists():
            raise Falha("ainda não há resultado")
        resumo = json.loads((arq.parent / "resumo.json").read_text(encoding="utf-8"))
        if resumo.get("versao") != VERSAO:
            raise Falha("este resultado foi feito por uma versão anterior; clique em analisar para refazer")
        with open(arq, "rb") as f:          # gravado pelo próprio programa nesta pasta
            return pickle.load(f)

    @staticmethod
    def _retirar(c, texto):
        """Aceita a palavra como a pessoa escreveu (“alunos”) e acha o lema correspondente (“aluno”)."""
        achadas, nao = [], []
        for w in (x.strip().lower() for x in texto.split(",")):
            if not w:
                continue
            if w in c.lemas:
                achadas.append(w)
                continue
            lemas = [l for l, d in c.lemas.items() if w in d.get("formas", ())]
            achadas += lemas
            if not lemas:
                nao.append(w)
        return achadas, nao

    def _similitude(self, c, q):
        um = lambda k, padrao: q.get(k, [padrao])[0]
        retirar, nao = self._retirar(c, um("retirar", ""))
        s = similitude(c, max(5, min(int(um("formas", "60")), 200)), 3, um("indice", "cooc"), retirar,
                       float(um("limiar", "0").replace(",", ".") or 0))
        if len(s["formas"]) < 3:
            raise Falha("sobraram menos de 3 palavras")
        return s, nao

    def _similitude_planilha(self, redes, q):
        """Rede das palavras evocadas juntas ou das respostas escolhidas pelas mesmas pessoas."""
        um = lambda k, padrao: q.get(k, [padrao])[0]
        origem = um("origem", "")
        if origem not in redes:
            origem = next(iter(redes), None)
        if origem is None:
            raise Falha("não há dados para a rede")
        nomes, X = redes[origem]
        fora = {x.strip().lower() for x in um("retirar", "").split(",") if x.strip()}
        usar = [i for i, n in enumerate(nomes) if n.lower() not in fora]
        usar = sorted(usar, key=lambda i: -int(X[:, i].sum()))[:max(5, min(int(um("formas", "60")), 200))]
        if len(usar) < 3:
            raise Falha("sobraram menos de 3 itens")
        s = similitude_de_matriz([nomes[i] for i in usar], X[:, usar], um("indice", "cooc"),
                                 float(um("limiar", "0").replace(",", ".") or 0), len(nomes))
        nao = sorted(fora - {n.lower() for n in nomes})
        return s, nao

    def _da_classe(self, o, q):
        """O corpus inteiro ou só os trechos de uma classe (similitude e nuvem por classe)."""
        c, classe = o["corpus"], int(q.get("classe", ["0"])[0] or 0)
        if not classe:
            return c
        indices = [i for i, k in enumerate(o["classes"] or []) if k == classe]
        if not indices:
            raise Falha("não há essa classe")
        return recortar(c, indices)

    def grafico(self, pid, qual, q):
        o = self.objetos(pid)
        cfg = self.cfg(self.pasta(pid))
        um = lambda k, padrao: q.get(k, [padrao])[0]
        cinza = um("cinza", "0") == "1"
        nomes = cfg.get("nomes_das_classes", {})
        cores = {str(k): v for k, v in cfg.get("cores_das_classes", {}).items()
                 if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v)}     # só cor, nada que entre no SVG
        if qual == "similitude":
            if "redes" in o:
                s, nao = self._similitude_planilha(o["redes"], q)
            else:
                s, nao = self._similitude(self._da_classe(o, q), q)
            info = {"nao_achadas": nao, "formas": len(s["formas"]), "disponiveis": s["total_disponivel"], "empates": s["empates"],
                    "quase_sempre": s["quase_sempre_presentes"], "comunidades": len(set(s["comunidades"]))}
            return {"svg": grafo(s, halo=um("halo", "1") == "1", valores=um("valores", "0") == "1", cinza=cinza,
                        circulos=um("circulos", "0") == "1"),
                    "info": info}
        c, classes = o["corpus"], o["classes"]
        if qual == "nuvem":
            c = self._da_classe(o, q)
            palavras = sorted(((l, c.lemas[l]["freq"]) for l in c.ativas() or []), key=lambda x: -x[1])
            fora, nao = self._retirar(c, um("retirar", ""))
            palavras = [x for x in palavras if x[0] not in fora][:max(10, min(int(um("formas", "100")), 600))]
            if not palavras:
                raise Falha("não há palavras para desenhar")
            svg, n = nuvem(palavras)
            return {"svg": svg, "info": {"desenhadas": n, "pedidas": len(palavras), "nao_achadas": nao}}
        if qual == "afc_variavel":
            return self._afc_variavel(c, um("variavel", ""), max(10, min(int(um("formas", "80")), 300)), cinza, cfg)
        if not classes or max(classes) < 2:
            raise Falha("não há classes para desenhar")
        c, classes = o.get("unidades") or c, o.get("classes_unidades") or classes
        P = perfis(c, classes, o["ativas"])
        if qual == "dendrograma":
            pct = {s["classe"]: s["percentual"] for s in P}
            palavras = {s["classe"]: [l[4] for l in s["perfil"]["ativas"] if l[3] >= 3.84] for s in P}
            return {"svg": dendrograma(o["arvore"], pct, nomes, palavras, um("orientacao", "horizontal"),
                                       cinza=cinza, quantas=max(5, min(int(um("palavras", "20")), 60)),
                                       cores=cores, proporcional=um("proporcional", "0") == "1",
                                       pesos={s["classe"]: {l[4]: l[3] for l in s["perfil"]["ativas"]} for s in P}),
                    "info": {}}
        if qual == "afc":
            grupos, tabelas, _ = tabelas_de_perfil(c, classes, o["ativas"])
            T = tabelas["ativas"]
            usar = T.sum(axis=1) > 0
            # itens ilustrativos: não mudam o plano, só são posicionados nele
            sup, rotulos = [], []
            if um("variaveis", "0") == "1":
                for n, l in zip(grupos["variaveis"], tabelas["variaveis"]):
                    nome, _, valor = n.lstrip("*").partition("_")
                    if nome in cfg_variaveis(c):
                        sup.append(l)
                        rotulos.append((f"{nome}: {valor}", "variavel"))
            if um("suplementares", "0") == "1":
                ordem = np.argsort(-tabelas["suplementares"].sum(axis=1)) if grupos["suplementares"] else []
                for i in list(ordem)[:30]:
                    sup.append(tabelas["suplementares"][i])
                    rotulos.append((grupos["suplementares"][i], "suplementar"))
            sup = [(l, r) for l, r in zip(sup, rotulos) if l.sum() > 0]
            a = afc(T[usar], np.array([l for l, _ in sup]) if sup else None)
            eixos = tuple(int(x) - 1 for x in um("eixos", "1x2").split("x"))
            nd = len(a["autovalores"])
            if nd < 2:
                raise Falha("com duas classes há um fator só; não há plano para desenhar")
            if max(eixos) >= nd:
                raise Falha(f"com estas classes há {nd} fatores; escolha outro par")
            extras = [(r[0], a["suplementares"][k], r[1]) for k, (_, r) in enumerate(sup)]
            formas = [f for f, u in zip(grupos["ativas"], usar) if u]
            contrib = a["contrib_linhas"][:, list(eixos)].sum(axis=1)
            ordem = np.argsort(-contrib)[:max(10, min(int(um("formas", "80")), 300))]
            forte = {}
            for s in P:
                for l in s["perfil"]["ativas"]:
                    if l[3] >= 3.84 and l[3] > forte.get(l[4], (0, 1))[0]:
                        forte[l[4]] = (l[3], s["classe"])
            svg, omitidas = plano_fatorial(a["colunas"], a["linhas"][ordem], [formas[i] for i in ordem],
                                           [forte.get(formas[i], (0, 0))[1] for i in ordem], a["percentual"], nomes,
                                           cinza=cinza, cores=cores, extras=extras, eixos=eixos)
            return {"svg": svg, "info": {"omitidas": omitidas, "inercia": float(sum(a["percentual"][i] for i in eixos))}}
        raise Falha("gráfico desconhecido")

    def _afc_variavel(self, c, variavel, quantas, cinza, cfg):
        """AFC da tabela de formas × modalidades de uma variável (mapa dos grupos de uma variável)."""
        partes = partes_do_corpus(c, variavel)
        if len(partes) < 3:
            raise Falha("o mapa precisa de uma variável com pelo menos 3 grupos")
        if len(partes) > 30:
            raise Falha("há grupos demais nessa variável para um mapa legível")
        minimo = int(cfg.get("ajustes", {}).get("frequencia_minima_especificidades", 10))
        formas, T = tabela_lexical(c, partes, minimo, (1,))
        if len(formas) < 3 or (T.sum(axis=0) == 0).any():
            raise Falha("há poucas palavras frequentes para este mapa")
        a = afc(T)
        contrib = a["contrib_linhas"][:, :2].sum(axis=1)
        ordem = np.argsort(-contrib)[:quantas]
        esperado = np.outer(T.sum(axis=1), T.sum(axis=0)) / T.sum()
        grupo = np.argmax((T - esperado) / np.sqrt(esperado), axis=1)
        svg, omitidas = plano_fatorial(a["colunas"], a["linhas"][ordem], [formas[i] for i in ordem],
                                       [int(grupo[i]) + 1 for i in ordem], a["percentual"],
                                       {k + 1: n for k, n in enumerate(partes)}, cinza=cinza)
        return {"svg": svg, "info": {"omitidas": omitidas, "inercia": float(a["percentual"][:2].sum())}}

    def subprojeto(self, pid, dados):
        """Novo projeto só com os trechos de uma classe ou os que têm uma palavra."""
        p = self.pasta(pid)
        cfg = self.cfg(p)
        if self.desatualizado(p, cfg):
            raise Falha("recalcule este projeto antes de separar uma parte dele")
        o = self.objetos(pid)
        c = o["corpus"]
        if dados.get("classe"):
            k = int(dados["classe"])
            escolhidos = [i for i, x in enumerate(o["classes"] or []) if x == k]
            origem = "trechos da " + (cfg.get("nomes_das_classes", {}).get(str(k)) or f"classe {k}")
        elif dados.get("variavel"):
            v = str(dados["variavel"])
            valores = {str(x) for x in (dados.get("valores") or [])}
            def serve(t):
                x = c.textos[t].variaveis.get(v)
                if x is None:
                    return False
                if valores:
                    return str(x) in valores
                try:
                    return float(dados.get("de", "-inf")) <= float(str(x).replace(",", ".")) <= float(dados.get("ate", "inf"))
                except ValueError:
                    return False
            escolhidos = [i for i, (t, _) in enumerate(c.segmentos) if serve(t)]
            origem = f"{v} = {', '.join(sorted(valores))}" if valores else f"{v} de {dados.get('de', '…')} a {dados.get('ate', '…')}"
        else:
            palavra = str(dados.get("palavra", ""))
            formas = set(c.lemas.get(palavra, {}).get("formas", [palavra]))
            escolhidos = [i for i, (_, s) in enumerate(c.segmentos) if formas & set(s.split())]
            origem = f"trechos com “{palavra}”"
        if not escolhidos:
            raise Falha("não há trechos para separar")
        antes = cfg.get("ajustes", {}).get("trechos")
        if antes is not None:                          # recorte de um recorte
            validos = [i for i in antes if i >= 0]
            escolhidos = [validos[i] for i in escolhidos]
        novo = self.criar(f"{cfg.get('nome', 'Projeto')} — {origem}"[:120])
        destino = self.pasta(novo)
        for a in (p / "originais").iterdir():
            shutil.copy(a, destino / "originais" / a.name)
        n = self.cfg(destino)
        n["ajustes"] = {**{k: v for k, v in cfg.get("ajustes", {}).items() if k != "alternativa"},
                        "trechos": escolhidos, "origem_dos_trechos": origem,
                        "assinatura_dos_trechos": o.get("assinatura_segmentos")}
        n["tipo"] = "textos"
        self.gravar_cfg(destino, n)
        return {"id": novo}

    def limpeza(self, pid):
        """Os primeiros textos antes e depois do preparo: cada palavra com o lema e se entra na análise."""
        p = self.pasta(pid)
        c = self.cfg(p)
        if c["tipo"] == "questionario":
            raise Falha("a limpeza vale para textos")
        aj = c["ajustes"]
        textos, reg = ler([p / "originais"], aj)
        textos = marcar_idioma(filtrar_textos(textos, aj, reg), aj, reg)[:5]
        if not textos:
            raise Falha("adicione um arquivo")
        corpus = preparar(textos, Lexico(achar_lexico(self.dicionarios)), int(aj.get("tamanho_segmento", 40)),
                          bool(aj.get("lematizar", True)), aj.get("lemas") or {})
        saida = [{"origem": t.origem, "original": t.conteudo, "segmentos": []} for t in textos]
        for i, s in corpus.segmentos:
            palavras = []
            for f in s.split():
                lema = corpus.formas[f][0]
                palavras.append([f, lema, corpus.tipo(lema)])
            saida[i]["segmentos"].append(palavras)
        return {"textos": saida}

    def serie(self, pid, variavel):
        """Quantos trechos de cada classe há em cada valor de uma variável (ano, período, perfil...)."""
        o = self.objetos(pid)
        u = o.get("unidades") or o["corpus"]
        cu = o.get("classes_unidades") or o["classes"]
        if not any(variavel in t.variaveis for t in u.textos):
            raise Falha("variável desconhecida")
        cont = {}
        for i, seg in enumerate(u.segmentos):
            v = u.textos[seg[0]].variaveis.get(variavel)
            if v in (None, ""):
                continue
            k = int(cu[i])
            cont.setdefault(v, {}).setdefault(k, 0)
            cont[v][k] += 1

        def natural(v):
            try:
                return (0, float(str(v).replace(",", ".")), "")
            except ValueError:
                return (1, 0.0, str(v).lower())
        valores = sorted(cont, key=natural)
        classes = sorted({k for d in cont.values() for k in d if k})
        if len(valores) < 2 or not classes:
            raise Falha("esta variável tem um valor só ou nenhum trecho classificado")
        return {"variavel": variavel, "valores": [str(v) for v in valores], "classes": classes,
                "contagem": [[cont[v].get(k, 0) for k in classes] for v in valores],
                "sem_classe": [cont[v].get(0, 0) for v in valores]}

    def rede(self, pid, termos=6, variaveis=1, qui_min=3.84):
        """Classes, as palavras mais típicas de cada uma e as variáveis associadas, numa rede só."""
        r = self.resultado(pid)
        cs = r.get("classes") or []
        if len(cs) < 2:
            raise Falha("a rede precisa de pelo menos 2 classes")
        termos = max(2, min(int(termos), 15))
        variaveis = max(0, min(int(variaveis), 3))
        nos, lig, dono = [], [], {}
        tops = {}
        for c in cs:
            k = c["classe"]
            pal = sorted(c["palavras"], key=lambda p: -p["qui2"])
            tops[k] = {p["forma"] for p in pal[:60]}
            for p in pal[:termos]:
                if p["forma"] not in dono or p["qui2"] > dono[p["forma"]][1]:
                    dono[p["forma"]] = (k, p["qui2"])
        for c in cs:
            k = c["classe"]
            nos.append({"id": f"c{k}", "tipo": "classe", "classe": k, "peso": c["percentual"]})
            for p in sorted(c["palavras"], key=lambda p: -p["qui2"])[:termos]:
                if dono[p["forma"]][0] == k:
                    i = "t:" + p["forma"]
                    nos.append({"id": i, "tipo": "termo", "rotulo": p["forma"], "classe": k, "peso": p["qui2"]})
                    lig.append({"de": f"c{k}", "para": i, "peso": p["qui2"]})
        vistos = set()
        for c in cs:
            k = c["classe"]
            for v in [v for v in sorted(c.get("variaveis", []), key=lambda v: -v["qui2"]) if v["qui2"] >= qui_min][:variaveis]:
                i = "v:" + v["nome"]
                if i not in vistos:
                    vistos.add(i)
                    nos.append({"id": i, "tipo": "variavel", "rotulo": v["nome"].replace("_", ": "), "peso": v["qui2"]})
                lig.append({"de": f"c{k}", "para": i, "peso": v["qui2"]})
        ks = sorted(tops)
        for a in range(len(ks)):
            for b in range(a + 1, len(ks)):
                uniao = tops[ks[a]] | tops[ks[b]]
                comum = len(tops[ks[a]] & tops[ks[b]]) / len(uniao) if uniao else 0
                if comum > 0:
                    lig.append({"de": f"c{ks[a]}", "para": f"c{ks[b]}", "peso": comum, "entre": True})
        return {"nos": nos, "ligacoes": lig}

    def trechos(self, pid, palavra):
        """A palavra em contexto."""
        o = self.objetos(pid)
        c, classes = o["corpus"], o["classes"]
        formas = set(c.lemas.get(palavra, {}).get("formas", [palavra]))
        achados = [{"origem": c.textos[t].origem, "texto": s, "classe": classes[i] if classes else 0}
                   for i, (t, s) in enumerate(c.segmentos) if formas & set(s.split())]
        por_classe = []
        if classes and max(classes) >= 2:
            cu = np.asarray(o.get("classes_unidades") or classes)
            u = o.get("unidades") or c
            tem = np.array([bool(formas & set(s.split())) for _, s in u.segmentos])
            tam = np.array([(cu == k).sum() for k in range(1, int(cu.max()) + 1)], float)
            T = np.array([[(tem & (cu == k)).sum() for k in range(1, int(cu.max()) + 1)]], float)
            q = qui_por_classe(T, tam)[0]
            por_classe = [{"classe": k + 1, "com_a_palavra": int(T[0, k]), "unidades": int(tam[k]),
                           "qui2": float(q[k]), "p": p_qui(abs(float(q[k])))} for k in range(len(tam))]
        return {"total": len(achados), "formas": sorted(formas), "trechos": achados[:200], "por_classe": por_classe}

    def especificidades(self, pid, variavel):
        o = self.objetos(pid)
        c = o["corpus"]
        if not any(variavel in t.variaveis for t in c.textos):
            raise Falha("variável desconhecida")
        minimo = int(self.cfg(self.pasta(pid)).get("ajustes", {}).get("frequencia_minima_especificidades", 10))
        s = especificidades(c, variavel, minimo)
        T = s["formas"]
        limpo = lambda x: float(x) if np.isfinite(x) else None
        return {"modalidades": s["modalidades"], "minimo": minimo,
                "linhas": [{"forma": n, "efetivos": [int(v) for v in T["efetivos"][i]],
                            "escores": [limpo(v) for v in T["escores"][i]],
                            "por_mil": [limpo(v) for v in T["por_mil"][i]]} for i, n in enumerate(T["linhas"])]}

    def exportar(self, pid):
        pasta = self.pasta(pid) / "resultado"
        if not pasta.exists():
            raise Falha("ainda não há resultado")
        buf = io.BytesIO()
        # as figuras com classes são refeitas agora, com os nomes e as cores que a pessoa escolheu
        figuras = {}
        cfg = self.cfg(self.pasta(pid))
        def opcoes(qual, **mais):
            salvas = {**cfg.get("opcoes", {}).get(qual, {}), **mais}
            return {k: [str(int(v)) if isinstance(v, bool) else str(v)] for k, v in salvas.items()}
        for nome, qual, q in (("dendrograma_horizontal.svg", "dendrograma", opcoes("dendrograma", orientacao="horizontal")),
                              ("dendrograma_vertical.svg", "dendrograma", opcoes("dendrograma", orientacao="vertical")),
                              ("mapa_fatorial.svg", "afc", opcoes("afc")),
                              ("similitude.svg", "similitude", opcoes("similitude")),
                              ("nuvem.svg", "nuvem", opcoes("nuvem")),
                              ("mapa_fatorial_por_variavel.svg", "afc_variavel", opcoes("afc_variavel"))):
            try:
                figuras[nome] = self.grafico(pid, qual, q)["svg"]
            except (Falha, KeyError, OSError, ValueError):
                pass                                    # sem classes (ou questionário) não há essas figuras
        if "similitude.svg" in figuras:                 # a planilha das ligações acompanha o desenho
            o = self.objetos(pid)
            s, _ = (self._similitude_planilha(o["redes"], opcoes("similitude")) if "redes" in o
                    else self._similitude(self._da_classe(o, opcoes("similitude")), opcoes("similitude")))
            temp = self.pasta(pid) / "similitude.tmp"
            _csv(temp, ["forma_a", "forma_b", "forca", "comunidade_a", "comunidade_b"],
                 [[s["formas"][i], s["formas"][j], float(w), s["comunidades"][i] + 1, s["comunidades"][j] + 1]
                  for i, j, w in s["arestas"]])
            figuras["similitude.csv"] = temp.read_text("utf-8")
            temp.unlink()
        # os nomes das classes acompanham as planilhas e o resumo
        nomes = {str(k): v for k, v in cfg.get("nomes_das_classes", {}).items()}
        if nomes and (pasta / "perfis.csv").exists():
            with open(pasta / "perfis.csv", encoding="utf-8-sig", newline="") as f:
                linhas = list(csv.reader(f, delimiter=";"))
            saida = io.StringIO()
            w = csv.writer(saida, delimiter=";")
            w.writerow([linhas[0][0], "nome_classe", *linhas[0][1:]])
            for l in linhas[1:]:
                nome = nomes.get(l[0], "")
                w.writerow([l[0], "'" + nome if nome[:1] in ("=", "+", "-", "@") else nome, *l[1:]])
            figuras["perfis.csv"] = "\ufeff" + saida.getvalue()
        if nomes and (pasta / "resultados.md").exists():
            figuras["resultados.md"] = re.sub(
                r"^### Classe (\d+) ", lambda m: f"### Classe {m[1]}" + (f" ({nomes[m[1]]})" if m[1] in nomes else "") + " ",
                (pasta / "resultados.md").read_text("utf-8"), flags=re.M)
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for a in sorted(pasta.iterdir()):
                if a.suffix in (".csv", ".md", ".svg", ".json", ".txt") and a.name not in figuras:
                    z.write(a, a.name)
            for nome, svg in figuras.items():
                z.writestr(nome, svg)
        return buf.getvalue()

    def exemplo(self):
        pid = self.criar("Exemplo (dados fictícios)")
        shutil.copy(AQUI / "exemplo.txt", self.pasta(pid) / "originais" / "exemplo.txt")
        return {"id": pid}


def pasta_dos_projetos():
    """~/LexWorlds; quem já tinha projetos com o nome antigo continua na mesma pasta."""
    nova, antiga = Path.home() / "LexWorlds", Path.home() / "AnaliseTextual"
    return antiga if antiga.is_dir() and not nova.exists() else nova


TIPOS = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}


class Pedido(BaseHTTPRequestHandler):
    programa = None
    porta = 0

    def log_message(self, *a):
        pass

    def enviar(self, codigo, corpo, tipo="application/json", extra=()):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo + ("; charset=utf-8" if tipo != "application/zip" else ""))
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    def atender(self, metodo):
        # recusa endereços que não sejam este computador (proteção contra páginas de fora)
        if self.headers.get("Host") not in (f"127.0.0.1:{self.porta}", f"localhost:{self.porta}"):
            return self.enviar(403, {"erro": "endereço não permitido"})
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if metodo == "GET" and not url.path.startswith("/api/"):
            nome = "programa.html" if url.path == "/" else url.path.lstrip("/")
            arq = AQUI / "interface" / nome
            if re.fullmatch(r"[\w-]+\.(html|js|css|svg)", nome) and arq.exists():
                return self.enviar(200, arq.read_bytes(), TIPOS[arq.suffix])
            return self.enviar(404, {"erro": "não encontrado"})
        if not secrets.compare_digest(self.headers.get("X-Chave", ""), CHAVE):
            return self.enviar(403, {"erro": "sessão inválida; abra o programa de novo"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > LIMITE:
                return self.enviar(413, {"erro": "arquivo grande demais"})
            corpo = self.rfile.read(n) if n else b""
            P = self.programa
            partes = url.path.strip("/").split("/")[1:]
            um = lambda k: q.get(k, [""])[0]
            dados = lambda: json.loads(corpo or b"{}")
            if partes == ["projetos"]:
                return self.enviar(200, P.listar() if metodo == "GET" else {"id": P.criar(dados().get("nome"))})
            if partes == ["exemplo"] and metodo == "POST":
                return self.enviar(200, P.exemplo())
            if len(partes) >= 2 and partes[0] == "projeto":
                pid, acao = partes[1], partes[2] if len(partes) > 2 else ""
                rota = (metodo, acao)
                if rota == ("GET", ""): r = P.ver(pid)
                elif rota == ("POST", ""): r = P.mudar(pid, dados())
                elif rota == ("POST", "arquivo"): r = P.receber(pid, um("nome"), corpo)
                elif rota == ("DELETE", "arquivo"): r = P.retirar(pid, um("nome"))
                elif rota == ("GET", "previa"): r = P.previa(pid)
                elif rota == ("POST", "analisar"): r = P.analisar(pid)
                elif rota == ("POST", "cancelar"): r = P.cancelar(pid)
                elif rota == ("GET", "estado"): r = P.estado(pid)
                elif rota == ("GET", "resultado"): r = P.resultado(pid)
                elif rota == ("GET", "grafico"): r = P.grafico(pid, um("qual"), q)
                elif rota == ("GET", "trechos"): r = P.trechos(pid, um("palavra"))
                elif rota == ("GET", "limpeza"): r = P.limpeza(pid)
                elif rota == ("GET", "serie"): r = P.serie(pid, um("variavel"))
                elif rota == ("GET", "rede"): r = P.rede(pid, um("termos") or 6, um("variaveis") if um("variaveis") not in (None, "") else 1)
                elif rota == ("GET", "especificidades"): r = P.especificidades(pid, um("variavel"))
                elif rota == ("POST", "subprojeto"): r = P.subprojeto(pid, dados())
                elif rota == ("GET", "exportar"):
                    return self.enviar(200, P.exportar(pid), "application/zip")
                else:
                    return self.enviar(404, {"erro": "não encontrado"})
                return self.enviar(200, r)
            return self.enviar(404, {"erro": "não encontrado"})
        except Falha as e:
            return self.enviar(400, {"erro": str(e)})
        except Exception as e:
            import traceback
            traceback.print_exc()
            return self.enviar(500, {"erro": f"algo deu errado ({type(e).__name__}: {e})"})

    def do_GET(self): self.atender("GET")
    def do_POST(self): self.atender("POST")
    def do_DELETE(self): self.atender("DELETE")


def encerrar_com_a_entrada():
    """O aplicativo mantém a entrada aberta; quando ele fecha (ou cai), o motor e os cálculos param junto."""
    while sys.stdin.buffer.read(1024):
        pass
    for proc in list(processos.values()):
        if proc.poll() is None:
            proc.kill()
    os._exit(0)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--dicionarios")
    a.add_argument("--projetos", default=str(pasta_dos_projetos()))
    a.add_argument("--porta", type=int, default=0)
    a.add_argument("--sem-navegador", action="store_true")
    a.add_argument("--sair-com-a-entrada", action="store_true", help="usado pelo aplicativo: encerra quando ele fecha")
    o = a.parse_args()
    Pedido.programa = Programa(o.projetos, achar_dicionarios(o.dicionarios))
    s = ThreadingHTTPServer(("127.0.0.1", o.porta), Pedido)
    Pedido.porta = s.server_address[1]
    endereco = f"http://127.0.0.1:{Pedido.porta}/#chave={CHAVE}"
    print(endereco, flush=True)
    if o.sair_com_a_entrada:
        threading.Thread(target=encerrar_com_a_entrada, daemon=True).start()
    if not o.sem_navegador:
        webbrowser.open(endereco)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--trabalho":      # quando empacotado
        import trabalho
        trabalho.main(*sys.argv[2:4])
    else:
        main()

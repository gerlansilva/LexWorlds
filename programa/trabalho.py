"""Roda uma análise num processo à parte, para a tela continuar respondendo e poder cancelar.

Uso: python3 trabalho.py PASTA_DO_PROJETO PASTA_DOS_DICIONARIOS
"""
import csv, hashlib, json, pickle, shutil, sys, traceback
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MOTOR = AQUI.parent / "motor"
sys.path.insert(0, str(MOTOR))

import numpy as np
from analisar import analisar, salvar
from estatisticas import estatisticas, perfis, segmentos_caracteristicos
from questionario import analisar_planilha
from relatorios import variaveis_comparaveis
from entrada import Registro
import aprofundar as ap


def _limpo(x):
    """Converte tipos do numpy para o JSON."""
    if isinstance(x, dict):
        return {str(k): _limpo(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_limpo(v) for v in x]
    if isinstance(x, np.ndarray):
        return _limpo(x.tolist())
    if isinstance(x, np.generic):
        x = x.item()
    if isinstance(x, float) and x != x:
        return None
    return x


VERSAO = 3      # aumentar quando os cálculos ou os objetos guardados mudarem


def assinatura_entrada(projeto, cfg):
    """Muda quando mudam os arquivos, o tipo ou os ajustes: serve para saber se o resultado está velho."""
    arquivos = [(a.name, a.stat().st_size, a.stat().st_mtime_ns) for a in sorted((Path(projeto) / "originais").iterdir())]
    texto = json.dumps([VERSAO, arquivos, cfg.get("tipo"), cfg.get("ajustes", {})], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(texto.encode()).hexdigest()


def resumo_textos(res, ajustes):
    c = res.get("corpus")
    saida = {"tipo": "textos", "decisoes": res["decisoes"]}
    if not c or not c.segmentos:
        return saida
    e = estatisticas(c)
    saida["corpus"] = {k: e[k] for k in ("textos", "segmentos", "ocorrencias", "formas", "hapax")}
    saida["formas"] = [{"forma": f, "freq": n, "classe_gramatical": g, "formas": c.lemas[f]["formas"],
                        "tipo": c.tipo(f)} for f, n, g in e["todas"]]
    saida["valores"] = {v: sorted({x.variaveis[v] for x in c.textos if v in x.variaveis})
                        for v in dict.fromkeys(v for x in c.textos for v in x.variaveis)}
    pedidas = ajustes.get("especificidades")
    saida["variaveis_comparaveis"] = [v for v in (pedidas if pedidas is not None else variaveis_comparaveis(c, Registro()))
                                      if any(v in x.variaveis for x in c.textos)]
    classes = res.get("classes")
    if classes and max(classes) >= 2:
        # na classificação sobre textos, a unidade é o texto inteiro
        u, cu = res.get("unidades") or c, res.get("classes_unidades") or classes
        saida["unidade"] = "textos" if len(u.segmentos) != len(c.segmentos) else "trechos"
        P = perfis(u, cu, res["ativas"])
        tipicos = segmentos_caracteristicos(u, cu, P)
        total = len(cu)
        # só variáveis que formam grupos (identificadores de entrevista ficam de fora)
        comparaveis = set(saida["variaveis_comparaveis"])
        saida["aproveitamento"] = 100 * sum(1 for k in cu if k) / total
        curto = lambda t: t if len(t) <= 700 else t[:700] + "…"
        # variáveis por classe: um texto conta uma vez, teste exato quando a contagem é pequena, correção de Benjamini-Hochberg
        assoc = {}
        try:
            r_as = ap.associacoes(c, classes)
            saida["associacoes_globais"] = [g for g in r_as["globais"] if g["variavel"] in comparaveis]
            for x in r_as["celulas"]:
                if x["variavel"] in comparaveis and x["q"] < 0.05 and x["phi"] > 0:
                    assoc.setdefault(x["classe"], []).append({"nome": f'{x["variavel"]}_{x["modalidade"]}',
                        "percentual": x["percentual_na_classe"], "qui2": abs(x["qui2"]), "q": x["q"]})
            tend = ap.tendencias(c, classes)
            saida["tendencias"] = tend if isinstance(tend, list) else tend.get("tendencias", tend)
        except Exception as erro:
            assoc = None
            saida["associacoes_erro"] = str(erro)
        saida["classes"] = [{
            "classe": s["classe"], "percentual": s["percentual"], "segmentos": s["segmentos"],
            "palavras": [{"forma": l[4], "na_classe": l[0], "no_total": l[1], "percentual": l[2], "qui2": l[3], "p": l[5]}
                         for l in s["perfil"]["ativas"] if l[3] >= 3.84],
            "ausentes": [{"forma": l[4], "na_classe": l[0], "no_total": l[1], "qui2": l[3]}
                         for l in s["antiperfil"].get("ativas", []) if abs(l[3]) >= 3.84][:30],
            "variaveis": (sorted(assoc.get(s["classe"], []), key=lambda v: v["q"]) if assoc is not None else
                          [{"nome": l[4].lstrip("*"), "percentual": l[2], "qui2": l[3]}
                           for l in s["perfil"]["variaveis"] if l[3] >= 3.84
                           and any(l[4].startswith(f"*{v}_") for v in comparaveis)]),
            "trechos": [{"origem": u.textos[u.segmentos[i][0]].origem, "texto": curto(u.segmentos[i][1])}
                        for i, _ in tipicos[s["classe"]][:8]],
        } for s in P]
    return saida


def main(projeto, dicionarios):
    projeto = Path(projeto)
    cfg = json.loads((projeto / "projeto.json").read_text(encoding="utf-8"))
    ajustes, saida = cfg.get("ajustes", {}), projeto / "resultado"
    novo = projeto / "resultado.novo"
    shutil.rmtree(novo, ignore_errors=True)
    novo.mkdir()
    originais = sorted((projeto / "originais").iterdir())
    entrada = assinatura_entrada(projeto, cfg)
    if cfg.get("tipo") == "questionario":
        res = analisar_planilha(originais[0], ajustes, novo)
        resumo = {"tipo": "questionario", "decisoes": list(res["decisoes"])}
        if len(originais) > 1:
            resumo["decisoes"].insert(0, {
                "nivel": "perguntar", "assunto": originais[0].name,
                "decisao": "só esta planilha foi analisada",
                "motivo": "ficaram de fora: " + ", ".join(a.name for a in originais[1:])
                          + "; use um projeto para cada planilha", "ajuste": ""})
        resumo["tabelas"] = {}
        for nome in ("frequencias", "frequencias_multiplas", "cruzamentos_resumo"):
            if (novo / f"{nome}.csv").exists():
                with open(novo / f"{nome}.csv", encoding="utf-8-sig", newline="") as f:
                    resumo["tabelas"][nome] = list(csv.reader(f, delimiter=";"))
        resumo["colunas"], resumo["valores"] = res.get("colunas", []), res.get("valores", {})
        resumo["redes"] = list(res.get("redes", {}))
        with open(novo / "objetos.pickle", "wb") as f:
            pickle.dump({"redes": res.get("redes", {})}, f)
        p = res.get("prototipica")
        if p:
            resumo["prototipica"] = {k: p[k] for k in ("quadrantes", "limite_frequencia", "limite_ordem", "respondentes")}
    else:
        print("lendo e analisando", flush=True)
        res = analisar([projeto / "originais"], dicionarios, ajustes)
        print("calculando perfis e desenhos", flush=True)
        salvar(res, novo)
        resumo = resumo_textos(res, ajustes)
        with open(novo / "objetos.pickle", "wb") as f:      # uso interno; nunca vai para a exportação
            pickle.dump({k: res.get(k) for k in ("corpus", "classes", "arvore", "ativas", "unidades",
                                                  "classes_unidades", "assinatura_segmentos")}, f)
    resumo["entrada"], resumo["versao"] = entrada, VERSAO
    classes = None if cfg.get("tipo") == "questionario" else res.get("classes")
    resumo["particao"] = hashlib.sha256(json.dumps(_limpo(classes)).encode()).hexdigest() if classes else None
    # nomes e cores pertencem a uma divisão específica; se ela mudou, não podem passar para outras classes
    cfg = json.loads((projeto / "projeto.json").read_text(encoding="utf-8"))
    antiga = cfg.get("particao")
    if antiga and antiga != resumo["particao"] and (cfg.get("nomes_das_classes") or cfg.get("cores_das_classes")):
        nomes = ", ".join(f"{k}: {v}" for k, v in cfg.get("nomes_das_classes", {}).items())
        resumo["decisoes"] = [*resumo["decisoes"], {
            "nivel": "conferir", "assunto": "classes",
            "decisao": "as classes mudaram, então retirei os nomes e as cores que você tinha dado",
            "motivo": f"os nomes anteriores eram: {nomes}" if nomes else "", "ajuste": ""}]
        cfg["nomes_das_classes"], cfg["cores_das_classes"] = {}, {}
    cfg["particao"] = resumo["particao"]
    (projeto / "projeto.json").write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    (novo / "resumo.json").write_text(json.dumps(_limpo(resumo), ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(saida, ignore_errors=True)
    novo.rename(saida)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:3])
    except Exception as erro:
        traceback.print_exc()
        if isinstance(erro, MemoryError):
            mensagem = "o computador ficou sem memória; o corpus é grande demais para esta versão"
        else:
            mensagem = f"o cálculo não terminou. Detalhe técnico: {type(erro).__name__}: {erro}"
        print(f"ERRO {mensagem}", flush=True)
        sys.exit(1)

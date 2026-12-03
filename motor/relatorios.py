"""Grava os resultados: um resumo legível e planilhas (ponto e vírgula, vírgula decimal)."""
import csv, re
from pathlib import Path
import numpy as np

from estatisticas import (afc, especificidades, estatisticas, perfis, segmentos_caracteristicos,
                          tabelas_de_perfil)
from graficos import dendrograma, grafo, nuvem
from similitude import similitude

GRUPOS = {"ativas": "forma ativa", "suplementares": "forma suplementar", "variaveis": "variável"}


def _n(x, casas=4):
    # texto que o Excel leria como fórmula (=1+1) ganha um apóstrofo na frente
    if isinstance(x, str) and x[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + x
    if isinstance(x, (float, np.floating)):
        if not np.isfinite(x):
            return ""
        return (f"{x:.3e}" if 0 < abs(x) < 1e-4 else f"{x:.{casas}f}").replace(".", ",")
    return x


def _csv(caminho, cabecalho, linhas):
    with open(caminho, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cabecalho)
        w.writerows([[_n(x) for x in l] for l in linhas])


def variaveis_comparaveis(corpus, reg):
    """Variáveis em que faz sentido comparar grupos."""
    boas = []
    nomes = list(dict.fromkeys(v for t in corpus.textos for v in t.variaveis))
    for v in nomes:
        valores = [t.variaveis[v] for t in corpus.textos if v in t.variaveis]
        k = len(set(valores))
        if k < 2:
            reg("decidido", "especificidades", f"“{v}” não comparada", "tem um valor só")
        elif k > 30 or k > len(valores) / 2:
            reg("decidido", "especificidades", f"“{v}” não comparada",
                f"{k} valores para {len(valores)} textos: grupos pequenos demais", "especificidades")
        else:
            boas.append(v)
    return boas


def _rotulo(s):
    return re.sub(r"[\s*]+", "", str(s)) or "x"


def gravar_corpus(res, pasta):
    """Variáveis de cada texto e o corpus no formato marcado (****), que outros programas também leem."""
    c, classes = res["corpus"], res.get("classes")
    nomes = list(dict.fromkeys(v for t in c.textos for v in t.variaveis))
    _csv(pasta / "variaveis.csv", ["texto", "origem", *nomes],
         [[i + 1, t.origem, *[t.variaveis.get(v, "") for v in nomes]] for i, t in enumerate(c.textos)])
    linha = lambda t, mais=(): " ".join(["****", *[f"*{_rotulo(a)}_{_rotulo(b)}" for a, b in t.variaveis.items()], *mais])
    with open(pasta / "corpus_marcado.txt", "w", encoding="utf-8") as f:
        for t in c.textos:
            f.write(linha(t) + "\n" + (t.tematica + "\n" if t.tematica else "") + t.conteudo.strip() + "\n\n")
    if classes and max(classes) >= 2:
        with open(pasta / "corpus_com_classes.txt", "w", encoding="utf-8") as f:
            for (t, s), k in zip(c.segmentos, classes):
                f.write(linha(c.textos[t], [f"*classe_{k}"]) + "\n" + s + "\n\n")


def gravar(res, pasta, ajustes, reg):
    pasta, c = Path(pasta), res["corpus"]
    gravar_corpus(res, pasta)
    e = estatisticas(c)
    _csv(pasta / "formas.csv", ["palavra (lema)", "frequencia", "classe_gramatical"], e["todas"])
    resumo = ["# Resultados", "", "## O corpus", "",
              f"{e['textos']} textos, {e['segmentos']} segmentos, {e['ocorrencias']} ocorrências, "
              f"{e['formas']} formas (lemas), {e['hapax']} que aparecem uma vez só."]

    variaveis = variaveis_comparaveis(c, reg)
    pedidas = ajustes.get("especificidades")
    if pedidas is not None:
        variaveis = [v for v in pedidas if any(v in t.variaveis for t in c.textos)]
    minimo = int(ajustes.get("frequencia_minima_especificidades", 10))
    for v in variaveis:
        s = especificidades(c, v, minimo)
        nome = re.sub(r"[^\w-]+", "_", v)
        for chave, rotulo in (("formas", "formas"), ("classes_gramaticais", "gramatica")):
            t = s[chave]
            cab = [rotulo] + [f"{a} {m}" for a in ("efetivo", "escore", "por_mil") for m in s["modalidades"]]
            _csv(pasta / f"especificidades_{nome}_{rotulo}.csv", cab,
                 [[n, *map(int, t["efetivos"][i]), *t["escores"][i], *t["por_mil"][i]]
                  for i, n in enumerate(t["linhas"])])
        reg("decidido", "especificidades", f"comparados os grupos de “{v}” ({', '.join(s['modalidades'][:6])})",
            f"escore hipergeométrico, formas com {minimo} ocorrências ou mais",
            "especificidades, frequencia_minima_especificidades")

    classes = res["classes"]
    if classes and max(classes) >= 2:
        # na classificação sobre textos a unidade é o texto inteiro; senão, o segmento
        segmentos_do_corpus = c
        c, classes = res.get("unidades") or c, res.get("classes_unidades") or classes
        P = perfis(c, classes, res["ativas"])
        _csv(pasta / "perfis.csv",
             ["classe", "tipo", "grupo", "item", "na_classe", "no_total", "percentual", "qui2", "p"],
             [[s["classe"], tipo, GRUPOS[g], l[4], l[0], l[1], l[2], l[3], l[5]]
              for s in P for tipo in ("perfil", "antiperfil") for g, ls in s[tipo].items() for l in ls])
        tipicos = segmentos_caracteristicos(c, classes, P)
        if res.get("arvore"):
            pct = {s["classe"]: s["percentual"] for s in P}
            palavras = {s["classe"]: [l[4] for l in s["perfil"]["ativas"] if l[3] >= 3.84] for s in P}
            for orientacao in ("horizontal", "vertical"):
                (pasta / f"dendrograma_{orientacao}.svg").write_text(
                    dendrograma(res["arvore"], pct, ajustes.get("nomes_das_classes"), palavras, orientacao),
                    encoding="utf-8")
        resumo += ["", "## As classes", "",
                   "Palavras e variáveis com qui² de 3,84 ou mais (p < 0,05). Em `perfis.csv` há também os itens com |qui²| acima de 2 e os antiperfis.",
                   "Em `segmentos.csv`, a classe 0 reúne os segmentos não classificados.",
                   "Os segmentos aparecem como o programa os preparou, sem pontuação nem maiúsculas."]
        for s in P:
            k = s["classe"]
            fortes = [l for l in s["perfil"]["ativas"] if l[3] >= 3.84][:15]
            grupos = [l[4].lstrip("*") for l in s["perfil"]["variaveis"] if l[3] >= 3.84
                      and any(l[4].startswith(f"*{v}_") for v in variaveis)][:6]
            resumo += ["", f"### Classe {k} — {_n(s['percentual'], 1)}% ({s['segmentos']} segmentos classificados)", "",
                       "**Palavras:** " + (", ".join(l[4] for l in fortes) or "nenhuma se destaca")]
            if grupos:
                resumo.append("**Mais presente em:** " + ", ".join(grupos))
            resumo.append("**Segmentos característicos:**")
            resumo += [f"- ({c.textos[c.segmentos[i][0]].origem}) {c.segmentos[i][1]}" for i, _ in tipicos[k][:3]]

        grupos, tabelas, _ = tabelas_de_perfil(c, classes, res["ativas"])
        nomes = grupos["ativas"] + grupos["suplementares"] + grupos["variaveis"]
        T = np.vstack([tabelas[g] for g in ("ativas", "suplementares", "variaveis")])
        ativa = np.arange(len(nomes)) < len(grupos["ativas"])
        base = ativa & (T.sum(axis=1) > 0)
        fora = ~base & (T.sum(axis=1) > 0)
        a = afc(T[base], T[fora])
        nd = len(a["autovalores"])
        eixos = [f"fator{i + 1}" for i in range(nd)]
        _csv(pasta / "afc_fatores.csv", ["fator", "autovalor", "percentual"],
             [[i + 1, a["autovalores"][i], a["percentual"][i]] for i in range(nd)])
        _csv(pasta / "afc_coordenadas.csv", ["item", "papel", *eixos],
             [[f"classe {i + 1}", "classe", *l] for i, l in enumerate(a["colunas"])]
             + [[nomes[i], "forma ativa", *a["linhas"][j]] for j, i in enumerate(np.flatnonzero(base))]
             + [[nomes[i], "ilustrativa", *a["suplementares"][j]] for j, i in enumerate(np.flatnonzero(fora))])
        resumo += ["", "## Análise fatorial (AFC)", "",
                   "Os dois primeiros fatores explicam " + _n(float(a["percentual"][:2].sum()), 1)
                   + "% da inércia. Coordenadas em `afc_coordenadas.csv`." if nd >= 2 else
                   "Com duas classes há um fator só; não há plano para desenhar."]
        c = segmentos_do_corpus
    gravar_desenhos(c, pasta, ajustes, reg)
    (pasta / "resultados.md").write_text("\n".join(resumo) + "\n", encoding="utf-8")


def gravar_desenhos(c, pasta, ajustes, reg):
    """Similitude (grafo e ligações) e nuvem de palavras."""
    ativas = c.ativas()
    if len(ativas) < 3:
        reg("decidido", "similitude", "não desenhada", "menos de 3 formas ativas")
        return
    palavras = sorted(((l, c.lemas[l]["freq"]) for l in ativas), key=lambda x: -x[1])[:100]
    desenho, couberam = nuvem(palavras)
    (pasta / "nuvem.svg").write_text(desenho, encoding="utf-8")
    reg("decidido" if couberam == len(palavras) else "conferir", "nuvem",
        f"{couberam} palavras desenhadas" + (f" de {len(palavras)}" if couberam < len(palavras) else ""),
        "formas ativas mais frequentes; o tamanho acompanha a frequência" + ("" if couberam == len(palavras) else "; as demais não couberam"))

    indice = ajustes.get("similitude_indice", "cooc")
    s = similitude(c, int(ajustes.get("similitude_formas", 60)), 3, indice, ajustes.get("similitude_retirar", ()))
    if len(s["formas"]) < 3:
        reg("decidido", "similitude", "não desenhada", "menos de 3 formas")
        return
    (pasta / "similitude.svg").write_text(grafo(s), encoding="utf-8")
    _csv(pasta / "similitude.csv", ["forma_a", "forma_b", "forca", "comunidade_a", "comunidade_b"],
         [[s["formas"][i], s["formas"][j], float(w), s["comunidades"][i] + 1, s["comunidades"][j] + 1]
          for i, j, w in s["arestas"]])
    corte = (f"as {len(s['formas'])} mais frequentes de {s['total_disponivel']}"
             if len(s["formas"]) < s["total_disponivel"] else f"{len(s['formas'])} formas")
    reg("decidido", "similitude", f"{corte}; ligação por {'coocorrência' if indice == 'cooc' else 'índice de Jaccard'}",
        "árvore máxima", "similitude_formas, similitude_indice")
    if s["quase_sempre_presentes"]:
        reg("conferir", "similitude",
            "palavras em quase todos os segmentos: " + ", ".join(s["quase_sempre_presentes"][:10]),
            "elas atraem as ligações e escondem os grupos; mantive, mas você pode retirá-las", "similitude_retirar")
    if s["empates"]:
        reg("conferir", "similitude", f"há empates ({s['empates']} ligações com a mesma força de outras escolhidas)",
            "outra árvore igualmente válida é possível; não interprete uma ligação isolada")

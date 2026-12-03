"""Planilhas de questionário e de evocações: frequências, cruzamentos e análise prototípica.

Uso: python3 questionario.py PLANILHA.xlsx|csv [--ajustes ajustes.json] [--saida PASTA]
"""
import argparse, itertools, json, re, unicodedata
from collections import Counter
from pathlib import Path

from analisar import salvar
from entrada import Registro, decodificar, ler_csv, ler_xlsx
from relatorios import _csv, _n
import numpy as np
from tabelas import (QUADRANTES, cruzamento, frequencias, frequencias_multiplas, indicadoras, numero_de_ordem,
                     prototipica)


def _sem_acento(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()


def _numero(v):
    try:
        return float(v.replace(",", "."))
    except ValueError:
        return None


def reconhecer(cab, dados, reg, ajustes):
    """Decide o papel de cada coluna. Devolve (evocações, ordens, categorias)."""
    n = len(dados)
    col = {c: [l[i] for l in dados] for i, c in enumerate(cab)}
    cheias = {c: [x for x in v if x] for c, v in col.items()}
    numerica = {c: bool(v) and all(_numero(x) is not None for x in v) for c, v in cheias.items()}
    curta = {c: bool(v) and sum(len(x.split()) for x in v) / len(v) <= 3 for c, v in cheias.items()}

    ordens = [c for c in cab if cheias[c] and all(numero_de_ordem(x) is not None for x in cheias[c])
              and re.search(r"ordem|rank|rang|posic", _sem_acento(c))]
    evoc = [c for c in cab if not numerica[c] and curta[c]
            and re.match(r"(palavra|evocac|termo|word|mot)s?[\s_.-]*\d*$", _sem_acento(c).strip())]
    if not evoc:                       # colunas numeradas, de palavras curtas e muito variadas
        grupos = {}
        for c in cab:
            m = re.match(r"(.*?)[\s_.-]*\d+$", c)
            if m and not numerica[c] and curta[c] and len(set(cheias[c])) > 12:
                grupos.setdefault(m.group(1).lower(), []).append(c)
        evoc = max((g for g in grupos.values() if len(g) >= 2), key=len, default=[])
    evoc = ajustes.get("colunas_evocacao", evoc)
    ordens = ajustes.get("colunas_ordem", ordens)

    categorias = []
    for c in cab:
        if c in evoc or c in ordens:
            continue
        k = len(set(cheias[c]))
        if "colunas_variaveis" in ajustes:
            if c in ajustes["colunas_variaveis"]:
                categorias.append(c)
        elif 1 < k <= max(12, n // 10) and k < len(cheias[c]):
            categorias.append(c)
        elif k:
            motivo = ("um valor só" if k == 1 else
                      "número com muitos valores: agrupe em faixas se quiser usar" if numerica[c] else
                      "respostas quase todas diferentes: identificação ou texto livre")
            reg("conferir" if numerica[c] and k > 1 else "decidido", c, "não usada como variável", motivo,
                "colunas_variaveis")
    return evoc, ordens, categorias


def _avisos_de_grafia(palavras):
    """Pares que talvez sejam a mesma palavra (acento ou plural). Só avisa; não junta."""
    chaves = {}
    for p in palavras:
        chaves.setdefault(re.sub(r"(es|s)$", "", _sem_acento(p)), []).append(p)
    return [" / ".join(v) for v in chaves.values() if len(v) > 1]


def analisar_prototipica(col, evoc, ordens, reg, ajustes, pasta):
    if ordens and len(ordens) != len(evoc):
        reg("perguntar", "evocações", "análise prototípica não feita",
            f"{len(evoc)} colunas de palavra e {len(ordens)} de ordem; os números precisam ser iguais",
            "colunas_evocacao, colunas_ordem")
        return None
    n = len(col[evoc[0]])
    respostas = [[(col[c][i], col[ordens[j]][i] if ordens else None) for j, c in enumerate(evoc)] for i in range(n)]
    respostas = [r for r in respostas if any(p for p, _ in r)]
    trocas = ajustes.get("juntar_palavras", {})
    respostas = [[(trocas.get(p.strip().lower(), p), o) for p, o in r] for r in respostas]
    minimo = int(ajustes.get("frequencia_minima", 2))
    try:
        r = prototipica(respostas, minimo, ajustes.get("limite_frequencia"), ajustes.get("limite_ordem"))
    except ValueError as erro:
        reg("perguntar", "evocações", "análise prototípica não feita", str(erro), "frequencia_minima, colunas_ordem")
        return None
    reg("decidido", "evocações", f"palavras em {', '.join(evoc)}; {len(respostas)} respondentes", "",
        "colunas_evocacao")
    reg("decidido" if ordens else "conferir", "evocações",
        f"ordem de evocação: {'colunas ' + ', '.join(ordens) if ordens else 'a posição da coluna'}",
        "" if ordens else "se a ordem foi dada por importância, informe as colunas de ordem", "colunas_ordem")
    reg("decidido", "evocações", "maiúsculas, espaços e pontuação final ignorados", "para não separar a mesma palavra")
    reg("decidido", "evocações",
        f"frequência mínima {minimo} ({r['fora_pela_frequencia']} palavras ficaram de fora); "
        f"cortes: frequência {_n(float(r['limite_frequencia']), 2)} e ordem {_n(float(r['limite_ordem']), 2)}",
        "cortes pelas médias (Vergès)", "frequencia_minima, limite_frequencia, limite_ordem")
    repetem = sum(max(Counter(" ".join(p.lower().split()) for p, _ in x if p).values()) > 1 for x in respostas)
    if repetem:
        reg("conferir", "evocações", f"{repetem} respondentes repetiram uma palavra", "cada repetição foi contada")
    todas = sorted({" ".join(p.lower().split()).strip(" .,;:!?\"'") for x in respostas for p, _ in x if p})
    parecidas = _avisos_de_grafia(todas)
    if parecidas:
        reg("conferir", "evocações", "talvez sejam a mesma palavra: " + "; ".join(parecidas[:10]),
            "não juntei; juntar é decisão de pesquisa", "juntar_palavras")
    _csv(pasta / "prototipica.csv", ["palavra", "frequencia", "ordem_media", "zona"],
         [[p, f, o, QUADRANTES[k]] for k, v in r["quadrantes"].items() for p, f, o in v])
    md = ["# Análise prototípica", "",
          f"Frequência alta: {_n(float(r['limite_frequencia']), 2)} ou mais. "
          f"Evocada cedo: ordem média até {_n(float(r['limite_ordem']), 2)}.", ""]
    for k, titulo in QUADRANTES.items():
        md += [f"## {titulo}", ""] + ([f"- {p} (frequência {f}, ordem {_n(float(o), 2)})" for p, f, o in r["quadrantes"][k]]
                                      or ["(nenhuma)"]) + [""]
    (pasta / "prototipica.md").write_text("\n".join(md), encoding="utf-8")
    return r


def analisar_multiplas(col, categorias, reg, ajustes, pasta):
    """Perguntas de múltipla escolha espalhadas em várias colunas (recurso_1, recurso_2, ...)."""
    pedidas = ajustes.get("multiplas")
    if pedidas:
        grupos = {"colunas escolhidas": [c for c in pedidas if c in col]}
    else:
        grupos = {}
        for c in categorias:
            m = re.match(r"(.*?[^\d\s_.-])[\s_.-]*\d+$", c)
            if m:
                grupos.setdefault(m.group(1), []).append(c)
        # só quando as colunas oferecem em boa parte as mesmas respostas
        def mesmas(cs):
            conjuntos = [{v for v in col[c] if v} for c in cs]
            comum = set.intersection(*conjuntos)
            return len(comum) >= 2 and len(comum) >= 0.5 * len(set.union(*conjuntos))
        grupos = {k: v for k, v in grupos.items() if len(v) >= 2 and mesmas(v)}
    linhas, usadas = [], set()
    for nome, cs in grupos.items():
        if len(cs) < 2:
            continue
        usadas.update(cs)
        linhas += [[nome, m, n, a, b] for m, n, a, b in frequencias_multiplas({c: col[c] for c in cs})]
        reg("decidido" if pedidas else "conferir", "múltipla resposta", f"somadas as colunas {', '.join(cs)}",
            "pedido por você" if pedidas else "parecem a mesma pergunta respondida em várias colunas", "multiplas")
    if linhas:
        _csv(pasta / "frequencias_multiplas.csv",
             ["pergunta", "resposta", "n", "percentual_das_marcacoes", "percentual_de_quem_respondeu"], linhas)
    return usadas


def presencas_de_evocacoes(col, evoc, ajustes):
    """Palavra × respondente, para a rede de palavras evocadas juntas."""
    trocas = ajustes.get("juntar_palavras", {})
    pessoas = []
    for i in range(len(col[evoc[0]])):
        palavras = set()
        for c in evoc:
            p = " ".join(col[c][i].lower().split()).strip(" .,;:!?\"'")
            if p:
                palavras.add(trocas.get(p, p))
        if palavras:
            pessoas.append(palavras)
    contagem = Counter(p for s in pessoas for p in s)
    nomes = [p for p, n in contagem.most_common() if n >= int(ajustes.get("frequencia_minima", 2))]
    return nomes, np.array([[p in s for p in nomes] for s in pessoas], np.int8).reshape(len(pessoas), len(nomes))


def analisar_questionario(col, categorias, reg, ajustes, pasta):
    freq = frequencias({c: col[c] for c in categorias})
    _csv(pasta / "frequencias.csv", ["variavel", "resposta", "n", "percentual"],
         [[c, m, n, p] for c, linhas in freq.items() for m, n, p in linhas])
    reg("decidido", "questionário", f"frequências de {len(categorias)} variáveis: {', '.join(categorias)}",
        "percentual sobre quem respondeu", "colunas_variaveis")

    testes = []
    for a, b in itertools.combinations(categorias, 2):
        x = cruzamento(col[a], col[b])
        if x:
            testes.append((a, b, x))
    if testes:
        testes.sort(key=lambda t: t[2]["p"])
        _csv(pasta / "cruzamentos_resumo.csv",
             ["variavel_a", "variavel_b", "qui2", "gl", "p", "v_de_cramer", "celulas_esperado_menor_5", "celulas"],
             [[a, b, x["qui2"], x["gl"], x["p"], x["v_cramer"], x["esperados_menores_que_5"], x["celulas"]]
              for a, b, x in testes])
        _csv(pasta / "cruzamentos_tabelas.csv", ["variavel_a", "resposta_a", "variavel_b", "resposta_b", "n"],
             [[a, la, b, lb, int(x["tabela"][i, j])] for a, b, x in testes
              for i, la in enumerate(x["linhas"]) for j, lb in enumerate(x["colunas"])])
        reg("conferir" if len(testes) > 5 else "decidido", "cruzamentos", f"{len(testes)} pares comparados",
            "com muitos testes, alguns p pequenos aparecem por acaso" if len(testes) > 5 else "qui-quadrado e V de Cramér")
        fracos = sum(x["esperados_menores_que_5"] > 0.2 * x["celulas"] for *_, x in testes)
        if fracos:
            reg("conferir", "cruzamentos", f"em {fracos} pares o qui-quadrado é pouco confiável",
                "mais de 20% das células com valor esperado abaixo de 5")

    analisar_multiplas(col, categorias, reg, ajustes, pasta)


def analisar_planilha(caminho, ajustes=None, pasta="resultado"):
    ajustes, reg = ajustes or {}, Registro()
    caminho, pasta = Path(caminho), Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    if caminho.suffix.lower() == ".xlsx":
        linhas = ler_xlsx(caminho, reg)
    else:
        linhas = ler_csv(decodificar(caminho.read_bytes(), caminho.name, reg, ajustes))
    res = {"decisoes": reg.itens, "registro": reg}
    if len(linhas) < 2:
        reg("perguntar", caminho.name, "planilha sem linhas de dados", "esperava um cabeçalho e ao menos uma linha")
    else:
        cab = []
        for i, c in enumerate(linhas[0]):
            c = c.strip() or f"coluna{i + 1}"
            cab.append(c if c not in cab else f"{c} ({i + 1})")
        dados = [[(l[i].strip() if i < len(l) else "") for i in range(len(cab))] for l in linhas[1:]]
        col = {c: [l[i] for l in dados] for i, c in enumerate(cab)}
        res["colunas"] = cab
        res["valores"] = {c: sorted(set(v) - {""}) for c, v in col.items() if 1 < len(set(v) - {""}) <= 40}
        filtro = {k: set(v) for k, v in (ajustes.get("filtro") or {}).items() if v and k in col}
        if filtro:
            ficam = [i for i in range(len(dados)) if all(col[k][i] in v for k, v in filtro.items())]
            reg("conferir", "subconjunto", f"só uma parte da planilha: {len(ficam)} de {len(dados)} linhas",
                "; ".join(f"{k} = {' ou '.join(sorted(v))}" for k, v in filtro.items()), "filtro")
            dados = [dados[i] for i in ficam]
            col = {c: [l[i] for l in dados] for i, c in enumerate(cab)}
        # nomes digitados pela pessoa: maiúsculas e espaços sobrando não contam
        chave = lambda s: " ".join(s.split()).lower()
        reais = {chave(c): c for c in cab}
        ajustes = dict(ajustes)
        informadas = []
        for k in ("colunas_evocacao", "colunas_ordem", "colunas_variaveis"):
            if k in ajustes:
                ajustes[k] = [reais.get(chave(c), c) for c in ajustes[k]]
                informadas += ajustes[k]
        evoc, ordens, categorias = reconhecer(cab, dados, reg, ajustes)
        if not dados:
            reg("perguntar", caminho.name, "nenhuma linha tem os valores pedidos", "mude o filtro", "filtro")
            evoc, categorias = [], []
        faltam = list(dict.fromkeys(c for c in [*informadas, *evoc, *ordens] if c not in col))
        if faltam:
            reg("perguntar", caminho.name, f"colunas não encontradas: {', '.join(faltam)}",
                f"confira os nomes; a planilha tem: {', '.join(cab)}")
        if evoc and not [c for c in [*evoc, *ordens] if c not in col]:
            res["prototipica"] = analisar_prototipica(col, evoc, ordens, reg, ajustes, pasta)
            res.setdefault("redes", {})["evocacoes"] = presencas_de_evocacoes(col, evoc, ajustes)
        if categorias:
            analisar_questionario(col, categorias, reg, ajustes, pasta)
            if len(categorias) >= 2:
                nomes, X = indicadoras({c: col[c] for c in categorias})
                res.setdefault("redes", {})["respostas"] = (nomes, X)
        if dados and not evoc and not categorias:
            reg("perguntar", caminho.name, "não reconheci colunas para analisar",
                "informe quais são as variáveis ou as palavras evocadas", "colunas_variaveis, colunas_evocacao")
    salvar(res, pasta)
    return res


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("planilha")
    p.add_argument("--ajustes")
    p.add_argument("--saida", default="resultado")
    a = p.parse_args()
    analisar_planilha(a.planilha, json.load(open(a.ajustes, encoding="utf-8")) if a.ajustes else None, a.saida)
    print((Path(a.saida) / "decisoes.md").read_text(encoding="utf-8"))

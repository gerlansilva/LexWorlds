"""Depois da classificação: estabilidade das classes, fusões sugeridas, associação com variáveis,
tendência no tempo, diário das decisões e relatório metodológico.

Tudo só com numpy e a biblioteca padrão. Nada aqui muda a classificação do programa: as fusões e
os recortes são pedidos e registrados no diário, e o resultado original continua guardado.

Escolhas onde o método deixa margem estão nas docstrings. Os limiares marcados como "padrão" não
foram validados em corpora reais; foram vistos só em dados simulados.
"""
import datetime as _dt
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np

from chd import chd
from estatisticas import p_qui, qui_por_classe, tabelas_de_perfil
from tabelas import _p_qui_gl

VERSAO_APROFUNDAR = "1"


# ----------------------------------------------------------------------------- utilidades

def _jaccard(a, b):
    uniao = len(a | b)
    return len(a & b) / uniao if uniao else 0.0


def _ari(x, y):
    """Índice de Rand ajustado entre dois vetores de rótulos."""
    x, y = np.asarray(x), np.asarray(y)
    n = len(x)
    if n < 2:
        return float("nan")
    _, xi = np.unique(x, return_inverse=True)
    _, yi = np.unique(y, return_inverse=True)
    tabela = np.zeros((xi.max() + 1, yi.max() + 1))
    np.add.at(tabela, (xi, yi), 1)
    c2 = lambda v: v * (v - 1) / 2
    soma = c2(tabela).sum()
    a, b = c2(tabela.sum(1)).sum(), c2(tabela.sum(0)).sum()
    esperado = a * b / c2(n)
    maximo = (a + b) / 2
    return float((soma - esperado) / (maximo - esperado)) if maximo != esperado else 1.0


def benjamini_hochberg(p):
    """q-valores (taxa de falsas descobertas) de Benjamini e Hochberg (1995)."""
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    ordem = np.argsort(p)
    q = np.empty(n)
    menor = 1.0
    for rank in range(n, 0, -1):
        i = ordem[rank - 1]
        menor = min(menor, p[i] * n / rank)
        q[i] = menor
    return q


def _fisher_bicaudal(a, b, c, d):
    """p exato (bicaudal, soma das tabelas tão ou menos prováveis) de uma tabela 2×2."""
    lg = math.lgamma
    n, r1, c1 = a + b + c + d, a + b, a + c

    def logp(x):
        return (lg(r1 + 1) + lg(n - r1 + 1) + lg(c1 + 1) + lg(n - c1 + 1)
                - lg(n + 1) - lg(x + 1) - lg(r1 - x + 1) - lg(c1 - x + 1) - lg(n - r1 - c1 + x + 1))
    lo, hi = max(0, r1 + c1 - n), min(r1, c1)
    alvo = logp(a)
    total = math.fsum(math.exp(logp(x)) for x in range(lo, hi + 1) if logp(x) <= alvo + 1e-9)
    return min(1.0, total)


def assinatura_corpus(corpus):
    """Impressão digital da divisão do texto: muda se o corpus preparado mudar."""
    return hashlib.sha256("\n".join(s for _, s in corpus.segmentos).encode()).hexdigest()[:16]


# ----------------------------------------------------------------------------- diário

class Diario:
    """Registro cronológico do que foi feito, em JSON por linha (nunca apagado pelo programa)."""

    def __init__(self, pasta):
        self.arquivo = Path(pasta) / "diario.jsonl"

    def registrar(self, etapa, acao, parametros=None, resultado=None):
        linha = {"quando": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                 "etapa": etapa, "acao": acao, "parametros": parametros or {}, "resultado": resultado or {}}
        self.arquivo.parent.mkdir(parents=True, exist_ok=True)
        with open(self.arquivo, "a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False, default=_json) + "\n")
        return linha

    def ler(self):
        if not self.arquivo.exists():
            return []
        return [json.loads(l) for l in self.arquivo.read_text(encoding="utf-8").splitlines() if l.strip()]


def _json(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, set):
        return sorted(x)
    raise TypeError(type(x).__name__)


# ----------------------------------------------------------------------------- estabilidade

def estabilidade(unidades, classes, ativas, divisoes=9, repeticoes=30, fracao=0.8, semente=7, mincl=0):
    """Estabilidade das classes por reamostragem (Hennig, 2007).

    Em cada repetição, sorteia `fracao` das unidades (sem reposição), refaz a classificação com os
    mesmos parâmetros e compara com a original. Para cada classe original, o Jaccard com a classe
    mais parecida da repetição (só entre as unidades sorteadas); a estabilidade é a média.
    Leitura de Hennig: abaixo de 0,5 a classe se dissolve; 0,6 a 0,75 indica padrão, mas incerto;
    acima de 0,85 é muito estável. Também devolve o ARI médio e quantas classes surgiram em cada
    repetição, o que mostra se o número de classes é firme.
    """
    classes = np.asarray(classes, dtype=int)
    matriz = unidades.matriz(ativas)
    n = len(classes)
    rng = np.random.default_rng(semente)
    originais = {k: set(np.flatnonzero(classes == k)) for k in sorted(set(classes) - {0})}
    jac = {k: [] for k in originais}
    aris, ks, falhas = [], [], 0
    for _ in range(repeticoes):
        sorteio = np.sort(rng.choice(n, size=int(round(fracao * n)), replace=False))
        try:
            nova, k, _ = chd(matriz[sorteio], divisoes=divisoes, mincl=mincl)
        except ValueError:
            falhas += 1
            continue
        ks.append(int(k))
        nova_cls = {j: set(sorteio[np.flatnonzero(nova == j)]) for j in range(1, int(k) + 1)}
        dentro = set(sorteio)
        for c, membros in originais.items():
            recorte = membros & dentro
            jac[c].append(max((_jaccard(recorte, m) for m in nova_cls.values()), default=0.0))
        ambos = (classes[sorteio] > 0) & (nova > 0)
        if ambos.sum() > 2:
            aris.append(_ari(classes[sorteio][ambos], nova[ambos]))
    por_classe = []
    for c, vs in jac.items():
        m = float(np.mean(vs)) if vs else float("nan")
        por_classe.append({"classe": int(c), "unidades": len(originais[c]), "estabilidade": m,
                           "leitura": ("muito estável" if m >= 0.85 else "estável" if m >= 0.75 else
                                       "padrão incerto" if m >= 0.6 else "frágil" if m >= 0.5 else "se dissolve")})
    return {"classes": por_classe, "ari_medio": float(np.mean(aris)) if aris else float("nan"),
            "numero_de_classes": dict(sorted(Counter(ks).items())), "repeticoes": repeticoes,
            "repeticoes_sem_classes": falhas, "fracao": fracao, "semente": semente}


# ----------------------------------------------------------------------------- fusões

def _vetores(corpus, classes, ativas):
    grupos, tabelas, tamanhos = tabelas_de_perfil(corpus, classes, ativas)
    qui = qui_por_classe(tabelas["ativas"], tamanhos)
    return np.maximum(qui, 0), qui, tamanhos


def _cosseno(a, b):
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    return float(a @ b / (na * nb)) if na and nb else 0.0


def renumerar(classes, grupos):
    """Funde grupos de classes (lista de listas) e renumera 1..k pela ordem da menor classe antiga."""
    classes = np.asarray(classes, dtype=int)
    mapa = {}
    for g in grupos:
        for c in g:
            mapa[c] = min(g)
    novo = np.array([mapa.get(c, c) if c else 0 for c in classes])
    ordem = {c: i + 1 for i, c in enumerate(sorted(set(novo) - {0}))}
    return np.array([ordem.get(c, 0) for c in novo]), {int(a): ordem[mapa.get(a, a)] for a in set(classes) - {0}}


def sugerir_fusoes(corpus, classes, ativas, salto=2.0):
    """Caminho de fusões por semelhança do vocabulário característico.

    Em cada passo, junta as duas classes cujos perfis (qui² positivo de cada forma ativa) têm o
    maior cosseno, e refaz os perfis com a classe fundida. Devolve todos os passos. Como o
    cosseno absoluto depende do corpus, a sugestão não usa um valor fixo: marca como sugeridos os
    passos até o maior salto relativo entre um cosseno e o seguinte, e só se esse salto for de
    pelo menos `salto` vezes (padrão 2; não validado em corpora reais). Sem salto claro, nada é
    sugerido. Cada passo traz também quantas formas ainda distinguem as duas classes (qui² 2×2
    >= 3,84 só entre elas) e o tamanho de cada uma.
    """
    classes = np.asarray(classes, dtype=int)
    atual = classes.copy()
    nomes = {c: [int(c)] for c in sorted(set(classes) - {0})}   # classe atual -> classes originais
    passos = []
    while len(nomes) > 1:
        vet, _, tam = _vetores(corpus, atual, ativas)
        ids = sorted(nomes)
        melhor = None
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                cs = _cosseno(vet[:, a - 1], vet[:, b - 1])
                if melhor is None or cs > melhor[0] + 1e-12:
                    melhor = (cs, a, b)
        cs, a, b = melhor
        so_duas = np.where(np.isin(atual, [a, b]), atual, 0)
        so_duas = np.where(so_duas == a, 1, np.where(so_duas == b, 2, 0))
        _, tab, tam2 = tabelas_de_perfil(corpus, so_duas, ativas)
        distinguem = int((np.abs(qui_por_classe(tab["ativas"], tam2)[:, 0]) >= 3.84).sum())
        passos.append({"passo": len(passos) + 1, "classes_originais_a": list(nomes[a]),
                       "classes_originais_b": list(nomes[b]), "cosseno": cs, "formas_que_distinguem": distinguem,
                       "unidades_a": int(tam[a - 1]), "unidades_b": int(tam[b - 1]),
                       "sugerida": False})
        nomes[a] = nomes[a] + nomes[b]
        del nomes[b]
        atual = np.where(atual == b, a, atual)
        # renumera para manter 1..k
        ordem = {c: i + 1 for i, c in enumerate(sorted(set(atual) - {0}))}
        atual = np.array([ordem.get(c, 0) for c in atual])
        nomes = {ordem[c]: v for c, v in nomes.items()}
    cos = [max(p["cosseno"], 0.01) for p in passos]   # abaixo de 0,01 já não há parentesco; evita razões infladas
    razoes = [(cos[i] / cos[i + 1], i) for i in range(len(cos) - 1)]
    if razoes:
        r, i = max(razoes)
        if r >= salto:
            for p in passos[:i + 1]:
                p["sugerida"] = True
    return passos


def grupos_sugeridos(passos):
    """Lista de grupos de classes originais a fundir, segundo os passos marcados como sugeridos."""
    grupos = []
    for p in passos:
        if not p["sugerida"]:
            break           # os cossenos só diminuem a partir daqui
        a, b = set(p["classes_originais_a"]), set(p["classes_originais_b"])
        dentro = [g for g in grupos if g & (a | b)]
        novo = set(a | b).union(*dentro) if dentro else set(a | b)
        grupos = [g for g in grupos if not (g & novo)] + [novo]
    return [sorted(g) for g in sorted(grupos, key=min)]


# ----------------------------------------------------------------------------- associação com variáveis

def classe_do_texto(corpus, classes):
    """Classe de cada texto: a mais frequente entre os seus segmentos classificados (empate: a menor).

    Segmentos do mesmo texto não são independentes; contar cada texto uma vez evita inflar o qui².
    """
    por_texto = {}
    for (t, _), c in zip(corpus.segmentos, classes):
        if c:
            por_texto.setdefault(t, Counter())[int(c)] += 1
    return {t: min(cs, key=lambda c: (-cs[c], c)) for t, cs in por_texto.items()}


def associacoes(corpus, classes, variaveis=None, minimo_por_celula=1):
    """Classe × variável, com um texto contado uma vez.

    Por variável: qui² global (r×c), V de Cramér e aviso se muitas células esperadas < 5.
    Por classe × modalidade: tabela 2×2, qui², φ com sinal, razão de presença e p (exato de Fisher
    quando o esperado é menor que 5). Os p de todas as células de todas as variáveis entram numa
    só correção de Benjamini-Hochberg (q); leia q, não p.
    """
    cls = classe_do_texto(corpus, classes)
    textos = sorted(cls)
    if variaveis is None:
        variaveis = sorted({v for t in textos for v in corpus.textos[t].variaveis})
    ks = sorted(set(cls.values()))
    globais, celulas = [], []
    for v in variaveis:
        usados = [t for t in textos if v in corpus.textos[t].variaveis]
        mods = sorted({corpus.textos[t].variaveis[v] for t in usados})
        if len(usados) < 10 or len(mods) < 2 or len(ks) < 2:
            continue
        tab = np.zeros((len(ks), len(mods)))
        for t in usados:
            tab[ks.index(cls[t]), mods.index(corpus.textos[t].variaveis[v])] += 1
        n = tab.sum()
        esp = tab.sum(1, keepdims=True) * tab.sum(0, keepdims=True) / n
        qui = float(((tab - esp) ** 2 / np.where(esp > 0, esp, 1)).sum())
        gl = (len(ks) - 1) * (len(mods) - 1)
        globais.append({"variavel": v, "textos": int(n), "qui2": qui, "gl": gl, "p": _p_qui_gl(qui, gl),
                        "v_de_cramer": math.sqrt(qui / (n * min(len(ks) - 1, len(mods) - 1))),
                        "celulas_esperado_menor_5": float((esp < 5).mean())})
        for i, k in enumerate(ks):
            for j, m in enumerate(mods):
                a = tab[i, j]; b = tab[i].sum() - a; c = tab[:, j].sum() - a; d = n - a - b - c
                if a + c < minimo_por_celula:
                    continue
                desvio = a * d - b * c
                den = (a + b) * (c + d) * (a + c) * (b + d)
                q2 = n * desvio ** 2 / den if den > 0 else 0.0
                esperado_min = min((a + b) * (a + c), (a + b) * (b + d), (c + d) * (a + c), (c + d) * (b + d)) / n
                exato = esperado_min < 5
                p = _fisher_bicaudal(int(a), int(b), int(c), int(d)) if exato else p_qui(q2)
                celulas.append({"variavel": v, "modalidade": m, "classe": int(k), "na_classe": int(a),
                                "textos_da_classe": int(a + b), "textos_da_modalidade": int(a + c),
                                "percentual_na_classe": 100 * a / (a + b), "percentual_no_total": 100 * (a + c) / n,
                                "razao": (a / (a + b)) / ((a + c) / n) if a + c else float("nan"),
                                "qui2": q2 if desvio >= 0 else -q2,
                                "phi": math.copysign(math.sqrt(q2 / n), desvio), "p": p,
                                "teste": "exato de Fisher" if exato else "qui²"})
    q = benjamini_hochberg([c["p"] for c in celulas])
    for c, qi in zip(celulas, q):
        c["q"] = float(qi)
    qg = benjamini_hochberg([g["p"] for g in globais])
    for g, qi in zip(globais, qg):
        g["q"] = float(qi)
    return {"globais": globais, "celulas": celulas, "textos": len(textos), "classes": ks}


def tendencias(corpus, classes, variaveis=None):
    """Tendência linear da presença de cada classe numa variável numérica (ano, idade, ordem).

    Teste de Cochran-Armitage (Cochran, 1954; Armitage, 1955), com os valores da variável como
    escores, sobre textos (um por texto). Só entram variáveis cujas modalidades são todas números e
    que têm três ou mais valores distintos. q: Benjamini-Hochberg entre as classes da variável.
    """
    cls = classe_do_texto(corpus, classes)
    textos = sorted(cls)
    if variaveis is None:
        variaveis = sorted({v for t in textos for v in corpus.textos[t].variaveis})
    ks = sorted(set(cls.values()))
    saida = []
    for v in variaveis:
        usados = [t for t in textos if v in corpus.textos[t].variaveis]
        try:
            valores = {t: float(str(corpus.textos[t].variaveis[v]).replace(",", ".")) for t in usados}
        except ValueError:
            continue
        niveis = sorted(set(valores.values()))
        if len(niveis) < 3 or len(usados) < 20:
            continue
        nj = np.array([sum(1 for t in usados if valores[t] == s) for s in niveis], dtype=float)
        s = np.array(niveis)
        N = nj.sum()
        linhas = []
        for k in ks:
            xj = np.array([sum(1 for t in usados if valores[t] == lv and cls[t] == k) for lv in niveis], dtype=float)
            X = xj.sum()
            ph = X / N
            var = ph * (1 - ph) * ((nj * s ** 2).sum() - (nj * s).sum() ** 2 / N)
            T = float((s * (xj - nj * ph)).sum())
            z = T / math.sqrt(var) if var > 0 else 0.0
            linhas.append({"variavel": v, "classe": int(k), "z": z, "p": math.erfc(abs(z) / math.sqrt(2)),
                           "sentido": "cresce" if z > 0 else "diminui" if z < 0 else "estável",
                           "percentual_por_valor": {float(lv): round(100 * a / b, 1) if b else None
                                                    for lv, a, b in zip(niveis, xj, nj)}})
        for l, q in zip(linhas, benjamini_hochberg([l["p"] for l in linhas])):
            l["q"] = float(q)
        saida += linhas
    return saida


# ----------------------------------------------------------------------------- relatório

REFERENCIAS = {
    "reinert": "Reinert, M. (1983). Une méthode de classification descendante hiérarchique: application à l'analyse "
               "lexicale par contexte. Les Cahiers de l'Analyse des Données, 8(2), 187–198.",
    "hennig": "Hennig, C. (2007). Cluster-wise assessment of cluster stability. Computational Statistics & Data "
              "Analysis, 52(1), 258–271.",
    "bh": "Benjamini, Y., & Hochberg, Y. (1995). Controlling the false discovery rate: a practical and powerful "
          "approach to multiple testing. Journal of the Royal Statistical Society B, 57(1), 289–300.",
    "armitage": "Armitage, P. (1955). Tests for linear trends in proportions and frequencies. Biometrics, 11(3), 375–386.",
}


def _f(x, c=2):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{c}f}".replace(".", ",")


def relatorio_metodologico(res, extras, diario, titulo="Relatório metodológico"):
    """Texto em Markdown, em português, com o que foi feito e o que não foi verificado."""
    c = res["corpus"]
    aj = res.get("ajustes") or {}
    n_textos = len(c.textos)
    classes = np.asarray(res["classes"])
    k = len(set(classes) - {0})
    L = [f"# {titulo}", "",
         "Gerado automaticamente pelo LexWorlds. Descreve o que foi feito neste projeto; confira os números "
         "no material de apoio (`.csv`) e o diário (`diario.jsonl`) antes de citar.", "",
         "## Corpus e preparo", "",
         f"- {n_textos} textos, {len(c.segmentos)} segmentos de cerca de {aj.get('tamanho_segmento', 40)} palavras, "
         f"{c.ocorrencias()} ocorrências, {len(c.lemas)} formas distintas depois da lematização"
         f"{'' if c.lematizado else ' (sem lematização)'}.",
         f"- Formas ativas na classificação: {len(res['ativas'])} (presentes em pelo menos 3 segmentos).",
         f"- Impressão digital da divisão do texto: `{assinatura_corpus(c)}` (muda se o corpus preparado mudar).", ""]
    unidade = "textos inteiros" if aj.get("classificacao") == "textos" else "segmentos"
    L += ["## Classificação", "",
          f"- Classificação hierárquica descendente de Reinert (1983) sobre {unidade}: "
          f"{extras.get('k_original', k)} classes na classificação original"
          + (f" e {k} depois da fusão" if extras.get("fundidas") else "")
          + f"; {100 * (classes > 0).mean():.0f}% dos segmentos classificados.",
          f"- Teto de {aj.get('divisoes', 9)} divisões; uma divisão só é aceita se supera as obtidas em "
          "versões aleatorizadas do mesmo grupo (teste por permutação, semente fixa).", ""]
    e = extras.get("estabilidade")
    if e:
        L += ["## Estabilidade das classes", "",
              f"Reamostragem de {e['fracao']:.0%} das unidades, {e['repeticoes']} repetições, semente {e['semente']} "
              f"(Hennig, 2007), sobre a classificação original (antes de qualquer fusão). Concordância média com a classificação original (ARI): {_f(e['ari_medio'])}. "
              f"Número de classes nas repetições: "
              + ", ".join(f"{a} classes em {b}" for a, b in e["numero_de_classes"].items()) + ".", "",
              "| Classe | Unidades | Estabilidade | Leitura |", "|---|---|---|---|"]
        L += [f"| {x['classe']} | {x['unidades']} | {_f(x['estabilidade'])} | {x['leitura']} |" for x in e["classes"]]
        L += ["", "Leitura de Hennig: abaixo de 0,50 a classe se dissolve; 0,60–0,75 é padrão incerto; acima de 0,85, muito estável.", ""]
    if extras.get("fusoes"):
        L += ["## Fusões de classes", ""]
        for p in extras["fusoes"]:
            L.append(f"- Passo {p['passo']}: classes {p['classes_originais_a']} e {p['classes_originais_b']} "
                     f"(cosseno dos perfis {_f(p['cosseno'])}; {p['formas_que_distinguem']} formas ainda as distinguem)"
                     f"{' — sugerida' if p['sugerida'] else ''}.")
        L.append("")
    if extras.get("fundidas"):
        L += [f"**Fusão aplicada:** {extras['fundidas']['descricao']}. Resultados posteriores usam a partição fundida.", ""]
    a = extras.get("associacoes")
    if a and a["globais"]:
        L += ["## Associação das classes com as variáveis", "",
              f"Cada texto conta uma vez (classe mais frequente entre os seus segmentos); {a['textos']} textos classificados. "
              "Os p de todas as células passam por uma só correção de Benjamini e Hochberg (1995); use q, não p.", "",
              "| Variável | Textos | qui² | gl | p | q | V de Cramér | Células com esperado < 5 |", "|---|---|---|---|---|---|---|---|"]
        L += [f"| {g['variavel']} | {g['textos']} | {_f(g['qui2'])} | {g['gl']} | {_f(g['p'], 4)} | {_f(g['q'], 4)} | "
              f"{_f(g['v_de_cramer'])} | {g['celulas_esperado_menor_5']:.0%} |" for g in a["globais"]]
        sig = sorted((x for x in a["celulas"] if x["q"] < 0.05), key=lambda x: x["q"])
        L += ["", f"Células com q < 0,05: {len(sig)} de {len(a['celulas'])}.", ""]
        if sig:
            L += ["| Classe | Variável = modalidade | % na classe | % no total | φ | q |", "|---|---|---|---|---|---|"]
            L += [f"| {x['classe']} | {x['variavel']} = {x['modalidade']} | {_f(x['percentual_na_classe'], 1)} | "
                  f"{_f(x['percentual_no_total'], 1)} | {_f(x['phi'])} | {_f(x['q'], 4)} |" for x in sig[:40]]
            L.append("")
    t = [x for x in extras.get("tendencias", []) if x["q"] < 0.05]
    if extras.get("tendencias"):
        L += ["## Tendência no tempo", "",
              "Teste de tendência de Cochran-Armitage (Armitage, 1955), um texto por unidade, q por Benjamini-Hochberg dentro da variável.", ""]
        L += [f"- Classe {x['classe']} {x['sentido']} com {x['variavel']} (z = {_f(x['z'])}; q = {_f(x['q'], 4)})." for x in t] or \
             ["- Nenhuma classe com q < 0,05."]
        L.append("")
    L += ["## O que não foi verificado", "",
          "- A divisão em classes é uma leitura do vocabulário, não prova de que os temas existem; confira os trechos característicos de cada classe.",
          "- Os limiares de fusão (salto de 2 vezes no cosseno) e de estabilidade foram vistos só em dados simulados.",
          "- Associações descrevem os textos analisados; não generalizam sem uma amostra planejada para isso.", "",
          "## Diário das decisões", ""]
    for d in diario:
        L.append(f"- {d['quando']} · **{d['etapa']}** · {d['acao']}")
    L += ["", "## Referências", ""] + [f"- {REFERENCIAS[k]}" for k in ("reinert", "hennig", "bh", "armitage")]
    L += ["", "*Confira as referências antes de publicar.*", ""]
    return "\n".join(L)

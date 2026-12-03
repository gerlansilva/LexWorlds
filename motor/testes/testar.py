"""Testes dos módulos (sem pytest): python testes/testar.py [--tempos]. Sai com 1 se algo falhar.

scipy, se instalado, serve só de conferência independente aqui.
"""
import math
import os
import sys
import tempfile
import time
import traceback
import zipfile
from fractions import Fraction

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chd import chd  # noqa: E402
from estatisticas import (afc, especificidade, especificidades, estatisticas, p_qui,  # noqa: E402
                          partes_do_corpus, perfis, qui_por_classe, segmentos_caracteristicos,
                          tabela_lexical, tabelas_de_perfil)
from importar import ler_odt  # noqa: E402
from preparo import (CHAVES, Corpus, Texto, ler_corpus_marcado, preparar, recortar,  # noqa: E402
                     unidades_de_texto)
from similitude import (arvore_maxima, comunidades, ligacoes_empatadas,  # noqa: E402
                        matriz_similaridade, similitude, similitude_de_matriz)
from tabelas import (QUADRANTES, cruzamento, frequencias, frequencias_multiplas,  # noqa: E402
                     indicadoras, numero_de_ordem, prototipica)

try:
    from scipy import stats
    from scipy.sparse.csgraph import minimum_spanning_tree
except ImportError:
    stats = None
    print("aviso: sem scipy, as conferências com ele são puladas")


def perto(a, b, tol=1e-8):
    assert np.allclose(a, b, rtol=tol, atol=tol), f"{a} != {b}"


def erro(funcao, *args, **kw):
    try:
        funcao(*args, **kw)
    except ValueError:
        return
    raise AssertionError(f"{funcao.__name__} deveria levantar ValueError")


def plantadas(k=4, por_classe=100, proprias=15, comuns=20, semente=1):
    """por_classe: um tamanho para todas ou a lista dos tamanhos."""
    rng = np.random.default_rng(semente)
    tamanhos = [por_classe] * k if isinstance(por_classe, int) else por_classe
    k = len(tamanhos)
    verdade = rng.permutation(np.repeat(np.arange(k), tamanhos))
    x = np.zeros((len(verdade), k * proprias + comuns), dtype=np.int8)
    for i, c in enumerate(verdade):
        x[i, c * proprias + rng.choice(proprias, 6, replace=False)] = 1
        x[i, k * proprias + rng.choice(comuns, 4, replace=False)] = 1
    return x, verdade


def mesma_particao(a, b):
    pares = set(zip(a.tolist(), b.tolist()))
    return len(pares) == len(set(a.tolist())) == len(set(b.tolist()))


def folhas(no):
    if isinstance(no, int):
        return [no]
    assert len(no) == 2
    return folhas(no[0]) + folhas(no[1])


# ---------- preparo ----------

class Lexico:
    chamadas = 0

    def buscar(self, formas):
        self.chamadas += 1
        base = {"casas": ["casa", "nom"], "casa": ["casa", "nom"], "a": ["o", "art_def"],
                "são": ["ser", "ver_sup"], "bonitas": ["bonito", "adj"]}
        return {f: base[f] for f in formas if f in base}


def teste_preparo_limpeza_e_lemas():
    lexico = Lexico()
    c = preparar([Texto("A casa-grande d'ouro: casas são BONITAS, 2024! snake_case")], lexico)
    assert lexico.chamadas == 1
    assert c.segmentos == [(0, "a casa grande d ouro casas são bonitas 2024 snake case")]
    assert c.formas["casas"] == ["casa", "nom", 1]
    assert c.lemas["casa"] == {"formas": ["casa", "casas"], "classe": "nom", "freq": 2}
    assert c.formas["2024"][1] == "num" and c.formas["grande"][1] == "nr"
    assert c.conhecidas == {"a", "casa", "casas", "são", "bonitas"}
    assert c.ocorrencias() == 11
    assert c.tipo("casa") == 1 and c.tipo("o") == 2 and c.tipo("casa", chaves={}) == 0
    c2 = preparar([Texto("casas casa casas")], lexico, lematizar=False,
                  correcoes={"casa": {"lema": "lar", "classe": "adj"}})
    assert set(c2.lemas) == {"casa", "casas"} and c2.formas["casa"][1] == "adj"
    c3 = preparar([Texto("casas casa")], lexico, correcoes={"casa": {"lema": "lar"}})
    assert c3.formas["casa"] == ["lar", "nom", 1] and c.chaves == CHAVES and c.chaves is not CHAVES


def teste_preparo_segmentacao():
    palavras = [f"p{i}" for i in range(100)]
    sem = preparar([Texto(" ".join(palavras))], {}, tamanho=20)
    assert " ".join(s for _, s in sem.segmentos).split() == palavras
    assert [len(s.split()) for _, s in sem.segmentos] == [20, 20, 20, 20, 20]
    # forte (após 23) ganha da fraca (após 20), ambas na janela
    texto = list(palavras)
    texto[19] += ","
    texto[22] += "."
    c = preparar([Texto(" ".join(texto)), Texto("fim curto")], {}, tamanho=20)
    assert len(c.segmentos[0][1].split()) == 23
    assert c.segmentos[-1] == (1, "fim curto")
    # nunca sobra um resto minúsculo
    for n in range(1, 130):
        tamanhos = [len(s.split()) for _, s in
                    preparar([Texto(" ".join(palavras[:1] * n))], {}, tamanho=20).segmentos]
        assert sum(tamanhos) == n and max(tamanhos) <= 25 and (n < 10 or min(tamanhos) >= 10)


def teste_preparo_ativas_matriz_recorte_unidades():
    textos = [Texto("b a c b a c", {"v": "1"}, uci=7), Texto("b a d", {"v": "1"}, uci=7),
              Texto("e e e c", {"v": "2"})]
    c = preparar(textos, {})
    assert c.ativas() == ["a", "b", "c", "e"]
    assert c.ativas(maximo=2) == ["a", "b"]
    m = c.matriz(["a", "e", "nada"])
    assert m.dtype == np.int8 and m.tolist() == [[1, 0, 0], [1, 0, 0], [0, 1, 0]]
    r = recortar(c, [2, 1])
    assert [t for t, _ in r.segmentos] == [0, 1] and len(r.textos) == 2
    assert r.lemas["a"]["freq"] == 1 and r.formas["e"][2] == 3
    r = recortar(c, [2])
    assert r.segmentos == [(0, "e e e c")] and set(r.formas) == {"e", "c"}
    u, de_cada = unidades_de_texto(c)
    assert de_cada == [0, 0, 1] and len(u.segmentos) == 2
    assert u.segmentos[0] == (0, "b a c b a c b a d") and u.textos[0].variaveis == {"v": "1"}
    assert u.ocorrencias() == c.ocorrencias()


def teste_preparo_corpus_marcado():
    t = ler_corpus_marcado("﻿**** *sexo_f *ano_do_curso_2\nlinha um\nlinha dois\n"
                           "**** *sexo_m\n-*tema_a\nx\n-*tema_b\ny\n")
    assert [x.uci for x in t] == [0, 1, 1]
    assert t[0].variaveis == {"sexo": "f", "ano": "do_curso_2"}
    assert [x.tematica for x in t] == ["", "-*tema_a", "-*tema_b"]
    assert t[0].conteudo == "linha um\nlinha dois"
    erro(ler_corpus_marcado, "solto\n**** *a_1\nx")


# ---------- chd ----------

def teste_chd_classes_plantadas():
    for k, semente in [(2, 0), (3, 1), (4, 2), (5, 3)]:
        x, verdade = plantadas(k, semente=semente)
        arvore = []
        classes, total, minimo = chd(x, divisoes=k - 1, dendro=arvore)
        assert total == k and (classes > 0).all(), (k, total, np.bincount(classes))
        assert mesma_particao(classes, verdade), (k, np.bincount(classes))
        assert folhas(arvore[0]) == list(range(1, k + 1))
        assert minimo == max(2, len(x) // (2 * k))
        assert np.array_equal(classes, chd(x, divisoes=k - 1)[0])


def pureza(classes, verdade):
    """Fração das unidades classificadas que está na classe plantada majoritária da sua classe."""
    certas = sum(np.bincount(verdade[classes == j]).max() for j in range(1, classes.max() + 1))
    return certas / (classes > 0).sum()


def teste_chd_parada_com_teto_padrao():
    """Com divisoes=9, classes plantadas com ruído (balanceadas ou não) não são fragmentadas."""
    for tamanhos in ([300, 300], [200] * 3, [150] * 4, [100] * 6, [400, 300, 200, 150],
                     [600, 150, 100]):
        for semente in range(3):
            x, verdade = plantadas(por_classe=tamanhos, proprias=40, comuns=100, semente=semente)
            rng = np.random.default_rng(1000 + semente)
            x[rng.random(x.shape) < 0.005] = 1  # ruído
            classes, total, _ = chd(x)
            assert total == len(tamanhos), (tamanhos, semente, total)
            assert (classes > 0).all() and pureza(classes, verdade) > 0.98, (tamanhos, semente)
            assert np.array_equal(classes, chd(x)[0])
    assert chd(x, permutacoes=0)[1] > total  # sem o teste, fragmenta


def ruido(semente, tipo, n=600, m=120):
    rng = np.random.default_rng(semente)
    p = np.full(m, 0.08) if tipo == "uniforme" else np.minimum(0.6, 3 / np.arange(3, m + 3) ** 0.9)
    if tipo == "tamanhos":
        p = np.minimum(0.9, p * rng.choice([0.4, 1, 2], (n, 1)))
    x = (rng.random((n, m)) < p).astype(np.int8)
    if tipo == "densas":
        x[:, :3] = 1
        x[:, 3:6] = rng.random((n, 3)) < 0.8
    return x


def teste_chd_ruido_puro():
    for tipo in ("uniforme", "zipf", "tamanhos", "densas"):
        for semente in range(5):
            try:
                total = chd(ruido(semente, tipo))[1]
            except ValueError as e:
                assert "Não há classes distintas" in str(e), e
            else:
                raise AssertionError(f"ruído {tipo} {semente} gerou {total} classes")


def teste_chd_aleatorizacao_preserva_margens():
    from chd import _permutar
    x = ruido(7, "densas")
    lin, col = np.nonzero(x)
    l, c = _permutar(lin, col, np.random.default_rng(0))
    assert len(set(zip(l.tolist(), c.tolist()))) == len(l) and (np.diff(l) >= 0).all()
    assert len(l) >= 0.995 * len(lin)
    assert np.abs(np.bincount(c) - x.sum(0)).sum() <= 0.005 * len(lin)
    assert np.abs(np.bincount(l) - x.sum(1)).mean() < 1  # só as formas densas variam


def teste_chd_amostra_em_grupo_grande():
    x, verdade = plantadas(por_classe=[3000, 2000, 1000], semente=2)
    classes, total, _ = chd(x)
    assert total == 3 and mesma_particao(classes, verdade), (total, np.bincount(classes))


def teste_chd_limites():
    x, verdade = plantadas(3)
    x = np.vstack([x, np.zeros((2, x.shape[1]), dtype=np.int8)])
    classes = chd(x, divisoes=2)[0]
    assert (classes[-2:] == 0).all() and mesma_particao(classes[:-2], verdade)
    arvore = []
    classes, total, _ = chd(x, mincl=40, dendro=arvore)
    assert total >= 3 and np.bincount(classes)[1:].min() >= 40
    assert folhas(arvore[0]) == list(range(1, total + 1))
    for ruim in (np.zeros((10, 5)), np.ones((10, 5)), np.zeros((0, 3)), np.eye(2)):
        erro(chd, ruim)
    erro(chd, x, mincl=1000)
    # dois blocos sem vocabulário em comum
    b = np.zeros((20, 6), dtype=np.int8)
    b[:10, :3] = 1
    b[10:, 3:] = 1
    b[0, 0] = 0
    b[15, 4] = 0
    assert mesma_particao(chd(b, divisoes=1)[0], np.repeat([0, 1], 10))


def teste_chd_primeiro_fator_e_qui_maximo():
    from chd import _melhor_corte, _primeiro_fator, _qui_dos_grupos, _refinar
    rng = np.random.default_rng(5)
    x = (rng.random((60, 25)) < 0.2).astype(int)
    x[:30, :8] |= (rng.random((30, 8)) < 0.4)
    x = x[x.sum(1) > 0][:, x.sum(0) > 0]
    lin, col = np.nonzero(x)
    r, t = x.sum(1).astype(float), x.sum(0).astype(float)
    fator = _primeiro_fator(lin, col, r, t)
    referencia = afc(x)["linhas"][:, 0]
    assert abs(np.corrcoef(fator, referencia)[0, 1]) > 0.999999

    def qui(lado):
        tabela = np.array([x[lado].sum(0), x[~lado].sum(0)])
        esperado = np.outer(tabela.sum(1), tabela.sum(0)) / tabela.sum()
        return ((tabela - esperado) ** 2 / esperado).sum()

    ordem = np.argsort(fator, kind="stable")
    lado = _melhor_corte(ordem, lin, col, r, t)
    cortes = [qui(np.isin(np.arange(len(r)), ordem[:i])) for i in range(1, len(r))]
    perto(qui(lado), max(cortes))
    perto(_qui_dos_grupos(((x[lado].sum(0) ** 2) / t).sum(), r[lado].sum(), r.sum()), qui(lado))
    antes = qui(lado)
    refinado = _refinar(lado.copy(), lin, col, r, t)
    assert qui(refinado) >= antes - 1e-9
    for i in range(len(r)):  # ótimo local
        outro = refinado.copy()
        outro[i] = not outro[i]
        if 0 < outro.sum() < len(r):
            assert qui(outro) <= qui(refinado) * (1 + 1e-9)


# ---------- estatísticas ----------

def teste_p_e_qui():
    if stats:
        for v in (0, 0.01, 1, 3.841, 10.8, 100, 800):
            perto(p_qui(v), stats.chi2.sf(v, 1), 1e-10)
    perto(p_qui(3.841458820694124), 0.05)
    rng = np.random.default_rng(2)
    tamanhos = np.array([30, 50, 20])
    tabela = np.array([rng.integers(0, t + 1, 15) for t in tamanhos]).T
    tabela[0] = 0
    qui = qui_por_classe(tabela, tamanhos)
    assert (qui[0] == 0).all()
    for i in range(1, 15):
        for k in range(3):
            a = tabela[i, k]
            b = tabela[i].sum() - a
            quatro = np.array([[a, b], [tamanhos[k] - a, 100 - tamanhos[k] - b]])
            esperado = np.outer(quatro.sum(1), quatro.sum(0)) / 100
            valor = ((quatro - esperado) ** 2 / esperado).sum()
            if stats:
                perto(valor, stats.chi2_contingency(quatro, correction=False)[0])
            perto(qui[i, k], valor if a >= esperado[0, 0] else -valor)


def corpus_de_classes():
    textos = []
    rng = np.random.default_rng(3)
    for i in range(120):
        c = i % 3
        palavras = [f"c{c}p{j}" for j in rng.choice(8, 5, replace=False)]
        palavras += [f"z{j}" for j in rng.choice(6, 3, replace=False)] + ["de", "de"]
        textos.append(Texto(" ".join(palavras), {"grupo": "abc"[c], "par": str(i % 2)}))
    return preparar(textos, {"de": ["de", "pre"]}), np.array([i % 3 for i in range(120)])


def teste_perfis():
    corpus, verdade = corpus_de_classes()
    ativas = corpus.ativas()
    classes = chd(corpus.matriz(ativas), divisoes=2)[0]
    assert mesma_particao(classes, verdade)
    classes[0] = 0
    grupos, tabelas, tamanhos = tabelas_de_perfil(corpus, classes, ativas)
    assert tamanhos.sum() == 119 and grupos["suplementares"] == ["de"]
    assert grupos["variaveis"] == ["*grupo_a", "*grupo_b", "*grupo_c", "*par_0", "*par_1"]
    m = corpus.matriz(ativas)
    for k in range(3):
        perto(tabelas["ativas"][:, k], m[classes == k + 1].sum(0))
    p = perfis(corpus, classes, ativas)
    assert [e["classe"] for e in p] == [1, 2, 3]
    perto(sum(e["percentual"] for e in p), 100, 1e-3)
    for e in p:
        linhas = e["perfil"]["ativas"]
        assert len({l[4][:2] for l in linhas}) == 1 and len(linhas) == 8
        assert [l[3] for l in linhas] == sorted((l[3] for l in linhas), reverse=True)
        anti = [l[3] for l in e["antiperfil"]["ativas"]]
        assert anti == sorted(anti) and all(v < -2 for v in anti)
        na, tot, pct, qui, nome, pv = linhas[0]
        assert pct == round(100 * na / tot, 2)
        perto(pv, p_qui(qui), 1e-2)
        assert e["perfil"]["variaveis"][0][4].startswith("*grupo_")
    tipicos = segmentos_caracteristicos(corpus, classes, p, quantos=5)
    for e in p:
        lista = tipicos[e["classe"]]
        assert len(lista) == 5 and all(classes[i] == e["classe"] for i, _ in lista)
        i, nota = lista[0]
        pesos = {l[4]: l[3] for l in e["perfil"]["ativas"]}
        perto(nota, sum(pesos.get(w, 0) for w in set(corpus.segmentos[i][1].split())))


def teste_estatisticas_gerais():
    c = preparar([Texto("a a a b de de"), Texto("c b")], {"de": ["de", "pre"]})
    e = estatisticas(c)
    assert (e["textos"], e["segmentos"], e["ocorrencias"], e["formas"], e["hapax"]) == (2, 2, 8, 4, 1)
    perto([e["hapax_pct_ocorrencias"], e["hapax_pct_formas"], e["media_ocorrencias_por_texto"]],
          [12.5, 25, 4])
    assert e["tamanho_dos_segmentos"] == [6, 2]
    assert e["todas"][0] == ("a", 3, "nr") and e["suplementares"] == [("de", 2, "pre")]
    assert [x[0] for x in e["ativas"]] == ["a", "b", "c"]


def teste_afc():
    t = np.array([[20, 5, 3, 8], [4, 18, 6, 2], [3, 7, 22, 5], [9, 9, 9, 9], [1, 2, 3, 14.]])
    a = afc(t, suplementares=t[:2] * 3)
    k, n = 3, t.sum()
    lam, f, g = a["autovalores"], a["linhas"], a["colunas"]
    r, c = t.sum(1) / n, t.sum(0) / n
    assert f.shape == (5, k) and g.shape == (4, k)
    if stats:
        perto(lam.sum(), stats.chi2_contingency(t, correction=False)[0] / n)
    # autovalores conferidos por outra conta: S = D_r^-1 P D_c^-1 P'
    s = (t / n / r[:, None]) @ (t / n / c).T
    perto(np.sort(np.linalg.eigvals(s).real)[::-1][1:4], lam)
    perto(r @ f, 0)
    perto(f.T @ np.diag(r) @ f, np.diag(lam))
    perto(g.T @ np.diag(c) @ g, np.diag(lam))
    perto(np.outer(r, c) * (1 + (f / np.sqrt(lam)) @ g.T), t / n)
    perto(f, (t / t.sum(1)[:, None]) @ g / np.sqrt(lam))
    perto(a["contrib_linhas"], r[:, None] * f ** 2 / lam)
    perto(a["contrib_colunas"].sum(0), 1)
    perto(a["cos2_linhas"].sum(1)[[0, 1, 2, 4]], 1)
    perto(a["cos2_colunas"].sum(1), 1)
    perto(a["percentual"].sum(), 100)
    perto(a["suplementares"], f[:2])
    for j in range(k):
        assert g[np.argmax(np.abs(g[:, j])), j] > 0
    assert afc([[5, 1], [1, 5]])["colunas"][0, 0] > 0
    erro(afc, [[1, 0], [2, 0]])
    erro(afc, [[1, 2], [0, 0]])
    erro(afc, [[1, 2]])


def teste_especificidade():
    def exata(f, k, n, total):
        def prob(x):
            return Fraction(math.comb(k, x) * math.comb(total - k, n - x), math.comb(total, n))
        if f * total == k * n:
            return 0.0
        if f * total > k * n:
            return -math.log10(sum(prob(x) for x in range(f, min(k, n) + 1)))
        return math.log10(sum(prob(x) for x in range(max(0, n - total + k), f + 1)))

    for total, k, n in [(50, 10, 20), (200, 37, 90), (31, 25, 20)]:
        for f in range(max(0, n - total + k), min(k, n) + 1):
            perto(especificidade(f, k, n, total), exata(f, k, n, total))
    if stats:
        for f, k, n, total in [(900, 5000, 100000, 1000000), (100, 5000, 100000, 1000000),
                               (60000, 200000, 3000000, 20000000), (400, 500, 1000, 100000)]:
            h = stats.hypergeom(total, k, n)
            valor = especificidade(f, k, n, total)
            esperado = -h.logsf(f - 1) if f > k * n / total else h.logcdf(f)
            perto(valor, esperado / math.log(10), 1e-5)
    assert math.isfinite(especificidade(5000, 5000, 5000, 100000000))
    erro(especificidade, 5, 3, 10, 20)


def teste_especificidades_e_tabela_lexical():
    textos = [Texto("a a a a b de", {"g": "y"}), Texto("b b b c de", {"g": "x"}), Texto("a a a")]
    c = preparar(textos, {"de": ["de", "pre"]})
    assert partes_do_corpus(c, "g") == {"x": {1}, "y": {0}}
    e = especificidades(c, "g", minimo=2)
    assert e["modalidades"] == ["x", "y"] and e["formas"]["linhas"] == ["a", "b", "de"]
    assert e["formas"]["efetivos"].tolist() == [[0, 4], [3, 1], [1, 1]]
    perto(e["formas"]["escores"][0, 1], especificidade(4, 4, 6, 11))
    perto(e["formas"]["por_mil"][0, 1], 4000 / 6)
    assert e["classes_gramaticais"]["linhas"] == ["nr", "pre"]
    assert e["classes_gramaticais"]["efetivos"].tolist() == [[4, 5], [1, 1]]
    lemas, tabela = tabela_lexical(c, partes_do_corpus(c, "g"), minimo=2)
    assert lemas == ["a", "b", "de"] and tabela.tolist() == [[0, 4], [3, 1], [1, 1]]
    assert tabela_lexical(c, {"t": {0, 1, 2}}, minimo=2, tipos=(2,))[1].tolist() == [[2]]
    erro(especificidades, c, "nao_existe")


# ---------- similitude ----------

def teste_similitude():
    rng = np.random.default_rng(4)
    x = (rng.random((50, 12)) < 0.3).astype(int)
    cooc = matriz_similaridade(x)
    jac = matriz_similaridade(x, "jaccard")
    perto(cooc[1, 2], (x[:, 1] & x[:, 2]).sum())
    perto(jac[1, 2], (x[:, 1] & x[:, 2]).sum() / (x[:, 1] | x[:, 2]).sum())
    assert not np.diag(cooc).any() and not np.diag(jac).any()
    for s in (cooc, jac):
        arvore = arvore_maxima(s)
        assert len(arvore) == 11 and all(i < j and p > 0 for i, j, p in arvore)
        if stats:
            inversa = np.where(s > 0, 10000 - s, 0)
            minima = minimum_spanning_tree(inversa).toarray()
            perto(sum(p for _, _, p in arvore), sum(10000 - v for v in minima[minima > 0]))
    triangulo = np.ones((3, 3)) - np.eye(3)
    assert ligacoes_empatadas(triangulo, arvore_maxima(triangulo)) == 1
    s = np.array([[0, 3, 1], [3, 0, 2], [1, 2, 0.]])
    assert ligacoes_empatadas(s, arvore_maxima(s)) == 0
    duas = [(0, 1, 5), (1, 2, 5), (0, 2, 5), (3, 4, 5), (4, 5, 5), (3, 5, 5), (2, 3, 1)]
    assert comunidades(7, duas) == [0, 0, 0, 1, 1, 1, 2]
    assert comunidades(3, []) == [0, 1, 2]


def teste_similitude_de_matriz_e_corpus():
    x = np.zeros((10, 4), dtype=int)
    x[:, 0] = 1
    x[:6, 1] = 1
    x[:5, 2] = 1
    x[9, 3] = 1
    r = similitude_de_matriz("abcd", x)
    assert r["formas"] == list("abcd") and r["quase_sempre_presentes"] == ["a"]
    assert r["segmentos_com_a_forma"].tolist() == [10, 6, 5, 1]
    assert r["total_disponivel"] == 4 and len(r["arestas"]) == 3
    r = similitude_de_matriz("dbca", x[:, [3, 1, 2, 0]], limiar=1, disponiveis=9)
    assert r["formas"] == list("bca") and r["total_disponivel"] == 9
    assert r["matriz"].shape == (3, 3) and len(r["comunidades"]) == 3
    assert all(0 <= i < j < 3 and p > 1 for i, j, p in r["arestas"])
    corpus, _ = corpus_de_classes()
    r = similitude(corpus, maximo=5, retirar=["z0"])
    assert len(r["formas"]) == 5 and "z0" not in r["formas"] and "de" not in r["formas"]
    assert r["total_disponivel"] == len(corpus.ativas()) - 1


# ---------- tabelas ----------

def teste_numero_e_prototipica():
    for entrada, saida in [(1, 1), ("1.0", 1), ("1,0", 1), ("1º", 1), ("2ª", 2), ("3o", 3),
                           ("", None), ("x", None), (None, None), (float("nan"), None)]:
        assert numero_de_ordem(entrada) == saida, entrada
    ev = ([[("Casa.", None), ("", None), ("lar", None)]] * 4
          + [[("amor", 1), ("paz", "2º"), ("raro", 3)]] * 2
          + [[("casa", 1), (" CASA ", 3)]])
    r = prototipica(ev)
    assert r["respondentes"] == 7 and r["fora_pela_frequencia"] == 0
    assert r["itens"][0] == ("casa", 5, 1.0)
    perto(r["limite_frequencia"], (5 + 4 + 2 + 2 + 2) / 5)
    perto(r["limite_ordem"], (5 + 8 + 2 + 4 + 6) / 15)
    assert set(r["quadrantes"]) == set(QUADRANTES)
    assert [x[0] for x in r["quadrantes"]["nucleo"]] == ["casa"]
    assert [x[0] for x in r["quadrantes"]["primeira"]] == ["lar"]
    assert [x[0] for x in r["quadrantes"]["contraste"]] == ["amor"]
    assert [x[0] for x in r["quadrantes"]["segunda"]] == ["paz", "raro"]
    assert prototipica(ev, minimo=4, lim_freq=5, lim_ordem=3)["fora_pela_frequencia"] == 3
    erro(prototipica, [[("a", "primeiro")]])
    erro(prototipica, ev, minimo=100)


def teste_frequencias_e_cruzamento():
    f = frequencias({"q": ["s", "n", "s", "", None]})["q"]
    assert [(r, n) for r, n, _ in f] == [("s", 2), ("n", 1)]
    perto(f[0][2], 200 / 3)
    rng = np.random.default_rng(6)
    for niveis_a, niveis_b, n in [(2, 2, 30), (3, 4, 200), (6, 7, 5000)]:
        a = [str(v) for v in rng.integers(0, niveis_a, n)] + ["", "0"]
        b = [str(v) for v in rng.integers(0, niveis_b, n)] + ["0", ""]
        r = cruzamento(a, b)
        assert r["tabela"].sum() == n and r["celulas"] == niveis_a * niveis_b
        if stats:
            qui, p, gl, esperado = stats.chi2_contingency(r["tabela"], correction=False)
            perto([r["qui2"], r["p"], r["gl"]], [qui, p, gl])
            assert r["esperados_menores_que_5"] == (esperado < 5).sum()
            perto(r["v_cramer"], stats.contingency.association(r["tabela"], method="cramer"))
    if stats:
        from tabelas import _p_qui_gl
        for gl in (1, 2, 5, 30, 500):
            for v in (0.1, 1, gl, 2 * gl + 20, 5 * gl + 100):
                perto(_p_qui_gl(v, gl) / stats.chi2.sf(v, gl), 1, 1e-9)
    assert cruzamento(["a", "a"], ["x", "y"]) is None


def teste_indicadoras_e_multiplas():
    nomes, m = indicadoras({"q": ["s", "n", ""], "r": ["1", "1", "1"]})
    assert nomes == ["q=n", "q=s", "r=1"] and m.dtype == np.int8
    assert m.tolist() == [[0, 1, 1], [1, 0, 1], [0, 0, 1]]
    r = frequencias_multiplas({"o1": ["a", "a", ""], "o2": ["b", "", ""]})
    assert [(x, n) for x, n, _, _ in r] == [("a", 2), ("b", 1)]
    perto([r[0][2], r[0][3], r[1][3]], [200 / 3, 100, 50])


# ---------- importar ----------

def teste_odt():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:dc="http://purl.org/dc/elements/1.1/">
<office:body><office:text>
 <text:tracked-changes><text:changed-region><text:deletion><text:p>APAGADO</text:p>
 </text:deletion></text:changed-region></text:tracked-changes>
 <text:h>Título</text:h>
 <text:p>um<text:s text:c="3"/>dois<text:tab/>três<text:line-break/>quatro <text:span>cinco</text:span> seis<office:annotation><dc:creator>X</dc:creator><text:p>COMENTÁRIO</text:p></office:annotation> sete<text:change text:change-id="c1"/>.</text:p>
 <text:list><text:list-item><text:p>item</text:p><text:list><text:list-item><text:p>subitem</text:p>
 </text:list-item></text:list></text:list-item></text:list>
 <table:table><table:table-row><table:table-cell><text:p>c1</text:p></table:table-cell>
 <table:table-cell><text:p>c2</text:p></table:table-cell></table:table-row></table:table>
 <text:p>nota<text:note><text:note-citation>1</text:note-citation><text:note-body><text:p>rodapé</text:p></text:note-body></text:note> aqui</text:p>
</office:text></office:body></office:document-content>"""
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(__file__))) as pasta:
        caminho = os.path.join(pasta, "a.odt")
        with zipfile.ZipFile(caminho, "w") as z:
            z.writestr("content.xml", xml)
        assert ler_odt(caminho) == ("Título\num   dois\ttrês\nquatro cinco seis sete.\n"
                                    "item\nsubitem\nc1\nc2\nnota aqui\nrodapé"), repr(ler_odt(caminho))
        ruim = os.path.join(pasta, "b.odt")
        with open(ruim, "w") as a:
            a.write("nada")
        erro(ler_odt, ruim)


# ---------- tempos ----------

def corpus_sintetico(unidades=20000, formas=3000, por_unidade=20, temas=0, semente=0):
    """Unidades esparsas com frequências de Zipf; temas > 0 dá a cada unidade um vocabulário temático."""
    rng = np.random.default_rng(semente)
    prob = 1 / np.arange(10, formas + 10)
    prob /= prob.sum()
    nomes = np.array([f"f{j}" for j in range(formas)])
    escolhas = rng.choice(formas, (unidades, por_unidade), p=prob)
    if temas:
        tema = rng.integers(0, temas, unidades)
        do_tema = rng.integers(0, formas // temas, (unidades, por_unidade)) * temas + tema[:, None]
        escolhas = np.where(rng.random(escolhas.shape) < 0.35, do_tema % formas, escolhas)
    segmentos = [(0, " ".join(nomes[l])) for l in escolhas]
    contagem = np.bincount(escolhas.ravel(), minlength=formas)
    d = {str(f): [str(f), "nom", int(n)] for f, n in zip(nomes, contagem) if n}
    lemas = {f: {"formas": [f], "classe": "nom", "freq": v[2]} for f, v in d.items()}
    return Corpus([Texto("", {"v": "1"})], segmentos, d, lemas)


def medir_tempos():
    for rotulo, temas in (("sem estrutura", 0), ("com 6 temas", 6)):
        corpus = corpus_sintetico(temas=temas)
        ativas = corpus.ativas()
        matriz = corpus.matriz(ativas)
        t0 = time.perf_counter()
        try:
            classes, total, minimo = chd(matriz)
        except ValueError as e:
            print(f"{rotulo}: chd {time.perf_counter() - t0:.2f} s; {e}")
        else:
            t1 = time.perf_counter()
            perfis(corpus, classes, ativas)
            t2 = time.perf_counter()
            print(f"{rotulo}: {matriz.shape[0]} x {matriz.shape[1]}: chd {t1 - t0:.2f} s, "
                  f"perfis {t2 - t1:.2f} s, total {t2 - t0:.2f} s; {total} classes, "
                  f"mincl {minimo}, sem classe {(classes == 0).sum()}")
        t0 = time.perf_counter()
        r = similitude(corpus, maximo=200)
        print(f"{rotulo}: similitude com {len(r['formas'])} itens: {time.perf_counter() - t0:.2f} s")


if __name__ == "__main__":
    falhas = 0
    testes = [(n, f) for n, f in list(globals().items()) if n.startswith("teste_")]
    for nome, funcao in testes:
        try:
            funcao()
            print("ok   ", nome)
        except Exception:
            falhas += 1
            print("FALHA", nome)
            traceback.print_exc()
    print(f"{len(testes) - falhas}/{len(testes)} testes passaram")
    if "--tempos" in sys.argv:
        medir_tempos()
    sys.exit(1 if falhas else 0)

"""Análise de similitude: índices de coocorrência, árvore máxima e comunidades.

Comunidades: otimização aglomerativa gulosa da modularidade ponderada de Clauset, Newman e Moore
(2004), aplicada às ligações da árvore; empates são resolvidos pela ordem dos nós.
"""
import numpy as np


def matriz_similaridade(presenca, indice="cooc"):
    """Itens × itens a partir de presença unidades × itens; diagonal zero."""
    if indice not in ("cooc", "jaccard"):
        raise ValueError("O índice deve ser 'cooc' ou 'jaccard'.")
    x = (np.asarray(presenca) != 0).astype(float)
    s = x.T @ x
    if indice == "jaccard":
        n = np.diag(s)
        uniao = n[:, None] + n[None, :] - s
        s = np.divide(s, uniao, out=np.zeros_like(s), where=uniao > 0)
    np.fill_diagonal(s, 0)
    return s


def arvore_maxima(S):
    """Floresta geradora máxima (Kruskal): [(i, j, peso)] com i < j e peso > 0."""
    S = np.asarray(S, dtype=float)
    i, j = np.triu_indices(len(S), 1)
    pesos = S[i, j]
    pai = list(range(len(S)))

    def raiz(a):
        while pai[a] != a:
            pai[a] = pai[pai[a]]
            a = pai[a]
        return a

    arestas = []
    for k in np.argsort(-pesos, kind="stable"):  # empates: menor (i, j)
        if pesos[k] <= 0:
            break
        a, b = raiz(i[k]), raiz(j[k])
        if a != b:
            pai[b] = a
            arestas.append((int(i[k]), int(j[k]), float(pesos[k])))
    return arestas


def comunidades(n, arestas):
    """Número (0, 1, ...) da comunidade de cada nó (modularidade, Clauset-Newman-Moore)."""
    total = sum(p for _, _, p in arestas)
    vizinhos = [{} for _ in range(n)]
    grau = [0.0] * n
    for i, j, p in arestas:
        vizinhos[i][j] = vizinhos[i].get(j, 0) + p
        vizinhos[j][i] = vizinhos[j].get(i, 0) + p
        grau[i] += p
        grau[j] += p
    membros = [[i] for i in range(n)]
    while total > 0:
        melhor, par = 1e-12, None
        for a in range(n):
            for b in sorted(vizinhos[a]):
                if b > a:
                    ganho = vizinhos[a][b] / total - grau[a] * grau[b] / (2 * total ** 2)
                    if ganho > melhor + 1e-12:
                        melhor, par = ganho, (a, b)
        if par is None:
            break
        a, b = par
        membros[a] += membros[b]
        membros[b] = []
        grau[a] += grau[b]
        for c, p in vizinhos[b].items():
            del vizinhos[c][b]
            if c != a:
                vizinhos[a][c] = vizinhos[c][a] = vizinhos[a].get(c, 0) + p
        vizinhos[b] = {}
    saida = [0] * n
    grupos = sorted((sorted(m) for m in membros if m), key=lambda m: m[0])
    for numero, grupo in enumerate(grupos):
        for no in grupo:
            saida[no] = numero
    return saida


def ligacoes_empatadas(S, arestas):
    """Pares fora da árvore com peso igual ao menor peso do caminho que os liga na árvore."""
    S = np.asarray(S, dtype=float)
    vizinhos = [[] for _ in range(len(S))]
    for i, j, p in arestas:
        vizinhos[i].append((j, p))
        vizinhos[j].append((i, p))
    na_arvore = {(i, j) for i, j, _ in arestas}
    empates = 0
    for origem in range(len(S)):
        pilha = [(origem, -1, float("inf"))]
        while pilha:
            no, anterior, minimo = pilha.pop()
            if no > origem and (origem, no) not in na_arvore:
                empates += bool(np.isclose(S[origem, no], minimo, rtol=1e-12, atol=0))
            pilha.extend((v, no, min(minimo, p)) for v, p in vizinhos[no] if v != anterior)
    return empates


def similitude_de_matriz(nomes, X, indice="cooc", limiar=0, disponiveis=None):
    """Similitude de uma matriz unidades × itens (0/1)."""
    nomes = list(nomes)
    X = np.asarray(X) != 0
    if X.ndim != 2 or X.shape[1] != len(nomes):
        raise ValueError("A matriz deve ter uma coluna para cada nome.")
    total = len(nomes) if disponiveis is None else disponiveis
    S = matriz_similaridade(X, indice)
    arestas = arvore_maxima(S)
    if limiar > 0:
        arestas = [a for a in arestas if a[2] > limiar]
        ficam = sorted({v for i, j, _ in arestas for v in (i, j)})
        novo = {v: k for k, v in enumerate(ficam)}
        arestas = [(novo[i], novo[j], p) for i, j, p in arestas]
        nomes = [nomes[v] for v in ficam]
        X = X[:, ficam]
        S = S[np.ix_(ficam, ficam)]
    presentes = X.sum(axis=0).astype(int)
    unidades = X.shape[0]
    return {
        "formas": nomes,
        "segmentos_com_a_forma": presentes,
        "matriz": S,
        "arestas": arestas,
        "empates": ligacoes_empatadas(S, arestas),
        "comunidades": comunidades(len(nomes), arestas),
        "indice": indice,
        "total_disponivel": total,
        "quase_sempre_presentes": [f for f, n in zip(nomes, presentes)
                                   if unidades and 10 * n >= 9 * unidades],
    }


def similitude(corpus, maximo=80, minimo=3, indice="cooc", retirar=(), limiar=0):
    """Similitude das formas ativas mais frequentes, com presença por segmento."""
    retirar = set(retirar)
    candidatas = [l for l in corpus.ativas()
                  if corpus.lemas[l]["freq"] >= minimo and l not in retirar]
    nomes = candidatas[:maximo]
    return similitude_de_matriz(nomes, corpus.matriz(nomes), indice, limiar, len(candidatas))

"""Perfis de classes, estatísticas do corpus, análise de correspondências e especificidades."""
import math
from collections import Counter

import numpy as np


def p_qui(x):
    """p de um qui² com 1 grau de liberdade (o sinal é ignorado)."""
    return math.erfc(math.sqrt(abs(x) / 2))


def qui_por_classe(tabela, tamanhos):
    """Qui² 2×2 de cada item em cada classe; negativo se sub-representado, 0 se indefinido."""
    a = np.asarray(tabela, dtype=float)
    tamanhos = np.asarray(tamanhos, dtype=float)
    n = tamanhos.sum()
    b = a.sum(axis=1, keepdims=True) - a
    c = tamanhos - a
    d = n - tamanhos - b
    desvio = a * d - b * c
    denominador = (a + b) * (c + d) * (a + c) * (b + d)
    qui = np.divide(n * desvio ** 2, denominador, out=np.zeros_like(a), where=denominador > 0)
    return np.where(desvio < 0, -qui, qui)


def _por_frequencia(corpus, tipo, minimo=0):
    nomes = [l for l, d in corpus.lemas.items() if d["freq"] >= minimo and corpus.tipo(l) == tipo]
    return sorted(nomes, key=lambda l: (-corpus.lemas[l]["freq"], l))


def tabelas_de_perfil(corpus, classes, ativas):
    """(grupos, tabelas, tamanhos): nº de segmentos de cada classe que contêm cada item."""
    classes = np.asarray(classes, dtype=int)
    if len(classes) != len(corpus.segmentos):
        raise ValueError("É preciso uma classe para cada segmento.")
    k = int(classes.max(initial=0))
    tamanhos = np.bincount(classes, minlength=k + 1)[1:].astype(float)

    def contar(itens, linhas_segmento, colunas_item):
        c = classes[linhas_segmento]
        e = c > 0
        celulas = colunas_item[e] * k + c[e] - 1
        return np.bincount(celulas, minlength=itens * k).reshape(itens, k).astype(float)

    grupos = {"ativas": list(ativas), "suplementares": _por_frequencia(corpus, 2, 3)}
    tabelas = {}
    for nome, lemas in grupos.items():
        tabelas[nome] = contar(len(lemas), *corpus.presencas(lemas))

    grupos["variaveis"] = sorted({f"*{v}_{x}" for t, _ in corpus.segmentos
                                  for v, x in corpus.textos[t].variaveis.items()})
    coluna = {nome: j for j, nome in enumerate(grupos["variaveis"])}
    pares = [(i, coluna[f"*{v}_{x}"]) for i, (t, _) in enumerate(corpus.segmentos)
             for v, x in corpus.textos[t].variaveis.items()]
    pares = np.array(pares, dtype=np.intp).reshape(-1, 2)
    tabelas["variaveis"] = contar(len(coluna), pares[:, 0], pares[:, 1])
    return grupos, tabelas, tamanhos


def perfis(corpus, classes, ativas, limite=3.84):
    """Perfil e antiperfil de cada classe.

    Linha: (na classe, no total classificado, %, qui² com sinal, nome, p).
    """
    grupos, tabelas, tamanhos = tabelas_de_perfil(corpus, classes, ativas)
    total = tamanhos.sum()
    k = len(tamanhos)
    saida = [{"classe": c + 1, "segmentos": int(tamanhos[c]),
              "percentual": round(float(100 * tamanhos[c] / total), 2) if total else 0.0,
              "perfil": {}, "antiperfil": {}} for c in range(k)]
    for grupo, nomes in grupos.items():
        tabela = tabelas[grupo]
        qui = qui_por_classe(tabela, tamanhos)
        somas = tabela.sum(axis=1)
        for c in range(k):
            for chave, sinal in (("perfil", 1), ("antiperfil", -1)):
                escolhidos = np.flatnonzero(sinal * qui[:, c] > limite)
                escolhidos = sorted(escolhidos, key=lambda i: (-sinal * qui[i, c], nomes[i]))
                saida[c][chave][grupo] = [
                    (int(tabela[i, c]), int(somas[i]),
                     round(float(100 * tabela[i, c] / somas[i]), 2) if somas[i] else 0.0,
                     round(float(qui[i, c]), 3), nomes[i], p_qui(float(qui[i, c])))
                    for i in escolhidos]
    return saida


def segmentos_caracteristicos(corpus, classes, perfis, quantos=10):
    """{classe: [(índice do segmento, soma dos qui² das formas ativas do perfil presentes)]}."""
    saida = {}
    for entrada in perfis:
        c = entrada["classe"]
        pesos = {linha[4]: linha[3] for linha in entrada["perfil"]["ativas"]}
        notas = []
        for i, (_, segmento) in enumerate(corpus.segmentos):
            if classes[i] != c:
                continue
            lemas = {corpus.formas[p][0] for p in segmento.split()}
            nota = math.fsum(pesos.get(l, 0) for l in lemas)
            if nota > 0:
                notas.append((i, nota))
        notas.sort(key=lambda x: (-x[1], x[0]))
        saida[c] = notas[:quantos]
    return saida


def estatisticas(corpus):
    """Contagens gerais do corpus e listas de lemas por frequência."""
    ocorrencias = corpus.ocorrencias()
    lemas = len(corpus.lemas)
    hapax = sum(d["freq"] == 1 for d in corpus.lemas.values())
    todas = sorted(((l, d["freq"], d["classe"]) for l, d in corpus.lemas.items()),
                   key=lambda x: (-x[1], x[0]))
    return {
        "textos": len(corpus.textos),
        "segmentos": len(corpus.segmentos),
        "ocorrencias": ocorrencias,
        "formas": lemas,
        "hapax": hapax,
        "hapax_pct_ocorrencias": 100 * hapax / ocorrencias if ocorrencias else 0.0,
        "hapax_pct_formas": 100 * hapax / lemas if lemas else 0.0,
        "media_ocorrencias_por_texto": ocorrencias / len(corpus.textos) if corpus.textos else 0.0,
        "tamanho_dos_segmentos": [len(s.split()) for _, s in corpus.segmentos],
        "todas": todas,
        "ativas": [x for x in todas if corpus.tipo(x[0]) == 1],
        "suplementares": [x for x in todas if corpus.tipo(x[0]) == 2],
    }


def afc(tabela, suplementares=None):
    """Análise de correspondências simples (Benzécri; Greenacre).

    Sinal de cada fator: a coluna de maior coordenada em valor absoluto (a primeira, em caso de
    empate) fica positiva.
    """
    t = np.asarray(tabela, dtype=float)
    if t.ndim != 2 or min(t.shape) < 2:
        raise ValueError("A tabela precisa de pelo menos 2 linhas e 2 colunas.")
    if (t < 0).any() or (t.sum(axis=1) == 0).any() or (t.sum(axis=0) == 0).any():
        raise ValueError("A tabela não pode ter valores negativos nem linha ou coluna zerada.")
    p = t / t.sum()
    r, c = p.sum(axis=1), p.sum(axis=0)
    residuos = (p - np.outer(r, c)) / np.sqrt(np.outer(r, c))
    u, s, vt = np.linalg.svd(residuos, full_matrices=False)
    k = min(t.shape) - 1
    u, s, v = u[:, :k], s[:k], vt[:k].T
    s = np.where(s > 1e-12, s, 0.0)
    colunas = v * s / np.sqrt(c)[:, None]
    for f in range(k):
        referencia = colunas[:, f] if s[f] else v[:, f]
        modulo = np.abs(referencia)
        i = int(np.argmax(modulo >= modulo.max() * (1 - 1e-8)))
        if referencia[i] < 0:
            u[:, f] *= -1
            v[:, f] *= -1
            colunas[:, f] *= -1
    linhas = u * s / np.sqrt(r)[:, None]

    def cos2(coordenadas, perfis_, massas):
        d2 = (((perfis_ - massas) ** 2) / massas).sum(axis=1, keepdims=True)
        return np.divide(coordenadas ** 2, d2, out=np.zeros_like(coordenadas), where=d2 > 1e-20)

    autovalores = s ** 2
    soma = autovalores.sum()
    saida = {
        "autovalores": autovalores,
        "percentual": 100 * autovalores / soma if soma else np.zeros(k),
        "linhas": linhas, "colunas": colunas,
        "massa_linhas": r, "massa_colunas": c,
        "contrib_linhas": u ** 2, "contrib_colunas": v ** 2,
        "cos2_linhas": cos2(linhas, p / r[:, None], c),
        "cos2_colunas": cos2(colunas, (p / c).T, r),
    }
    if suplementares is not None:
        extra = np.atleast_2d(np.asarray(suplementares, dtype=float))
        somas = extra.sum(axis=1, keepdims=True)
        if extra.shape[1] != t.shape[1] or (somas <= 0).any():
            raise ValueError("Linhas suplementares devem ter as mesmas colunas e não ser zeradas.")
        projecao = (extra / somas) @ colunas  # fórmula de transição
        saida["suplementares"] = np.divide(projecao, s, out=np.zeros_like(projecao), where=s > 0)
    return saida


def _log_escolhas(n, k):
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def especificidade(f, total_forma, total_parte, total):
    """Escore de especificidade de Lafon (cauda hipergeométrica em log10, com sinal)."""
    f, total_forma, total_parte, total = map(int, (f, total_forma, total_parte, total))
    menor = max(0, total_parte - (total - total_forma))
    maior = min(total_forma, total_parte)
    if not (0 <= total_forma <= total and 0 <= total_parte <= total and menor <= f <= maior):
        raise ValueError("Contagens incoerentes para a especificidade.")
    desvio = f * total - total_forma * total_parte  # contas inteiras: exatas
    if desvio == 0:
        return 0.0
    passo = 1 if desvio > 0 else -1
    inicial = (_log_escolhas(total_forma, f) + _log_escolhas(total - total_forma, total_parte - f)
               - _log_escolhas(total, total_parte))
    # soma da cauda em relação ao primeiro termo, pela razão entre termos vizinhos
    soma = termo = 1.0
    k = f
    fim = maior if passo > 0 else menor
    resto = total - total_forma - total_parte
    while k != fim:
        if passo > 0:
            razao = (total_forma - k) * (total_parte - k) / ((k + 1) * (resto + k + 1))
        else:
            razao = k * (resto + k) / ((total_forma - k + 1) * (total_parte - k + 1))
        termo *= razao
        soma += termo
        k += passo
        if razao < 1 and termo < soma * 1e-17:
            break
    log10_p = min(0.0, (inicial + math.log(soma)) / math.log(10))
    return (-log10_p if passo > 0 else log10_p) + 0.0


def partes_do_corpus(corpus, variavel):
    """{valor da variável: conjunto de índices de texto}, com os valores ordenados."""
    partes = {}
    for i, texto in enumerate(corpus.textos):
        if variavel in texto.variaveis:
            partes.setdefault(texto.variaveis[variavel], set()).add(i)
    return {v: partes[v] for v in sorted(partes)}


def _contagens_por_parte(corpus, partes):
    """Um Counter de formas para cada parte."""
    de_texto = {}
    for j, textos in enumerate(partes.values()):
        for t in textos:
            de_texto.setdefault(t, []).append(j)
    contagens = [Counter() for _ in partes]
    for t, segmento in corpus.segmentos:
        for j in de_texto.get(t, ()):
            contagens[j].update(segmento.split())
    return contagens


def especificidades(corpus, variavel, minimo=10):
    """Especificidades de lemas e classes gramaticais segundo as modalidades de uma variável."""
    partes = partes_do_corpus(corpus, variavel)
    if not partes:
        raise ValueError(f"Nenhum texto tem a variável '{variavel}'.")
    contagens = _contagens_por_parte(corpus, partes)
    tamanhos = np.array([sum(c.values()) for c in contagens], dtype=int)
    total = int(tamanhos.sum())

    def tabela(chave_da_forma, minimo_, aceita):
        somas = {}
        for j, contagem in enumerate(contagens):
            for forma, n in contagem.items():
                chave = chave_da_forma(forma)
                somas.setdefault(chave, np.zeros(len(partes), dtype=int))[j] += n
        nomes = sorted((x for x, v in somas.items() if v.sum() >= minimo_ and aceita(x)),
                       key=lambda x: (-somas[x].sum(), x))
        efetivos = np.array([somas[x] for x in nomes], dtype=int).reshape(len(nomes), len(partes))
        escores = np.zeros(efetivos.shape)
        for i, linha in enumerate(efetivos):
            for j, f in enumerate(linha):
                escores[i, j] = especificidade(f, linha.sum(), tamanhos[j], total)
        return {"linhas": nomes, "efetivos": efetivos, "escores": escores,
                "por_mil": 1000 * efetivos / np.maximum(tamanhos, 1)}

    return {
        "modalidades": list(partes),
        "formas": tabela(lambda f: corpus.formas[f][0], minimo,
                         lambda l: corpus.tipo(l) in (1, 2)),
        "classes_gramaticais": tabela(lambda f: corpus.formas[f][1], 1, lambda c: True),
    }


def tabela_lexical(corpus, partes, minimo=10, tipos=(1, 2)):
    """(lemas, tabela lemas × partes de ocorrências)."""
    lemas = sorted((l for l, d in corpus.lemas.items()
                    if d["freq"] >= minimo and corpus.tipo(l) in tipos),
                   key=lambda l: (-corpus.lemas[l]["freq"], l))
    linha = {l: i for i, l in enumerate(lemas)}
    tabela = np.zeros((len(lemas), len(partes)), dtype=int)
    for j, contagem in enumerate(_contagens_por_parte(corpus, partes)):
        for forma, n in contagem.items():
            i = linha.get(corpus.formas[forma][0])
            if i is not None:
                tabela[i, j] += n
    return lemas, tabela

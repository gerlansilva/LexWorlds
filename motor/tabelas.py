"""Evocações livres (Vergès, 1992), frequências, cruzamentos e tabelas indicadoras."""
import math
import re
import string
from collections import Counter

import numpy as np

QUADRANTES = {"nucleo": "Zona do núcleo", "primeira": "Primeira periferia",
              "contraste": "Elementos contrastados", "segunda": "Segunda periferia"}

_PONTAS = string.punctuation + string.whitespace + "“”‘’«»…–—¿¡·• "


def numero_de_ordem(v):
    """Ordem de evocação como float (aceita 1, "1,0", "1º", "2ª", "3o"); None se não for número."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v) if math.isfinite(v) else None
    achado = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*[º°ªoa]?\s*", str(v))
    return float(achado[1].replace(",", ".")) if achado else None


def prototipica(evocacoes, minimo=2, lim_freq=None, lim_ordem=None, normalizar=True):
    """Análise prototípica: quadrantes de frequência × ordem média de evocação.

    Uma palavra repetida pelo mesmo respondente conta uma vez, na ordem mais baixa.
    """
    ordens, respondentes = {}, 0
    for lista in evocacoes:
        propria, posicao = {}, 0
        for palavra, ordem in lista:
            palavra = str(palavra or "")
            palavra = palavra.lower().strip(_PONTAS) if normalizar else palavra
            if not palavra.strip():
                continue
            posicao += 1
            if ordem is None or str(ordem).strip() == "":
                valor = float(posicao)
            else:
                valor = numero_de_ordem(ordem)
                if valor is None:
                    raise ValueError(f"Ordem de evocação que não é número: {ordem!r}.")
            propria[palavra] = min(valor, propria.get(palavra, valor))
        respondentes += bool(propria)
        for palavra, valor in propria.items():
            ordens.setdefault(palavra, []).append(valor)
    retidas = {p: v for p, v in ordens.items() if len(v) >= minimo}
    if not retidas:
        raise ValueError(f"Nenhuma palavra atinge a frequência mínima de {minimo}.")
    total = sum(len(v) for v in retidas.values())
    if lim_freq is None:
        lim_freq = total / len(retidas)
    if lim_ordem is None:
        lim_ordem = math.fsum(x for v in retidas.values() for x in v) / total
    medias = {p: math.fsum(v) / len(v) for p, v in retidas.items()}
    quadrantes = {chave: [] for chave in QUADRANTES}
    itens = []
    for p in sorted(retidas, key=lambda p: (-len(retidas[p]), medias[p], p)):
        freq = len(retidas[p])
        alta = freq >= lim_freq - 1e-9
        cedo = medias[p] <= lim_ordem + 1e-9
        chave = ("nucleo" if cedo else "primeira") if alta else ("contraste" if cedo else "segunda")
        item = (p, freq, round(medias[p], 2))
        quadrantes[chave].append(item)
        itens.append(item)
    return {"limite_frequencia": lim_freq, "limite_ordem": lim_ordem, "quadrantes": quadrantes,
            "itens": itens, "fora_pela_frequencia": len(ordens) - len(retidas),
            "respondentes": respondentes}


def _resposta(v):
    return "" if v is None else str(v).strip()


def _ordenadas(contagem):
    return sorted(contagem.items(), key=lambda x: (-x[1], x[0]))


def frequencias(colunas):
    """{nome: [(resposta, n, % de quem respondeu)]}."""
    saida = {}
    for nome, valores in colunas.items():
        contagem = Counter(r for r in map(_resposta, valores) if r)
        total = sum(contagem.values())
        saida[nome] = [(r, n, 100 * n / total) for r, n in _ordenadas(contagem)]
    return saida


def _p_qui_gl(x, gl):
    """p do qui² com gl graus de liberdade: gama incompleta regularizada Q(gl/2, x/2)."""
    a, x = gl / 2, x / 2
    if x <= 0:
        return 1.0
    fator = math.exp(a * math.log(x) - x - math.lgamma(a))
    if x < a + 1:  # série para P = 1 - Q
        termo = soma = 1 / a
        n = a
        while termo > soma * 1e-16:
            n += 1
            termo *= x / n
            soma += termo
        return max(0.0, 1 - soma * fator)
    # fração contínua para Q (algoritmo de Lentz)
    minusculo = 1e-300
    b = x + 1 - a
    c, d = 1 / minusculo, 1 / b
    h = d
    for i in range(1, 100000):
        an = -i * (i - a)
        b += 2
        d = 1 / ((an * d + b) or minusculo)
        c = (b + an / c) or minusculo
        h *= d * c
        if abs(d * c - 1) < 1e-15:
            break
    return h * fator


def cruzamento(a, b):
    """Tabela cruzada, qui² de Pearson e V de Cramér; None se um lado tem menos de 2 respostas."""
    if len(a) != len(b):
        raise ValueError("As duas colunas precisam ter o mesmo comprimento.")
    pares = [(x, y) for x, y in zip(map(_resposta, a), map(_resposta, b)) if x and y]
    linhas = sorted({x for x, _ in pares})
    colunas = sorted({y for _, y in pares})
    if len(linhas) < 2 or len(colunas) < 2:
        return None
    tabela = np.zeros((len(linhas), len(colunas)), dtype=int)
    for x, y in pares:
        tabela[linhas.index(x), colunas.index(y)] += 1
    n = len(pares)
    esperados = np.outer(tabela.sum(axis=1), tabela.sum(axis=0)) / n
    qui = float(((tabela - esperados) ** 2 / esperados).sum())
    gl = (len(linhas) - 1) * (len(colunas) - 1)
    return {"linhas": linhas, "colunas": colunas, "tabela": tabela, "qui2": qui, "gl": gl,
            "p": _p_qui_gl(qui, gl),
            "v_cramer": math.sqrt(qui / (n * (min(tabela.shape) - 1))),
            "esperados_menores_que_5": int((esperados < 5).sum()), "celulas": tabela.size}


def indicadoras(colunas):
    """(["nome=resposta", ...], matriz int8 respondentes × modalidades)."""
    tamanhos = {len(v) for v in colunas.values()}
    if len(tamanhos) > 1:
        raise ValueError("As colunas precisam ter o mesmo comprimento.")
    n = tamanhos.pop() if tamanhos else 0
    nomes, vetores = [], []
    for nome, valores in colunas.items():
        respostas = [_resposta(v) for v in valores]
        for r in sorted(set(respostas) - {""}):
            nomes.append(f"{nome}={r}")
            vetores.append([x == r for x in respostas])
    matriz = np.array(vetores, dtype=np.int8).reshape(len(nomes), n).T
    return nomes, matriz


def frequencias_multiplas(colunas):
    """Colunas de uma pergunta de múltipla escolha (dict ou lista de colunas).

    Devolve [(resposta, n, % das marcações, % de quem respondeu)].
    """
    listas = list(colunas.values()) if isinstance(colunas, dict) else list(colunas)
    if len({len(v) for v in listas}) > 1:
        raise ValueError("As colunas precisam ter o mesmo comprimento.")
    contagem, respondentes = Counter(), 0
    for linha in zip(*listas):
        marcadas = {_resposta(v) for v in linha} - {""}
        respondentes += bool(marcadas)
        contagem.update(marcadas)
    total = sum(contagem.values())
    return [(r, n, 100 * n / total, 100 * n / respondentes) for r, n in _ordenadas(contagem)]

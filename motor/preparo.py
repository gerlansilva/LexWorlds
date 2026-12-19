"""Preparo do corpus: leitura, limpeza, lematização por léxico e segmentação."""
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

CHAVES = {c: 1 for c in "adj adv ver nom nr".split()}
CHAVES.update({c: 2 for c in (
    "art_def art_ind pre con pro_per pro_pos pro_dem pro_ind pro_rel adj_num ono num aux "
    "ver_sup nom_sup adj_sup adv_sup sw").split()})

_PALAVRA = re.compile(r"[^\W_]+")
_FORTE = re.compile(r"[.!?…]|\n\s*\n")
_FRACA = re.compile(r"[,;:()\[\]{}—–]|\s-\s")
_DECIMAL = re.compile(r"(?<=\d)[.,:](?=\d)")


@dataclass
class Texto:
    conteudo: str
    variaveis: dict = field(default_factory=dict)
    origem: str = ""
    tematica: str = ""
    uci: object = None  # valores iguais indicam blocos do mesmo texto


@dataclass
class Corpus:
    textos: list = field(default_factory=list)
    segmentos: list = field(default_factory=list)  # (índice do texto, "palavra palavra ...")
    formas: dict = field(default_factory=dict)     # forma: [lema, classe, frequência]
    lemas: dict = field(default_factory=dict)      # lema: {"formas", "classe", "freq"}
    chaves: dict = field(default_factory=lambda: dict(CHAVES))
    maximo: int = 20000
    lematizado: bool = True
    conhecidas: set = field(default_factory=set)
    ocultas: set = field(default_factory=set)    # palavras que a pessoa escondeu (não entram na classificação)

    def ocorrencias(self):
        """Total de palavras."""
        return sum(f[2] for f in self.formas.values())

    def tipo(self, lema, chaves=None):
        """1 (ativa), 2 (suplementar) ou 0 (classe fora das chaves)."""
        if lema in getattr(self, "ocultas", ()):
            return 0
        chaves = self.chaves if chaves is None else chaves
        return chaves.get(self.lemas[lema]["classe"], 0)

    def ativas(self, maximo=None, chaves=None):
        """Lemas ativos com frequência >= 3; empates de frequência em ordem alfabética."""
        maximo = self.maximo if maximo is None else maximo
        nomes = [l for l, d in self.lemas.items() if d["freq"] >= 3 and self.tipo(l, chaves) == 1]
        nomes.sort(key=lambda l: (-self.lemas[l]["freq"], l))
        return nomes[:maximo]

    def presencas(self, lemas):
        """Pares (segmento, coluna do lema) sem repetição, como dois vetores."""
        coluna = {l: j for j, l in enumerate(lemas)}
        de_forma = {f: coluna[d[0]] for f, d in self.formas.items() if d[0] in coluna}
        linhas, colunas = [], []
        for i, (_, texto) in enumerate(self.segmentos):
            presentes = {de_forma[p] for p in texto.split() if p in de_forma}
            linhas.extend([i] * len(presentes))
            colunas.extend(sorted(presentes))
        return np.array(linhas, dtype=np.intp), np.array(colunas, dtype=np.intp)

    def matriz(self, lemas):
        """Presença 0/1 (int8), segmentos × lemas."""
        m = np.zeros((len(self.segmentos), len(lemas)), dtype=np.int8)
        m[self.presencas(lemas)] = 1
        return m


def _montar(textos, segmentos, analise, **opcoes):
    """Corpus com formas e lemas contados a partir dos segmentos; analise: forma -> (lema, classe)."""
    contagem = Counter(p for _, s in segmentos for p in s.split())
    formas = {f: [analise[f][0], analise[f][1], contagem[f]] for f in sorted(contagem)}
    lemas, maior = {}, {}
    for forma, (lema, classe, freq) in formas.items():
        d = lemas.setdefault(lema, {"formas": [], "classe": classe, "freq": 0})
        d["formas"].append(forma)
        d["freq"] += freq
        if freq > maior.get(lema, 0):  # o lema tem a classe da sua forma mais frequente
            maior[lema], d["classe"] = freq, classe
    return Corpus(textos, segmentos, formas, lemas, **opcoes)


def _palavras(conteudo):
    """Palavras do texto e a força da pontuação depois de cada uma (2 forte, 1 fraca, 0 nenhuma)."""
    texto = unicodedata.normalize("NFC", conteudo).lower()
    achados = list(_PALAVRA.finditer(texto))
    forcas = []
    for k, a in enumerate(achados):
        fim = achados[k + 1].start() if k + 1 < len(achados) else len(texto)
        entre = texto[a.end():fim]
        if _DECIMAL.match(texto, a.end()):
            forcas.append(0)
        else:
            forcas.append(2 if _FORTE.search(entre) else 1 if _FRACA.search(entre) else 0)
    return [a.group() for a in achados], forcas


def _segmentar(palavras, forcas, tamanho):
    """Cortes entre 75% e 125% do tamanho: pontuação mais forte e, nela, a mais próxima do tamanho."""
    menor = max(1, math.floor(0.75 * tamanho))
    maior = max(menor, math.ceil(1.25 * tamanho))
    inicio, n = 0, len(palavras)
    while n - inicio > maior:
        # evita deixar no fim um resto menor que meio segmento
        teto = max(menor, min(maior, n - inicio - tamanho // 2))
        corte = min(range(menor, teto + 1),
                    key=lambda c: (-forcas[inicio + c - 1], abs(c - tamanho), c))
        yield " ".join(palavras[inicio:inicio + corte])
        inicio += corte
    if inicio < n:
        yield " ".join(palavras[inicio:])


def preparar(textos, dicionario, tamanho=40, lematizar=True, correcoes=None):
    """Limpa, segmenta e analisa os textos, devolvendo um Corpus.

    dicionario: {forma: [lema, classe]} ou objeto com buscar(formas) -> dict.
    correcoes: {forma: {"lema": .., "classe": ..}}, com precedência sobre o léxico.
    """
    if tamanho < 1:
        raise ValueError("O tamanho do segmento deve ser pelo menos 1.")
    textos = list(textos)
    segmentos = []
    for i, texto in enumerate(textos):
        segmentos.extend((i, s) for s in _segmentar(*_palavras(texto.conteudo), tamanho))
    formas = sorted({p for _, s in segmentos for p in s.split()})
    achadas = dicionario.buscar(formas) if hasattr(dicionario, "buscar") else dicionario
    correcoes = correcoes or {}
    analise, conhecidas = {}, set()
    for forma in formas:
        if forma in achadas:
            lema, classe = achadas[forma]
            conhecidas.add(forma)
        else:
            lema, classe = forma, "num" if forma.isdecimal() else "nr"
        correcao = correcoes.get(forma, {})
        lema = correcao.get("lema") or lema
        classe = correcao.get("classe") or classe
        analise[forma] = (lema if lematizar else forma, classe)
    return _montar(textos, segmentos, analise, lematizado=lematizar, conhecidas=conhecidas)


def recortar(corpus, indices):
    """Corpus só com os segmentos pedidos (na ordem original), recontado e reindexado."""
    escolhidos = [corpus.segmentos[i] for i in sorted(set(indices))]
    usados = sorted({t for t, _ in escolhidos})
    novo = {t: k for k, t in enumerate(usados)}
    novo_corpus = _montar([corpus.textos[t] for t in usados], [(novo[t], s) for t, s in escolhidos],
                          {f: (d[0], d[1]) for f, d in corpus.formas.items()},
                          chaves=dict(corpus.chaves), maximo=corpus.maximo,
                          lematizado=corpus.lematizado)
    novo_corpus.conhecidas = corpus.conhecidas & set(novo_corpus.formas)
    return novo_corpus


def unidades_de_texto(corpus):
    """(corpus_u, de_cada): cada segmento de corpus_u é um texto inteiro (agrupado por uci)."""
    unidade, grupos, de_cada = {}, [], []
    for t, segmento in corpus.segmentos:
        uci = corpus.textos[t].uci
        chave = ("texto", t) if uci is None else ("uci", uci)
        if chave not in unidade:
            unidade[chave] = len(grupos)
            grupos.append(({}, []))
        u = unidade[chave]
        grupos[u][0][t] = None
        grupos[u][1].append(segmento)
        de_cada.append(u)
    textos = []
    for indices, _ in grupos:
        partes = [corpus.textos[t] for t in indices]
        variaveis = {}
        for parte in partes:
            variaveis.update(parte.variaveis)
        tematicas = {p.tematica for p in partes}
        textos.append(Texto("\n\n".join(p.conteudo for p in partes), variaveis, partes[0].origem,
                            tematicas.pop() if len(tematicas) == 1 else "", partes[0].uci))
    segmentos = [(u, " ".join(s)) for u, (_, s) in enumerate(grupos)]
    corpus_u = Corpus(textos, segmentos, {f: list(d) for f, d in corpus.formas.items()},
                      {l: dict(d, formas=list(d["formas"])) for l, d in corpus.lemas.items()},
                      dict(corpus.chaves), corpus.maximo, corpus.lematizado, set(corpus.conhecidas))
    return corpus_u, de_cada


def ler_corpus_marcado(texto):
    """Lê o formato marcado: '**** *var_valor' abre um texto e '-*nome' um bloco temático."""
    textos, linhas = [], []
    uci, variaveis, tematica = -1, {}, ""

    def fechar():
        conteudo = "\n".join(linhas).strip()
        if conteudo:
            if uci < 0:
                raise ValueError("Há texto antes da primeira linha '****'.")
            textos.append(Texto(conteudo, dict(variaveis), tematica=tematica, uci=uci))
        linhas.clear()

    for linha in texto.lstrip("﻿").splitlines():
        if linha.startswith("****"):
            fechar()
            uci, tematica = uci + 1, ""
            variaveis = {}
            for marca in linha[4:].split():
                if marca.startswith("*"):
                    nome, _, valor = marca[1:].partition("_")
                    variaveis[nome] = valor
        elif linha.startswith("-*"):
            fechar()
            tematica = linha.split()[0]
        else:
            linhas.append(linha)
    fechar()
    return textos

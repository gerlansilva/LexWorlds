"""Classificação hierárquica descendente pelo método de Reinert (1983, 1990).

Escolhas onde o método deixa margem:
- Mínimo automático de unidades por classe (mincl=0): max(2, N // (2 * (divisoes + 1))), com N o
  número de unidades que têm alguma forma; é metade do tamanho médio das classes quando todas as
  divisões são feitas (5% de N com 9 divisões).
- Um grupo só é divisível se tem pelo menos 2 * mincl unidades.
- Em cada divisão entram as formas presentes em pelo menos 3 unidades do grupo.
- Depois de cada divisão, as formas características de um lado (sobre-representadas, com qui²
  2×2 > 3,84, p < 0,05) são retiradas do vocabulário do outro lado e dos seus descendentes.
- Uma unidade que, numa divisão, fica sem nenhuma forma do vocabulário passa à classe 0.

Critério de parada: teste de aleatorização (Monte Carlo; Besag e Clifford, 1989), na mesma ideia
da análise paralela de Horn (1965). O qui²/N da divisão é comparado com o de matrizes aleatorizadas
do mesmo grupo, cada uma bipartida pelo mesmo procedimento (1º fator, corte e refinamento), o que
desconta o ganho obtido só por otimizar. A aleatorização embaralha as ocorrências preservando a
frequência das formas e, aproximadamente, o tamanho das unidades; a semente é fixa. A divisão é
aceita se (a) supera todas as `permutacoes` matrizes (p <= 0,05 com 19) e (b) fica pelo menos
4 desvios-padrão acima da média delas. A condição (b) existe porque são feitos vários testes por
classificação e os 5% de cada um se acumulariam; o valor 4 foi calibrado em dados simulados.
Para poupar tempo, o teste para na primeira matriz que iguala a divisão, ou depois de 5 se a folga
passa de 20 desvios; grupos com mais de 4000 unidades são testados numa amostra aleatória de 4000.
Um grupo reprovado fica inteiro e não conta no teto `divisoes`. O teste detecta qualquer associação
além das margens (inclusive expressões fixas), não só temas, e pode não detectar temas muito fracos.
"""
import numpy as np

MINIMO_DA_FORMA = 3
QUI_DE_RETIRADA = 3.84
DESVIOS_MINIMOS = 4
DESVIOS_EVIDENTES = 20
UNIDADES_NO_TESTE = 4000


def _primeiro_fator(lin, col, r, t):
    """Coordenadas das linhas no 1º fator da AFC (Lanczos sobre a matriz esparsa); None se nulo."""
    nl, nc = len(r), len(t)
    valores = 1.0 / np.sqrt(r[lin] * t[col])

    def vezes(v):
        return np.bincount(lin, weights=valores * v[col], minlength=nl)

    def transposta_vezes(u):
        return np.bincount(col, weights=valores * u[lin], minlength=nc)

    trivial = np.sqrt(t / t.sum())  # fator trivial da AFC, projetado para fora
    v = np.random.default_rng(0).standard_normal(nc)  # semente fixa: determinístico
    v -= trivial * (trivial @ v)
    v /= np.linalg.norm(v)
    passos = min(nc - 1, 250)
    base = np.zeros((passos, nc))
    alfa, beta = [], []
    for k in range(passos):
        base[k] = v
        w = transposta_vezes(vezes(v))
        alfa.append(v @ w)
        for _ in range(2):  # reortogonalização completa
            w -= trivial * (trivial @ w)
            w -= base[:k + 1].T @ (base[:k + 1] @ w)
        norma = np.linalg.norm(w)
        fim = k + 1 == passos or norma < 1e-10
        if fim or k % 5 == 4:
            tri = np.diag(alfa) + np.diag(beta, 1) + np.diag(beta, -1)
            autovalores, autovetores = np.linalg.eigh(tri)
            if fim or norma * abs(autovetores[-1, -1]) < 1e-7 * autovalores[-1]:
                break
        beta.append(norma)
        v = w / norma
    if autovalores[-1] < 1e-9:
        return None
    y = autovetores[:, -1] @ base[:len(alfa)]
    if y[np.argmax(np.abs(y))] < 0:
        y = -y
    return vezes(y) / np.sqrt(r)


def _qui_dos_grupos(s, a, total):
    """Qui² da tabela 2 × formas; s = soma de a_j²/t_j do grupo 1, a = ocorrências do grupo 1."""
    return total * total / (a * (total - a)) * (s - a * a / total)


def _melhor_corte(ordem, lin, col, r, t):
    """Lado (bool por linha) do corte de maior qui² ao longo da ordem."""
    posicao = np.empty(len(r), dtype=np.intp)
    posicao[ordem] = np.arange(len(r))
    p = posicao[lin]
    arranjo = np.lexsort((p, col))
    inicio = np.concatenate(([0], np.cumsum(t.astype(np.intp))[:-1]))
    anteriores = np.arange(len(col)) - inicio[col[arranjo]]
    ganho = np.bincount(p[arranjo], weights=(2 * anteriores + 1) / t[col[arranjo]], minlength=len(r))
    s = np.cumsum(ganho)[:-1]
    a = np.cumsum(r[ordem])[:-1]
    corte = int(np.argmax(_qui_dos_grupos(s, a, r.sum())))
    return posicao <= corte


def _refinar(lado, lin, col, r, t):
    """Move unidades de um grupo para o outro enquanto o qui² aumenta."""
    total = r.sum()
    inverso = 1.0 / t
    inicio = np.concatenate(([0], np.cumsum(r.astype(np.intp))))
    q = np.bincount(lin, weights=inverso[col], minlength=len(r))
    no_grupo = np.bincount(col[lado[lin]], minlength=len(t)).astype(float)
    s = float(np.sum(no_grupo ** 2 * inverso))
    a = float(r[lado].sum())
    atual = _qui_dos_grupos(s, a, total)
    for _ in range(100):
        w = np.bincount(lin, weights=(no_grupo * inverso)[col], minlength=len(r))
        novo_a = a + np.where(lado, -r, r)
        novo_s = s + np.where(lado, q - 2 * w, q + 2 * w)
        valido = (novo_a > 0) & (novo_a < total)
        novo = np.zeros(len(r))
        novo[valido] = _qui_dos_grupos(novo_s[valido], novo_a[valido], total)
        candidatas = np.flatnonzero(novo > atual * (1 + 1e-10))
        if not len(candidatas):
            break
        moveu = False
        # os ganhos são reconferidos um a um, pois cada mudança altera os demais
        for i in candidatas[np.argsort(-novo[candidatas], kind="stable")]:
            colunas = col[inicio[i]:inicio[i + 1]]
            sinal = -1 if lado[i] else 1
            a_i = a + sinal * r[i]
            if not 0 < a_i < total:
                continue
            s_i = s + q[i] + 2 * sinal * float(no_grupo[colunas] @ inverso[colunas])
            valor = _qui_dos_grupos(s_i, a_i, total)
            if valor > atual * (1 + 1e-10):
                no_grupo[colunas] += sinal
                s, a, atual = s_i, a_i, valor
                lado[i] = not lado[i]
                moveu = True
        if not moveu:
            break
    return lado


def _bipartir(lin, col):
    """(lado de cada linha, qui²/N) da melhor bipartição; None se não há como separar.

    lin e col: presenças ordenadas por linha, sem linhas nem colunas vazias.
    """
    r = np.bincount(lin).astype(float)
    t = np.bincount(col).astype(float)
    if len(r) < 2 or len(t) < 2:
        return None
    fator = _primeiro_fator(lin, col, r, t)
    if fator is None:
        return None
    ordem = np.argsort(fator, kind="stable")
    lado = _refinar(_melhor_corte(ordem, lin, col, r, t), lin, col, r, t)
    no_grupo = np.bincount(col[lado[lin]], minlength=len(t))
    total = r.sum()
    return lado, _qui_dos_grupos(np.sum(no_grupo ** 2 / t), r[lado].sum(), total) / total


def _permutar(lin, col, rng):
    """Presenças aleatorizadas com as mesmas frequências de formas e tamanhos de unidade (aprox.)."""
    nl, nc = lin.max() + 1, col.max() + 1
    t = np.bincount(col, minlength=nc)
    densas = 2 * t > nl
    linhas = lin[~densas[col]]
    colunas = rng.permutation(col[~densas[col]])
    for _ in range(20):  # desfaz formas repetidas numa unidade, reembaralhando-as com outras
        chaves = linhas * nc + colunas
        arranjo = np.argsort(chaves, kind="stable")
        repetidas = arranjo[1:][chaves[arranjo[1:]] == chaves[arranjo[:-1]]]
        if not len(repetidas):
            break
        sorteadas = rng.choice(len(colunas), min(len(colunas), 2 * len(repetidas)), replace=False)
        troca = np.union1d(repetidas, sorteadas)
        colunas[troca] = rng.permutation(colunas[troca])
    chaves = [linhas * nc + colunas]
    # formas em mais da metade das unidades: sorteia diretamente em quais aparecem
    chaves += [rng.choice(nl, t[j], replace=False) * nc + j for j in np.flatnonzero(densas)]
    linhas, colunas = np.divmod(np.unique(np.concatenate(chaves)), nc)
    return (np.unique(linhas, return_inverse=True)[1],
            np.unique(colunas, return_inverse=True)[1])


def _amostra(lin, col, rng):
    """Presenças de uma amostra de unidades, só com as formas ainda frequentes o bastante."""
    nl = lin.max() + 1
    sorteadas = np.zeros(nl, dtype=bool)
    sorteadas[rng.choice(nl, UNIDADES_NO_TESTE, replace=False)] = True
    e = sorteadas[lin]
    lin, col = lin[e], col[e]
    e = np.bincount(col)[col] >= MINIMO_DA_FORMA
    return (np.unique(lin[e], return_inverse=True)[1],
            np.unique(col[e], return_inverse=True)[1])


def _ha_estrutura(lin, col, observado, permutacoes):
    """A divisão observada é claramente mais forte que a de matrizes aleatorizadas?"""
    if permutacoes <= 0:
        return True
    rng = np.random.default_rng(1)  # semente fixa: determinístico
    if lin.max() + 1 > UNIDADES_NO_TESTE:
        lin, col = _amostra(lin, col, rng)
        divisao = _bipartir(lin, col) if len(lin) else None
        if divisao is None:
            return False
        observado = divisao[1]
    nulos = []
    for _ in range(permutacoes):
        nulo = _bipartir(*_permutar(lin, col, rng))
        nulos.append(nulo[1] if nulo else 0.0)
        if nulos[-1] >= observado * (1 - 1e-9):
            return False
        if len(nulos) >= 5 and observado - np.mean(nulos) > DESVIOS_EVIDENTES * np.std(nulos, ddof=1):
            return True
    return len(nulos) < 2 or observado - np.mean(nulos) >= DESVIOS_MINIMOS * np.std(nulos, ddof=1)


def _dividir(grupo, lin, col, n, m, permutacoes):
    """Dois subgrupos; None se não há como separar; False se a divisão não passa no teste."""
    dentro = np.zeros(n, dtype=bool)
    dentro[grupo["unidades"]] = True
    e = dentro[lin] & grupo["vocabulario"][col]
    l, c = lin[e], col[e]
    e = np.bincount(c, minlength=m)[c] >= MINIMO_DA_FORMA
    l, c = l[e], c[e]
    unidades, l = np.unique(l, return_inverse=True)
    formas, c = np.unique(c, return_inverse=True)
    divisao = _bipartir(l, c) if len(l) else None
    if divisao is None:
        return None
    lado, observado = divisao
    if not _ha_estrutura(l, c, observado, permutacoes):
        return False
    t = np.bincount(c).astype(float)

    # retirada do vocabulário característico do outro lado
    n1 = lado.sum()
    n2 = len(lado) - n1
    em1 = np.bincount(c[lado[l]], minlength=len(formas)).astype(float)
    em2 = t - em1
    denominador = t * (len(lado) - t) * n1 * n2
    qui = np.divide(len(lado) * (em1 * (n2 - em2) - em2 * (n1 - em1)) ** 2, denominador,
                    out=np.zeros(len(formas)), where=denominador > 0)
    forte = qui > QUI_DE_RETIRADA
    de1 = formas[forte & (em1 / n1 > em2 / n2)]
    de2 = formas[forte & (em1 / n1 < em2 / n2)]
    filhos = []
    for membros, fora in ((unidades[lado], de2), (unidades[~lado], de1)):
        vocabulario = grupo["vocabulario"].copy()
        vocabulario[fora] = False
        filhos.append({"unidades": membros, "vocabulario": vocabulario, "filhos": None})
    return filhos


def chd(matriz, divisoes=9, mincl=0, dendro=None, permutacoes=19):
    """Classifica as unidades (linhas) de uma matriz de presença unidades × formas.

    Devolve (classes, número de classes, mincl usado); classes é um vetor com 1..k por unidade,
    0 = não classificada. Se dendro é uma lista, recebe a árvore das classes finais.
    divisoes é o teto; permutacoes é o tamanho do teste de parada (0 = sem teste).
    """
    x = np.asarray(matriz)
    if x.ndim != 2 or 0 in x.shape:
        raise ValueError("Não há o que separar: a matriz unidades × formas está vazia.")
    n, m = x.shape
    lin, col = np.nonzero(x)
    com_formas = np.unique(lin)
    if mincl <= 0:
        mincl = max(2, len(com_formas) // (2 * (divisoes + 1)))
    raiz = {"unidades": com_formas, "vocabulario": np.ones(m, dtype=bool), "filhos": None}
    abertos, feitas, reprovadas = [raiz], 0, 0
    while feitas < divisoes:
        divisiveis = [g for g in abertos if len(g["unidades"]) >= max(2, 2 * mincl)]
        if not divisiveis:
            break
        maior = max(divisiveis, key=lambda g: len(g["unidades"]))  # empate: o mais antigo
        abertos = [g for g in abertos if g is not maior]  # remove() compararia vetores
        filhos = _dividir(maior, lin, col, n, m, permutacoes)
        reprovadas += filhos is False
        if filhos:
            maior["filhos"] = filhos
            abertos.extend(filhos)
            feitas += 1

    classes = np.zeros(n, dtype=int)
    total = 0

    def podar(no):
        nonlocal total
        if no["filhos"] is None:
            if len(no["unidades"]) < mincl:
                return None
            total += 1
            classes[no["unidades"]] = total
            return total
        esquerda, direita = [podar(f) for f in no["filhos"]]
        if esquerda is None:
            return direita
        return esquerda if direita is None else (esquerda, direita)

    arvore = podar(raiz)
    if total < 2:
        if reprovadas and not feitas:
            raise ValueError(
                "Não há classes distintas: a melhor divisão não é mais forte que a obtida em "
                "matrizes aleatorizadas com as mesmas margens.")
        raise ValueError(
            f"Não há o que separar: não se formaram duas classes com pelo menos {mincl} unidades. "
            "Verifique se as unidades têm vocabulário variado e repetido, ou reduza o mínimo.")
    if dendro is not None:
        dendro.append(arvore)
    return classes, total, mincl

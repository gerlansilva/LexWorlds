"""Desenhos em SVG (fundo branco, azul), com disposição própria."""
import math
from xml.sax.saxutils import escape
import numpy as np

AZUIS = ["#0b3d91", "#1565c0", "#1e88e5", "#00838f", "#3949ab", "#0277bd", "#5c6bc0", "#006064"]
# cores de classe e de comunidade: distintas entre si e legíveis sobre branco
CORES = ["#c62828", "#2e7d32", "#1d4ed8", "#7b1fa2", "#616161", "#b45309", "#00838f", "#ad1457", "#4e342e", "#33691e"]
CINZAS = ["#111111", "#444444", "#222222", "#555555", "#333333", "#666666"]
FONTE = "font-family='Helvetica,Arial,sans-serif'"


def _svg(largura, altura, corpo):
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{largura}' height='{altura}' "
            f"viewBox='0 0 {largura} {altura}'><rect width='100%' height='100%' fill='white'/>{corpo}</svg>\n")


def _texto(x, y, s, tam, cor, extra=""):
    return (f"<text x='{x:.1f}' y='{y:.1f}' font-size='{tam:.1f}' fill='{cor}' text-anchor='middle' "
            f"dominant-baseline='central' {FONTE} {extra}>{escape(s)}</text>")


def disposicao(n, arestas, iteracoes=600, semente=3):
    """Fruchterman-Reingold simples."""
    g = np.random.default_rng(semente)
    p = g.uniform(-0.5, 0.5, (n, 2))
    k = 1 / math.sqrt(max(n, 1))
    for it in range(iteracoes):
        d = p[:, None, :] - p[None, :, :]
        r = np.sqrt((d ** 2).sum(-1)) + 1e-9
        forca = (d * (k * k / r ** 2)[..., None]).sum(1)
        for i, j, _ in arestas:
            v = p[i] - p[j]
            f = v * np.linalg.norm(v) / k
            forca[i] -= f
            forca[j] += f
        forca -= p * 0.3 * k
        t = 0.1 * (1 - it / iteracoes) + 0.002
        tam = np.linalg.norm(forca, axis=1)[:, None] + 1e-9
        p += forca / tam * np.minimum(tam, t)
    return p


def _celulas(grupos, x, y, w, h):
    """Reparte o retângulo entre os grupos, em proporção ao tamanho de cada um."""
    if len(grupos) == 1:
        return [(grupos[0], (x, y, w, h))]
    total, soma, k = sum(map(len, grupos)), 0, 0
    while k < len(grupos) - 1 and soma + len(grupos[k]) / 2 < total / 2:
        soma += len(grupos[k])
        k += 1
    k = max(k, 1)
    f = sum(map(len, grupos[:k])) / total
    if w >= h:
        return _celulas(grupos[:k], x, y, w * f, h) + _celulas(grupos[k:], x + w * f, y, w * (1 - f), h)
    return _celulas(grupos[:k], x, y, w, h * f) + _celulas(grupos[k:], x, y + h * f, w, h * (1 - f))


def _afastar(xy, meias, limite, voltas=400):
    """Empurra rótulos sobrepostos até não se cobrirem."""
    for _ in range(voltas):
        mexeu = False
        for i in range(len(xy)):
            for j in range(i + 1, len(xy)):
                d = xy[j] - xy[i]
                sobra = meias[i] + meias[j] - np.abs(d)
                if sobra[0] > 0 and sobra[1] > 0:
                    eixo = int(sobra[1] < sobra[0])
                    passo = (sobra[eixo] / 2 + 0.5) * (1 if d[eixo] >= 0 else -1)
                    xy[i, eixo] -= passo
                    xy[j, eixo] += passo
                    mexeu = True
        np.clip(xy, meias, np.array(limite) - meias, out=xy)
        if not mexeu:
            break
    return xy


def _envoltoria(pontos):
    """Envoltória convexa (cadeia monótona)."""
    p = sorted({(float(x), float(y)) for x, y in pontos})
    if len(p) < 3:
        return p

    def meia(seq):
        h = []
        for q in seq:
            while len(h) > 1 and ((h[-1][0] - h[-2][0]) * (q[1] - h[-2][1])
                                  - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0])) <= 0:
                h.pop()
            h.append(q)
        return h[:-1]

    return meia(p) + meia(p[::-1])


def grafo(sim, largura=1200, altura=900, halo=True, valores=False, cinza=False, circulos=False):
    n = len(sim["formas"])
    ef = sim["segmentos_com_a_forma"]
    tams = [11 + 17 * math.sqrt(ef[i] / max(ef.max(), 1)) for i in range(n)]
    # cada parte desligada do grafo ganha o seu próprio espaço
    rotulo = list(range(n))
    for _ in range(n):
        for i, j, _w in sim["arestas"]:
            rotulo[i] = rotulo[j] = min(rotulo[i], rotulo[j])
    partes = sorted(([i for i in range(n) if rotulo[i] == r] for r in set(rotulo)), key=len, reverse=True)
    xy = np.zeros((n, 2))
    for nos, (x, y, w, h) in _celulas(partes, 0, 0, largura, altura):
        local = {v: k for k, v in enumerate(nos)}
        p = disposicao(len(nos), [(local[i], local[j], v) for i, j, v in sim["arestas"] if i in local])
        base = (p - p.min(0)) / (np.ptp(p, axis=0) + 1e-9) if len(nos) > 1 else np.full((1, 2), 0.5)
        mx, my = min(70, w / 4), min(40, h / 4)
        xy[nos] = [x + mx, y + my] + base * [w - 2 * mx, h - 2 * my]
    meias = np.array([[len(nome) * t * 0.28 + 3, t * 0.6] for nome, t in zip(sim["formas"], tams)])
    xy = _afastar(xy, meias, (largura, altura))
    maior = max((w for _, _, w in sim["arestas"]), default=1)
    cores = CINZAS if cinza else AZUIS if not halo else CORES
    corpo = ""
    if halo:
        for k in sorted(set(sim["comunidades"])):
            nos = [i for i in range(n) if sim["comunidades"][i] == k]
            cantos = [xy[i] + meias[i] * (sx, sy) for i in nos for sx in (-1, 1) for sy in (-1, 1)]
            d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in _envoltoria(cantos)) + " Z"
            cor = cores[k % len(cores)]
            corpo += (f"<g class='halo' opacity='0.16'><path d='{d}' fill='{cor}' stroke='{cor}' "
                      f"stroke-width='22' stroke-linejoin='round'/></g>")
    for i, j, w in sim["arestas"]:
        corpo += (f"<line x1='{xy[i][0]:.1f}' y1='{xy[i][1]:.1f}' x2='{xy[j][0]:.1f}' y2='{xy[j][1]:.1f}' "
                  f"stroke='{'#bbbbbb' if cinza else '#9db8de'}' stroke-width='{0.8 + 5 * w / maior:.1f}'/>")
    if valores:
        for i, j, w in sim["arestas"]:
            m = (xy[i] + xy[j]) / 2
            corpo += _texto(*m, f"{w:g}" if float(w).is_integer() else _br(w, 2), 10, "#4a5468", "stroke='white' stroke-width='3' paint-order='stroke'")
    if circulos:
        for i in range(n):
            corpo += (f"<circle cx='{xy[i][0]:.1f}' cy='{xy[i][1]:.1f}' r='{5 + 25 * ef[i] / max(ef.max(), 1):.1f}' "
                      f"fill='{cores[sim['comunidades'][i] % len(cores)]}' opacity='0.22'/>")
    for i, nome in enumerate(sim["formas"]):
        corpo += _texto(*xy[i], nome, tams[i], cores[sim["comunidades"][i] % len(cores)],
                        "stroke='white' stroke-width='3' paint-order='stroke'")
    return _svg(largura, altura, corpo)


def _grafite(t):
    """Do grafite (mais frequentes) ao cinza médio; a cor fica reservada às classes."""
    a, b = (0x1d, 0x20, 0x25), (0x8a, 0x91, 0x9a)
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def nuvem(frequencias, largura=1000, altura=700):
    """frequencias: [(palavra, n)] da mais para a menos frequente. Devolve (svg, quantas couberam)."""
    if not frequencias:
        return _svg(largura, altura, ""), 0
    alto, baixo = frequencias[0][1], frequencias[-1][1]
    caixas, corpo = [], ""
    for k, (palavra, f) in enumerate(frequencias):
        tam = 13 + 57 * (math.sqrt(f) - math.sqrt(baixo)) / ((math.sqrt(alto) - math.sqrt(baixo)) or 2)
        w, h = len(palavra) * tam * 0.6 + 6, tam * 1.1
        for passo in range(4000):
            a = passo * 0.25
            x = largura / 2 + 2.2 * a * math.cos(a) * 1.35
            y = altura / 2 + 2.2 * a * math.sin(a)
            c = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
            if (c[0] >= 0 and c[1] >= 0 and c[2] <= largura and c[3] <= altura
                    and all(c[2] <= o[0] or c[0] >= o[2] or c[3] <= o[1] or c[1] >= o[3] for o in caixas)):
                caixas.append(c)
                corpo += _texto(x, y, palavra, tam, _grafite(k / max(1, len(frequencias) - 1)))
                break
    return _svg(largura, altura, corpo), len(caixas)


def _folhas(no):
    return [no] if isinstance(no, int) else _folhas(no[0]) + _folhas(no[1])


def dendrograma(arvore, percentuais, nomes=None, palavras=None, orientacao="horizontal", cores=None,
                cinza=False, quantas=20, proporcional=False, pesos=None):
    """Dendrograma nos dois formatos usuais em artigos.

    horizontal: raiz à esquerda, classes com o percentual em barras.
    vertical: raiz no alto, caixa com o nome de cada classe e as palavras em coluna.
    palavras: {classe: [palavra, ...]}, já na ordem de qui².
    """
    ordem = _folhas(arvore)
    nomes = {int(k): v for k, v in (nomes or {}).items()}
    cor = {k: ("#555555" if cinza else (cores or {}).get(str(k), CORES[(k - 1) % len(CORES)])) for k in ordem}
    palavras = palavras or {}

    def altura_de(no):
        return 0 if isinstance(no, int) else 1 + max(altura_de(no[0]), altura_de(no[1]))

    niveis = altura_de(arvore) or 1
    linhas = []

    def tracar(no, posicao, passo):
        """Devolve (posição transversal, nível)."""
        if isinstance(no, int):
            return posicao[no], 0
        (a, na), (b, nb) = tracar(no[0], posicao, passo), tracar(no[1], posicao, passo)
        n = 1 + max(na, nb)
        linhas.append((a, na, b, nb, n))
        return (a + b) / 2, n

    def pct(k):
        return f"{percentuais[k]:.1f}%".replace(".", ",")

    corpo = ""
    if orientacao == "horizontal":
        passo_y, x0, x_folha = 72, 30, 330
        pos = {k: 40 + i * passo_y for i, k in enumerate(ordem)}
        tracar(arvore, pos, passo_y)
        dx = (x_folha - x0) / niveis
        for a, na, b, nb, n in linhas:
            x = x_folha - n * dx
            corpo += (f"<path d='M{x_folha - na * dx:.1f},{a:.1f} H{x:.1f} V{b:.1f} H{x_folha - nb * dx:.1f}' "
                      f"fill='none' stroke='#222' stroke-width='1.4'/>")
        maior = max(percentuais.values())
        for k in ordem:
            y = pos[k]
            rotulo = nomes.get(k) or f"Classe {k}"
            corpo += (f"<text x='{x_folha + 10}' y='{y:.1f}' font-size='15' dominant-baseline='central' {FONTE}>"
                      f"{escape(rotulo)}</text>")
            x = x_folha + 30 + max(len(nomes.get(c) or f"Classe {c}") for c in ordem) * 8.4
            w = 80 + 170 * percentuais[k] / maior
            corpo += f"<rect x='{x:.1f}' y='{y - 28:.1f}' width='{w:.1f}' height='56' fill='{cor[k]}'/>"
            corpo += _texto(x + w / 2, y, pct(k), 15, "white", "font-weight='bold'")
        largura = x_folha + 30 + max(len(nomes.get(c) or f"Classe {c}") for c in ordem) * 8.4 + 270
        return _svg(int(largura), int(40 + len(ordem) * passo_y), corpo)

    col = max(170, 14 + 8 * max([len(p) for k in ordem for p in palavras.get(k, [])[:quantas]] or [10]))
    pos = {k: col * i + col / 2 for i, k in enumerate(ordem)}
    tracar(arvore, pos, col)
    y0, y_folha = 20, 170
    dy = (y_folha - y0) / niveis
    for a, na, b, nb, n in linhas:
        y = y_folha - n * dy
        corpo += (f"<path d='M{a:.1f},{y_folha - na * dy:.1f} V{y:.1f} H{b:.1f} V{y_folha - nb * dy:.1f}' "
                  f"fill='none' stroke='#222' stroke-width='1.4'/>")
    mais = 0
    for k in ordem:
        x = pos[k]
        corpo += _texto(x, y_folha + 16, f"Classe {k}", 16, "#111")
        corpo += _texto(x, y_folha + 36, pct(k), 13, "#333")
        corpo += f"<rect x='{x - col / 2 + 8:.1f}' y='{y_folha + 50}' width='{col - 16}' height='54' fill='{cor[k]}'/>"
        partes = _quebrar(nomes.get(k, ""), int((col - 28) / 8))
        for i, parte in enumerate(partes):
            corpo += _texto(x, y_folha + 77 + (i - (len(partes) - 1) / 2) * 17, parte, 14, "white", "font-weight='bold'")
        lista = palavras.get(k, [])[:quantas]
        mais = max(mais, len(lista))
        for i, p in enumerate(lista):
            # proporcional: o tamanho acompanha o qui² da palavra, na mesma escala em todas as classes
            tam = 13
            if proporcional and pesos:
                maior = max((max(v.values(), default=0) for v in pesos.values()), default=0)
                if maior > 0:
                    tam = 9 + 8 * (max(pesos.get(k, {}).get(p, 0), 0) / maior) ** 0.5
            corpo += _texto(x, y_folha + 124 + i * 17, p, tam, cor[k])
    return _svg(int(col * len(ordem)), int(y_folha + 134 + mais * 17), corpo)


def _quebrar(texto, largura):
    linhas = []
    for p in texto.split():
        if linhas and len(linhas[-1]) + 1 + len(p) <= largura:
            linhas[-1] += " " + p
        else:
            linhas.append(p)
    return linhas[:3]


def _sem_choque(caixas, x, y, w, h):
    return all(x + w / 2 <= a or x - w / 2 >= c or y + h / 2 <= b or y - h / 2 >= d for a, b, c, d in caixas)


def _br(x, casas):
    return f"{x:.{casas}f}".replace(".", ",")


def plano_fatorial(colunas, linhas, nomes, classes_das_linhas, percentual, nomes_classes=None, largura=1000,
                   altura=700, cinza=False, cores=None, extras=(), eixos=(0, 1)):
    """Plano de dois fatores: palavras nas cores das classes; rótulos que colidiriam são omitidos.

    extras: [(nome, coordenadas, tipo)] de itens ilustrativos ("variavel" ou "suplementar").

    Devolve (svg, quantas palavras ficaram sem rótulo).
    """
    e = list(eixos)
    colunas, linhas = colunas[:, e], linhas[:, e] if len(linhas) else linhas
    percentual = [percentual[e[0]], percentual[e[1]]]
    extras = [(nome, np.asarray(xy)[e], tipo) for nome, xy, tipo in extras if np.isfinite(np.asarray(xy)[e]).all()]
    todos = np.vstack([colunas, linhas] if len(linhas) else [colunas])
    if extras:
        todos = np.vstack([todos, np.array([xy for _, xy, _ in extras])])
    lim = np.abs(todos).max(axis=0) * 1.12 + 1e-9
    px = lambda p: (largura / 2 + p[0] / lim[0] * (largura / 2 - 20), altura / 2 - p[1] / lim[1] * (altura / 2 - 30))
    nomes_classes = {int(k): v for k, v in (nomes_classes or {}).items()}
    cor = lambda k: "#6b7280" if k == 0 else "#444444" if cinza else (cores or {}).get(str(k), CORES[(k - 1) % len(CORES)])
    corpo = (f"<path d='M10,{altura / 2} H{largura - 10} M{largura / 2},10 V{altura - 10}' stroke='#c9ced8' fill='none'/>"
             f"<text x='{largura - 12}' y='{altura / 2 - 8}' text-anchor='end' font-size='12' fill='#4a5468' {FONTE}>"
             f"Fator {e[0] + 1} ({_br(percentual[0], 1)}%)</text>"
             f"<text x='{largura / 2 + 8}' y='20' font-size='12' fill='#4a5468' {FONTE}>Fator {e[1] + 1} ({_br(percentual[1], 1)}%)</text>")
    caixas = []
    for k, p in enumerate(colunas, 1):          # as classes primeiro, para sempre aparecerem
        x, y = px(p)
        rotulo = nomes_classes.get(k) or f"Classe {k}"
        w = len(rotulo) * 9 + 16
        for dy in (0, -24, 24, -48, 48, -72, 72):
            if _sem_choque(caixas, x, y + dy, w, 22):
                y += dy
                break
        caixas.append((x - w / 2, y - 11, x + w / 2, y + 11))
        corpo += f"<rect x='{x - w / 2:.1f}' y='{y - 11:.1f}' width='{w:.1f}' height='22' rx='11' fill='{cor(k)}'/>"
        corpo += _texto(x, y, rotulo, 13, "white", "font-weight='bold'")
    omitidas = 0
    for nome, p, tipo in extras:               # ilustrativos antes das palavras: foram pedidos pela pessoa
        x, y = px(p)
        w = len(nome) * 6.8 + 8
        estilo = "font-style='italic'" if tipo == "suplementar" else "font-weight='bold'"
        if _sem_choque(caixas, x, y, w, 14):
            caixas.append((x - w / 2, y - 7, x + w / 2, y + 7))
            corpo += _texto(x, y, nome, 12, "#1c2333", estilo)
        else:
            omitidas += 1
            corpo += (f"<rect x='{x - 2:.1f}' y='{y - 2:.1f}' width='4' height='4' fill='#1c2333'>"
                      f"<title>{escape(nome)}</title></rect>")
    for p, nome, k in zip(linhas, nomes, classes_das_linhas):
        x, y = px(p)
        w = len(nome) * 6.6 + 4
        if _sem_choque(caixas, x, y, w, 14):
            caixas.append((x - w / 2, y - 7, x + w / 2, y + 7))
            corpo += _texto(x, y, nome, 12, cor(k))
        else:
            omitidas += 1
            corpo += f"<circle cx='{x:.1f}' cy='{y:.1f}' r='2' fill='{cor(k)}'><title>{escape(nome)}</title></circle>"
    return _svg(largura, altura, corpo), omitidas

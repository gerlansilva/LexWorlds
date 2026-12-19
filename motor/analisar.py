"""Do arquivo original aos resultados.

Uso: python3 analisar.py ARQUIVO_OU_PASTA... --dicionarios PASTA [--ajustes ajustes.json] [--saida PASTA]
"""
import hashlib
import argparse, csv, json, statistics, sys
from collections import Counter
from pathlib import Path

from chd import chd
from entrada import ler
from lexico import Lexico, achar
from preparo import CHAVES, preparar, recortar, unidades_de_texto
from relatorios import gravar


def filtrar_textos(textos, ajustes, reg):
    """Renomeia variáveis e fica só com a parte do corpus que a pessoa pediu (subcorpus)."""
    nomes = {k: v.strip() for k, v in (ajustes.get("renomear_variaveis") or {}).items() if v and v.strip()}
    if nomes:
        for t in textos:
            t.variaveis = {nomes.get(k, k): v for k, v in t.variaveis.items()}
        reg("decidido", "variáveis", "renomeadas: " + ", ".join(f"{a} → {b}" for a, b in nomes.items()),
            "pedido por você", "renomear_variaveis")
    pedido = ajustes.get("subcorpus") or {}
    variaveis = {k: set(v) for k, v in (pedido.get("variaveis") or {}).items() if v}
    tematicas = set(pedido.get("tematicas") or ())
    if not variaveis and not tematicas:
        return textos
    ficam = [t for t in textos if all(t.variaveis.get(k) in v for k, v in variaveis.items())
             and (not tematicas or t.tematica in tematicas)]
    partes = [f"{k} = {' ou '.join(sorted(v))}" for k, v in variaveis.items()]
    if tematicas:
        partes.append("temática " + " ou ".join(sorted(x.lstrip("-*") for x in tematicas)))
    reg("conferir", "subcorpus", f"só uma parte do material: {len(ficam)} de {len(textos)} textos",
        "; ".join(partes), "subcorpus")
    return ficam


def idioma_dominante(cont):
    """Idioma com 60% ou mais dos textos de idioma conhecido, quando há mais de um; senão None."""
    conhecidos = {k: n for k, n in cont.items() if k != "?"}
    if len(conhecidos) < 2:
        return None
    k, n = max(conhecidos.items(), key=lambda x: x[1])
    return k if n >= 0.6 * sum(conhecidos.values()) else None


def marcar_idioma(textos, ajustes, reg):
    """Idioma de cada texto, calculado aqui (o campo das bases costuma vir errado ou vazio).
    Vira a variável «Idioma detectado»; se a pessoa escolheu um idioma, ficam só os textos dele."""
    if not textos or ajustes.get("detectar_idioma") is False:
        return textos
    from idioma import detectar
    for t in textos:
        t.variaveis["Idioma detectado"] = detectar(t.conteudo[:4000])[0]
    cont = {}
    for t in textos:
        cont[t.variaveis["Idioma detectado"]] = cont.get(t.variaveis["Idioma detectado"], 0) + 1
    if len([k for k in cont if k != "?"]) > 1:
        reg("conferir", "idioma", "há textos em mais de um idioma: " + ", ".join(f"{k} {n}" for k, n in sorted(cont.items(), key=lambda x: -x[1])),
            "a primeira divisão da análise tende a separar idiomas; escolha um em Ajustes", "idioma")
    escolhido = ajustes.get("idioma")
    auto = False
    if not escolhido:
        escolhido = idioma_dominante(cont)
        auto = bool(escolhido)
    if escolhido and escolhido != "*":
        antes = len(textos)
        textos = [t for t in textos if t.variaveis["Idioma detectado"] == escolhido]
        reg("decidido", "idioma", f"só textos em {escolhido}: {len(textos)} de {antes}",
            "idioma dominante; para analisar todos, escolha «todos» em Ajustes" if auto else "escolhido por você", "idioma")
    return textos


def analisar(caminhos, dicionarios, ajustes=None):
    ajustes = ajustes or {}
    textos, reg = ler(caminhos, ajustes)
    lidos = len(textos)
    textos = filtrar_textos(textos, ajustes, reg)
    textos = marcar_idioma(textos, ajustes, reg)
    res = {"decisoes": reg.itens, "registro": reg, "ajustes": ajustes, "textos": textos, "classes": None}

    def parar(motivo):
        reg("perguntar", "análise", "não foi possível classificar", motivo)
        return res

    if not textos:
        return parar("nenhum texto tem as características pedidas no subcorpus" if lidos else "nenhum texto foi encontrado")
    lexico = Lexico(achar(dicionarios))
    tamanho = int(ajustes.get("tamanho_segmento", 40))
    lematizar = bool(ajustes.get("lematizar", True))
    correcoes = ajustes.get("lemas") or {}
    c = preparar(textos, lexico, tamanho, lematizar, correcoes)
    res["assinatura_segmentos"] = hashlib.sha256("\n".join(s for _, s in c.segmentos).encode()).hexdigest()
    esperada = ajustes.get("assinatura_dos_trechos")
    if ajustes.get("trechos") is not None and esperada and esperada != res["assinatura_segmentos"]:
        # os números dos trechos só valem para a mesma divisão do texto
        return parar("este projeto guarda uma seleção de trechos, e a divisão dos textos mudou; "
                     "volte às opções anteriores ou use o material inteiro")
    if ajustes.get("trechos") is not None:
        pedidos = [i for i in ajustes["trechos"] if 0 <= i < len(c.segmentos)]
        total = len(c.segmentos)
        c = recortar(c, pedidos)
        reg("conferir", "subcorpus", f"só os trechos escolhidos: {len(pedidos)} de {total}",
            ajustes.get("origem_dos_trechos", ""), "trechos")
    c.chaves = {**CHAVES, **{k: int(v) for k, v in (ajustes.get("classes_gramaticais") or {}).items()}}
    c.maximo = int(ajustes.get("maximo_ativas", 20000))
    c.ocultas = {w for w in (ajustes.get("ocultas") or []) if w in c.lemas}
    res["corpus"] = c
    if correcoes:
        reg("decidido", "dicionário", "correções suas: " + ", ".join(
            f"{f} → {v.get('lema') or f}" for f, v in list(correcoes.items())[:12]),
            "valem sobre o dicionário", "lemas")
    if c.ocultas:
        reg("decidido", "formas", "palavras escondidas por você: " + ", ".join(sorted(c.ocultas)[:20])
            + (f" e mais {len(c.ocultas) - 20}" if len(c.ocultas) > 20 else ""),
            "não entram na classificação; continuam no texto", "ocultas")
    if not c.segmentos:
        return parar("os textos não têm palavras")
    conhecidas = sum(f[2] for k, f in c.formas.items() if k in c.conhecidas) / c.ocorrencias()
    if conhecidas < 0.6:
        reg("perguntar", "idioma", f"só {conhecidas:.0%} das palavras estão no dicionário de português",
            "o texto pode estar em outro idioma ou com problema de codificação")
    else:
        reg("decidido", "idioma", f"português ({conhecidas:.0%} das palavras no dicionário)", "")
    reg("decidido", "preparo", f"segmentos de {tamanho} palavras" + (", com lematização" if lematizar else ", sem lematização"),
        "padrão do programa" if not {"tamanho_segmento", "lematizar"} & set(ajustes) else "escolhido por você",
        "tamanho_segmento, lematizar")
    mediana = statistics.median(len(t.conteudo.split()) for t in textos)
    if mediana < tamanho / 2:
        reg("conferir", "preparo", f"textos curtos (mediana de {mediana:.0f} palavras)",
            "cada resposta vira um segmento pequeno, e muitas podem ficar sem classe")
    ativas = c.ativas()
    reg("decidido", "formas", f"{len(ativas)} formas ativas (frequência 3 ou mais)",
        "classes gramaticais escolhidas por você" if ajustes.get("classes_gramaticais")
        else "nomes, verbos, adjetivos, advérbios e palavras fora do dicionário", "classes_gramaticais, maximo_ativas")
    fora = sorted(((f[2], k) for k, f in c.formas.items() if k not in c.conhecidas and f[1] == "nr" and f[2] >= 3), reverse=True)
    if fora:
        reg("conferir", "formas", "palavras frequentes fora do dicionário: " + ", ".join(k for _, k in fora[:12]),
            "podem ser siglas, nomes próprios ou erros de digitação")
    res["ativas"] = ativas
    if len(c.segmentos) < 20 or len(ativas) < 10:
        return parar(f"há {len(c.segmentos)} segmentos e {len(ativas)} formas ativas; é pouco texto para classificar")
    if len(c.segmentos) < 100:
        reg("conferir", "tamanho", f"corpus pequeno ({len(c.segmentos)} segmentos)", "as classes tendem a ser instáveis")
    divisoes = int(ajustes.get("divisoes", 9))
    minimo = int(ajustes.get("minimo_por_classe", 0))
    modo = "textos" if ajustes.get("classificacao") == "textos" else "segmentos"
    unidades, de_cada = c, None
    if modo == "textos":
        unidades, de_cada = unidades_de_texto(c)
        if len(unidades.segmentos) < 20:
            return parar(f"há {len(unidades.segmentos)} textos; para classificar textos inteiros são precisos pelo menos 20")
    try:
        galhos = []
        matriz = unidades.matriz(ativas)
        base = minimo or max(2, len(unidades.segmentos) // (divisoes + 1))
        sem_teste = False
        for tentativa, perm in ((base, 19), (max(2, base // 2), 19), (base, 0)):
            try:
                galhos = []
                por_unidade = chd(matriz, divisoes=divisoes, mincl=tentativa, dendro=galhos, permutacoes=perm)[0]
                break
            except ValueError as erro:
                if not str(erro).startswith("Não há o que separar") or minimo:
                    raise
                sem_teste = perm == 0
        else:
            raise ValueError("Não há classes distintas: as divisões só separam grupos pequenos (menos de "
                             f"{base} trechos); o corpus tem um bloco dominante")
        if tentativa != base and not sem_teste:
            reg("conferir", "classificação", f"mínimo por classe reduzido para {tentativa}",
                "a primeira divisão ficou pequena com o mínimo padrão", "minimo_por_classe")
        if perm == 0:
            reg("conferir", "classificação", "classificação feita sem o teste de aleatorização",
                "nenhuma divisão superou o acaso com o teste; o resultado é o do método clássico e deve ser lido com cautela",
                "minimo_por_classe")
        por_unidade = [int(x) for x in por_unidade]
    except ValueError as erro:
        if str(erro).startswith("Não há classes distintas"):
            motivo = str(erro).split(": ", 1)[1] if ": " in str(erro) else (
                "nenhuma divisão dos textos se mostrou diferente do que o acaso produziria; "
                "o vocabulário é muito homogêneo ou há pouco texto")
            reg("perguntar", "classificação", "não surgiram classes distintas",
                motivo + ". Reduza o «Mínimo por classe» em Grupos ou tire os textos fora do tema.")
            return res
        return parar(f"o cálculo falhou ({erro})")
    except Exception as erro:
        return parar(f"o cálculo falhou ({type(erro).__name__}: {erro})")
    classes = por_unidade if de_cada is None else [por_unidade[u] for u in de_cada]
    res["unidades"], res["classes_unidades"] = unidades, por_unidade
    nome_unidade = "textos" if modo == "textos" else "segmentos"
    if modo == "textos":
        reg("decidido", "método", "classificação sobre os textos inteiros", "cada texto fica em uma classe só",
            "classificacao")
    else:
        reg("decidido", "método", "classificação hierárquica descendente sobre os segmentos", "inspirada em Reinert, com parada por teste de aleatorização", "classificacao")
    res["classes"] = classes
    res["arvore"] = galhos[0]
    n = Counter(k for k in por_unidade if k)
    retidos = sum(n.values()) / len(por_unidade)
    reg("decidido", "classificação", f"{len(n)} classe{'s' if len(n) != 1 else ''}; {retidos:.0%} dos {nome_unidade} classificados",
        f"até {divisoes} divisões (um grupo só é dividido quando a divisão supera o que o acaso produziria) "
        "e tamanho mínimo de classe automático",
        "divisoes, minimo_por_classe")
    if len(n) < 2:
        reg("perguntar", "classificação", "não surgiram classes distintas", "o vocabulário é muito homogêneo ou há pouco texto")
    elif retidos < 0.75:
        reg("conferir", "classificação", f"menos de 75% dos {nome_unidade} classificados",
            "referência usual para aproveitamento; avalie o corpus antes de interpretar", "tamanho_segmento")
    return res


def agrupar(decisoes, ordem):
    """Junta a mesma decisão tomada em vários arquivos, para o relatório não repetir linhas."""
    grupos = {}
    for d in decisoes:
        grupos.setdefault((d["nivel"], d["decisao"], d["motivo"], d["ajuste"]), []).append(d)
    for chave, itens in sorted(grupos.items(), key=lambda g: ordem[g[0][0]]):
        assuntos = [d["assunto"] for d in itens]
        nomes = assuntos[0] if len(assuntos) == 1 else (
            f"{len(assuntos)} arquivos ({', '.join(assuntos[:3])}{'…' if len(assuntos) > 3 else ''})")
        yield dict(zip(("nivel", "decisao", "motivo", "ajuste"), chave), assunto=nomes,
                   exemplo=next((d["exemplo"] for d in itens if d.get("exemplo")), ""))


def salvar(res, pasta):
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    if res.get("corpus") and res["corpus"].segmentos and not res.get("gravado"):
        gravar(res, pasta, res["ajustes"], res["registro"])       # também registra decisões
        res["gravado"] = True
    ordem = {"perguntar": 0, "conferir": 1, "decidido": 2}
    titulos = {"perguntar": "Preciso que você decida", "conferir": "Decidi, mas vale conferir", "decidido": "Decidido"}
    md = ["# O que o programa fez"]
    ultimo = None
    for d in agrupar(res["decisoes"], ordem):
        if d["nivel"] != ultimo:
            ultimo = d["nivel"]
            md.append(f"\n## {titulos[ultimo]}\n")
        md.append(f"- **{d['assunto']}**: {d['decisao']}" + (f" ({d['motivo']})" if d["motivo"] else "")
                  + (f" — por exemplo: “{d['exemplo']}”" if d["exemplo"] else "")
                  + (f" [ajuste: {d['ajuste']}]" if d["ajuste"] else ""))
    (pasta / "decisoes.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (pasta / "decisoes.json").write_text(json.dumps(res["decisoes"], ensure_ascii=False, indent=1), encoding="utf-8")
    c = res.get("corpus")
    if c:
        with open(pasta / "segmentos.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["segmento", "classe", "origem", "variaveis", "texto_preparado"])
            for i, (t, s) in enumerate(c.segmentos):
                v = " ".join(f"{a}={b}" for a, b in c.textos[t].variaveis.items())
                w.writerow([i + 1, res["classes"][i] if res["classes"] else "", c.textos[t].origem, v, s])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("caminhos", nargs="+")
    p.add_argument("--dicionarios", required=True)
    p.add_argument("--ajustes")
    p.add_argument("--saida", default="resultado")
    a = p.parse_args()
    saida = Path(a.saida).resolve()
    if any(Path(c).resolve() in [saida, *saida.parents] for c in a.caminhos if Path(c).is_dir()):
        sys.exit("A pasta de saída não pode ficar dentro da pasta de entrada.")
    res = analisar(a.caminhos, a.dicionarios, json.load(open(a.ajustes, encoding="utf-8")) if a.ajustes else None)
    salvar(res, saida)
    print((saida / "decisoes.md").read_text(encoding="utf-8"))

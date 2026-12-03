"""Lê TXT, DOCX, planilhas e PDF e decide como transformá-los em textos para análise.

Regra: os originais só são lidos. Toda decisão fica registrada com o motivo e o ajuste
que a muda. O que não dá para decidir com segurança vira pergunta, e o texto é mantido.
"""
import itertools
import csv, io, re, unicodedata, zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

import importar
from preparo import Texto, ler_corpus_marcado

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
ENTREVISTA = {"entrevistador", "entrevistadora", "entrevistador(a)", "pesquisador", "pesquisadora",
              "pesquisador(a)", "moderador", "moderadora", "mediador", "mediadora", "entrevistadores",
              "pesquisadores"}
TALVEZ_ENTREVISTA = {"e", "p", "m", "q", "pergunta", "pesq", "entrev", "ent"}
NAO_E_FALANTE = {"obs", "observação", "exemplo", "ex", "nota", "fonte", "resumo", "tema", "data",
                 "local", "duração", "título", "atenção", "ou seja", "assim"}
ANOTACAO = re.compile(
    r"[\[\(]\s*(?:risos?|rindo|inaud[ií]vel|inintelig[ií]vel|incompreens[ií]vel|pausa(?: longa| curta)?|"
    r"sil[êe]ncio|choro|tosse|suspiros?|interrup[çc][ãa]o|ru[ií]dos?|barulho)\s*[\]\)]", re.I)
TEMPO = re.compile(r"[\[\(]\s*\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?\s*[\]\)]|^\s*\d{1,2}:\d{2}:\d{2}(?:[.,]\d+)?\s*", re.M)
ROTULO = re.compile(r"^[ \t]*([^\W\d_][^:\n]{0,29}?)[ \t]*:(?:[ \t]+|$)(.*)$")


class Registro:
    def __init__(self):
        self.itens = []

    def __call__(self, nivel, assunto, decisao, motivo="", ajuste="", exemplo=""):
        # nivel: decidido | conferir | perguntar
        self.itens.append(dict(nivel=nivel, assunto=assunto, decisao=decisao, motivo=motivo, ajuste=ajuste, exemplo=exemplo))


def _por_arquivo(ajustes, chave, nome, padrao=None):
    v = ajustes.get(chave, padrao)
    return v.get(nome, padrao) if isinstance(v, dict) else v


# ---------------------------------------------------------------- leitura
def decodificar(dados, nome, reg, ajustes):
    forcada = _por_arquivo(ajustes, "codificacao", nome)
    if forcada:
        reg("decidido", nome, f"codificação {forcada}", "escolhida por você", "codificacao")
        return dados.decode(forcada)
    if dados[:2] in (b"\xff\xfe", b"\xfe\xff"):
        cod = "utf-16"
    else:
        try:
            t = dados.decode("utf-8-sig")
            reg("decidido", nome, "codificação UTF-8", "o arquivo é UTF-8 válido", "codificacao")
            return t
        except UnicodeDecodeError:
            comuns = "áàâãéêíóôõúçÁÀÂÃÉÊÍÓÔÕÚÇ"
            nota = {c: sum(x in comuns for x in dados.decode(c, "replace")) for c in ("cp1252", "mac_roman")}
            cod = max(nota, key=nota.get)
    reg("conferir", nome, f"codificação {cod}", "não é UTF-8; escolhida pela que produz mais acentos do português",
        "codificacao")
    return dados.decode(cod, "replace")


def ler_docx(caminho, reg):
    with zipfile.ZipFile(caminho) as z:
        raiz = ET.fromstring(z.read("word/document.xml"))
        extras = [n for n in z.namelist() if re.match(r"word/(footnotes|endnotes|header\d*|footer\d*|comments)\.xml", n)]

    def texto(p):
        s = []
        for e in p.iter():
            if e.tag == W + "t":
                s.append(e.text or "")
            elif e.tag in (W + "tab",):
                s.append(" ")
            elif e.tag in (W + "br", W + "cr"):
                s.append("\n")
        return "".join(s)

    linhas = []
    for bloco in raiz.find(W + "body"):
        if bloco.tag == W + "p":
            linhas.append(texto(bloco))
        else:
            for tr in bloco.iter(W + "tr"):
                celulas = [" ".join(texto(p) for p in tc.iter(W + "p")).strip() for tc in tr.findall(W + "tc")]
                if len(celulas) == 2 and 0 < len(celulas[0]) <= 30:
                    linhas.append(celulas[0].rstrip(":") + ": " + celulas[1])
                else:
                    linhas.append(" ".join(celulas))
    if extras:
        reg("decidido", caminho.name, "cabeçalhos, rodapés, notas e comentários do Word ficaram de fora",
            "não fazem parte do corpo do texto")
    return "\n".join(linhas)


def ler_pdf(caminho, reg):
    try:
        from pypdf import PdfReader
    except ImportError:
        reg("perguntar", caminho.name, "PDF não lido", "falta o componente de leitura de PDF (pypdf)")
        return ""
    paginas = [(p.extract_text() or "").split("\n") for p in PdfReader(str(caminho)).pages]
    chave = lambda l: re.sub(r"\d+", "#", l.strip())
    bordas = Counter(k for p in paginas for k in {chave(l) for l in p[:2] + p[-2:]} if k)
    repetidas = {k for k, n in bordas.items() if len(paginas) >= 3 and n >= 0.6 * len(paginas)}
    saida = []
    for p in paginas:
        for i, l in enumerate(p):
            borda = i < 2 or i >= len(p) - 2
            if borda and (chave(l) in repetidas or re.fullmatch(r"\s*\d{1,4}\s*", l)):
                continue
            saida.append(l)
    t = "\n".join(saida)
    t, n = re.subn(r"(?<=[a-zà-ú])-\n(?=[a-zà-ú])", "", t)
    if not t.strip():
        reg("perguntar", caminho.name, "PDF sem texto", "parece digitalizado; precisa de reconhecimento de texto (OCR)")
    else:
        reg("conferir", caminho.name,
            f"retirados cabeçalhos/rodapés repetidos ({len(repetidas)}) e unidas {n} palavras partidas no fim da linha",
            "a extração de PDF costuma ter erros; confira o texto")
    return t


def ler_xlsx(caminho, reg):
    with zipfile.ZipFile(caminho) as z:
        nomes = z.namelist()
        comp = []
        if "xl/sharedStrings.xml" in nomes:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(S + "si"):
                comp.append("".join(t.text or "" for t in si.iter(S + "t")))
        folhas = sorted((n for n in nomes if re.match(r"xl/worksheets/sheet\d+\.xml", n)),
                        key=lambda n: int(re.findall(r"\d+", n)[-1]))
        if len(folhas) > 1:
            reg("conferir", caminho.name, f"lida só a primeira aba de {len(folhas)}", "uma aba por vez")
        linhas = []
        for row in ET.fromstring(z.read(folhas[0])).iter(S + "row"):
            cel = {}
            for c in row.findall(S + "c"):
                letras = re.match(r"[A-Z]+", c.get("r", "A")).group()
                col = 0
                for ch in letras:
                    col = col * 26 + ord(ch) - 64
                v = c.find(S + "v")
                if c.get("t") == "s" and v is not None:
                    cel[col - 1] = comp[int(v.text)]
                elif c.get("t") == "inlineStr":
                    cel[col - 1] = "".join(t.text or "" for t in c.iter(S + "t"))
                else:
                    cel[col - 1] = v.text if v is not None else ""
            if cel:
                linhas.append([cel.get(i, "") for i in range(max(cel) + 1)])
    return linhas


def ler_csv(texto):
    def nota(sep):
        # o separador certo dá o mesmo número de colunas no cabeçalho e nas linhas (aspas respeitadas)
        linhas = [l for l in itertools.islice(csv.reader(io.StringIO(texto), delimiter=sep), 200) if any(l)]
        if not linhas or len(linhas[0]) < 2:
            return (0, 0, 0)
        n = len(linhas[0])
        return (1, sum(len(l) == n for l in linhas) / len(linhas), n)

    sep = max(";\t,", key=nota)
    return [l for l in csv.reader(io.StringIO(texto), delimiter=sep) if any(c.strip() for c in l)]


# ---------------------------------------------------------------- interpretação
def nome_curto(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s) or "x"


def tabela_para_textos(linhas, nome, reg, ajustes):
    if len(linhas) < 2:
        reg("perguntar", nome, "planilha sem linhas de dados", "esperava um cabeçalho e ao menos uma linha")
        return []
    cab = [c.strip() or f"coluna{i + 1}" for i, c in enumerate(linhas[0])]
    dados = [[(l[i].strip() if i < len(l) else "") for i in range(len(cab))] for l in linhas[1:]]
    palavras = [sum(len(l[i].split()) for l in dados) / len(dados) for i in range(len(cab))]
    escolhida = _por_arquivo(ajustes, "coluna_texto", nome)
    if escolhida in cab:
        alvo = cab.index(escolhida)
        reg("decidido", nome, f"texto na coluna “{escolhida}”", "escolhida por você", "coluna_texto")
    else:
        alvo = max(range(len(cab)), key=palavras.__getitem__)
        if palavras[alvo] < 3:
            reg("perguntar", nome, "não achei coluna de texto",
                "nenhuma coluna tem, em média, 3 palavras ou mais", "coluna_texto")
            return []
        reg("decidido", nome, f"texto na coluna “{cab[alvo]}”",
            f"é a de respostas mais longas (média de {palavras[alvo]:.0f} palavras)", "coluna_texto")
    outras = [cab[i] for i in range(len(cab)) if i != alvo and palavras[i] >= 8
              and len({l[i] for l in dados}) > 0.8 * len(dados)]
    if outras:
        reg("perguntar", nome, f"há outras colunas de texto, não analisadas: {', '.join(outras)}",
            "juntar perguntas diferentes muda o resultado", "coluna_texto")
    variaveis = {}
    for i, c in enumerate(cab):
        if i == alvo or c in outras:
            continue
        valores = {l[i] for l in dados if l[i]}
        if 1 < len(valores) <= max(12, len(dados) // 3) and len(valores) < len(dados):
            variaveis[i] = c
        elif valores:
            motivo = "um valor só" if len(valores) == 1 else "valores quase todos diferentes (parece identificação)"
            reg("decidido", nome, f"coluna “{c}” não virou variável", motivo, "variaveis")
    pedidas = _por_arquivo(ajustes, "variaveis", nome)
    if pedidas is not None:
        variaveis = {i: c for i, c in enumerate(cab) if c in pedidas and i != alvo}
    if variaveis:
        reg("decidido", nome, "variáveis: " + ", ".join(variaveis.values()),
            "colunas com poucos valores que se repetem" if pedidas is None else "escolhidas por você", "variaveis")
    textos = []
    for n, l in enumerate(dados, 2):
        if l[alvo]:
            textos.append(Texto(l[alvo], {c: l[i] for i, c in variaveis.items() if l[i]}, f"{nome}, linha {n}"))
    vazias = len(dados) - len(textos)
    if vazias:
        reg("decidido", nome, f"{vazias} linhas sem resposta ficaram de fora", "célula de texto vazia")
    reg("decidido", nome, f"{len(textos)} textos, um por linha", "cada linha é uma resposta")
    return textos


def separar_falas(texto):
    """Devolve ([(rótulo ou None, linha)], rótulos reconhecidos, linhas duvidosas)."""
    marcas = []
    for linha in texto.split("\n"):
        m = ROTULO.match(linha)
        r = m and m.group(1).strip()
        if r and (len(r.split()) > 4 or r.lower() in NAO_E_FALANTE or re.search(r"[.!?,;]", r.replace(". ", " "))):
            r = None
        marcas.append((r, m.group(2) if r else None, linha))
    n = Counter(r.lower() for r, _, _ in marcas if r)
    repetidos = {r for r, k in n.items() if k >= 2}
    formato = lambda r: re.sub(r"\d+", "#", r)
    formatos = {formato(r) for r in repetidos if re.search(r"\d", r)}
    validos = repetidos | {r for r in n if formato(r) in formatos or r in ENTREVISTA}
    conhecido = any(r in ENTREVISTA for r in n) and len(n) >= 2
    if conhecido:
        validos |= set(n)
    if not (conhecido or (len(repetidos) >= 2 and sum(n[r] for r in repetidos) >= 4)):
        return None, {}, []
    falas, rotulos, duvidas = [], {}, []
    atual = None
    for r, resto, linha in marcas:
        if r and r.lower() in validos:
            atual = r.lower()
            rotulos.setdefault(atual, r)
            falas.append((atual, resto))
        else:
            if r:
                duvidas.append(r)
            falas.append((atual, linha))
    return falas, rotulos, duvidas


def limpar_transcricao(texto, nome, reg, ajustes):
    if _por_arquivo(ajustes, "remover_anotacoes", nome, True) is False:
        return texto
    achadas = Counter(a.lower() for a in ANOTACAO.findall(texto))
    texto = ANOTACAO.sub(" ", texto)
    texto, tempos = TEMPO.subn(" ", texto)
    if achadas:
        reg("decidido", nome, "anotações retiradas: " + ", ".join(f"{a} ×{k}" for a, k in achadas.most_common()),
            "são marcas de quem transcreveu, não fala", "remover_anotacoes")
    if tempos:
        reg("decidido", nome, f"{tempos} marcas de tempo retiradas", "não são fala", "remover_anotacoes")
    outras = Counter(re.findall(r"\[[^\]\n]{1,40}\]", texto))
    if outras:
        reg("perguntar", nome, "trechos entre colchetes mantidos: " + ", ".join(list(outras)[:8]),
            "não sei se são fala ou observação sua")
    return texto


def documento_para_textos(texto, caminho, reg, ajustes):
    nome = caminho.name
    texto = texto.replace("\r\n", "\n").replace("\r", "\n").replace("﻿", "")
    if re.search(r"^\*\*\*\*", texto, re.M):
        textos = ler_corpus_marcado(texto)
        numero = {}
        for t in textos:
            i = numero.setdefault(t.uci, len(numero) + 1)
            t.origem = f"{nome}, texto {i}" + (f", {t.tematica.lstrip('-*')}" if t.tematica else "")
            t.uci = f"{nome}#{i}"
        reg("decidido", nome, f"corpus marcado (****): {len(numero)} textos"
            + (f" ({len(textos)} partes com temática)" if len(textos) > len(numero) else ""), "há linhas começando por ****")
        antes = texto[: texto.index("****")].strip()
        if antes:
            reg("conferir", nome, "há texto antes da primeira linha ****, que ficou de fora",
                f"começa com “{antes[:40]}”")
        return textos
    texto = limpar_transcricao(texto, nome, reg, ajustes)
    falas, rotulos, duvidas = separar_falas(texto)
    if falas is None or _por_arquivo(ajustes, "separar_falantes", nome, True) is False:
        reg("decidido", nome, "um texto só (documento corrido)", "não há falas identificadas", "separar_falantes")
        marcadas = Counter(m.group(1).strip().lower() for m in map(ROTULO.match, texto.split("\n")) if m)
        if any(r in ENTREVISTA and k >= 2 for r, k in marcadas.items()):
            reg("perguntar", nome, "parece entrevista em que só quem pergunta está marcado; as perguntas entraram na análise",
                "marque quem responde (por exemplo “Professora:”) para eu separar")
        return [Texto(texto, {"arquivo": nome_curto(caminho.stem)}, nome)] if texto.strip() else []
    fora = set()
    sobraria = {r for r, linha in falas if r and linha.strip()
                and r not in ENTREVISTA and r not in {f.lower() for f in ajustes.get("falantes_fora", [])}}
    pedidos_fora = {f.lower() for f in ajustes.get("falantes_fora", [])}
    pedidos_dentro = {f.lower() for f in ajustes.get("falantes_dentro", [])}
    for r, original in rotulos.items():
        if r in pedidos_dentro:
            reg("decidido", nome, f"falas de “{original}” entram", "pedido por você", "falantes_dentro")
        elif r in pedidos_fora:
            fora.add(r)
            reg("decidido", nome, f"falas de “{original}” fora da análise", "pedido por você", "falantes_fora")
        elif r in ENTREVISTA and not sobraria:
            reg("perguntar", nome, f"todos os falantes parecem conduzir a entrevista; mantive “{original}”",
                "retirar todos apagaria o arquivo inteiro", "falantes_fora")
        elif r in ENTREVISTA:
            fora.add(r)
            reg("decidido", nome, f"falas de “{original}” fora da análise", "o nome indica quem conduz a entrevista",
                "falantes_dentro")
        elif r in TALVEZ_ENTREVISTA:
            reg("perguntar", nome, f"“{original}” é quem entrevista? Por enquanto as falas entram",
                "a sigla pode ser de entrevistador ou de participante", "falantes_fora")
    if duvidas:
        reg("conferir", nome, "linhas com dois-pontos tratadas como continuação da fala anterior: "
            + ", ".join(sorted(set(duvidas))[:8]), "aparecem uma vez só; podem ser outro participante")
    partes, preambulo = {}, []
    for r, linha in falas:
        if r is None:
            preambulo.append(linha)
        elif r not in fora and linha.strip():
            partes.setdefault(r, []).append(linha.strip())
    if any(l.strip() for l in preambulo):
        trecho = " ".join(l.strip() for l in preambulo if l.strip())
        reg("conferir", nome, "o que vem antes da primeira fala ficou de fora",
            "costuma ser título ou dados da entrevista", exemplo=trecho[:60])
    textos = []
    for r, ls in partes.items():
        junto = " ".join(l if l[-1] in ".!?…;:," else l + "." for l in ls)
        textos.append(Texto(junto, {"arquivo": nome_curto(caminho.stem), "falante": nome_curto(rotulos[r])},
                            f"{nome}, {rotulos[r]}"))
    reg("decidido", nome, f"transcrição separada por falante ({len(textos)} com texto na análise)",
        "falantes: " + ", ".join(rotulos.values()), "separar_falantes")
    return textos


def variaveis_do_nome(textos_por_arquivo, reg, ajustes):
    """E01_publica_inicial.docx → cada parte repetida entre arquivos vira variável."""
    nomes = [p.stem for p, _ in textos_por_arquivo]
    if len(nomes) < 4 or ajustes.get("variaveis_do_nome", True) is False:
        return
    partes = [re.split(r"[_\- ]+", n) for n in nomes]
    if len({len(p) for p in partes}) != 1 or len(partes[0]) < 2:
        return
    for j in range(len(partes[0])):
        valores = [nome_curto(p[j]) for p in partes]
        distintos = set(valores)
        if 1 < len(distintos) <= max(2, len(nomes) // 2):
            for (_, textos), v in zip(textos_por_arquivo, valores):
                for t in textos:
                    t.variaveis[f"nome{j + 1}"] = v
            reg("conferir", "nomes dos arquivos", f"parte {j + 1} do nome virou a variável “nome{j + 1}” "
                f"({', '.join(sorted(distintos)[:6])})", "os arquivos seguem um padrão; renomeie a variável",
                "variaveis_do_nome")


def ler(caminhos, ajustes=None):
    """Lê arquivos ou pastas. Devolve (textos, registro de decisões)."""
    ajustes, reg = ajustes or {}, Registro()
    arquivos = []
    for c in map(Path, caminhos):
        arquivos += sorted(p for p in c.rglob("*") if p.is_file()) if c.is_dir() else [c]
    por_arquivo, vistos = [], {}
    for p in arquivos:
        ext = p.suffix.lower()
        if p.name.startswith((".", "~$")):
            continue
        try:
            dados = p.read_bytes()
            if dados in vistos:
                reg("conferir", p.name, "não lido: cópia idêntica de " + vistos[dados], "evita contar duas vezes")
                continue
            vistos[dados] = p.name
            if ext in (".txt", ".md", ""):
                conteudo = decodificar(dados, p.name, reg, ajustes).replace("\r\n", "\n")
                textos = documento_para_textos(conteudo, p, reg, ajustes)
            elif ext == ".odt":
                textos = documento_para_textos(importar.ler_odt(p), p, reg, ajustes)
            elif ext == ".docx":
                textos = documento_para_textos(ler_docx(p, reg), p, reg, ajustes)
            elif ext == ".pdf":
                textos = documento_para_textos(ler_pdf(p, reg), p, reg, ajustes)
            elif ext in (".csv", ".tsv"):
                linhas = ler_csv(decodificar(dados, p.name, reg, ajustes))
                textos = tabela_para_textos(linhas, p.name, reg, ajustes)
            elif ext == ".xlsx":
                textos = tabela_para_textos(ler_xlsx(p, reg), p.name, reg, ajustes)
            else:
                reg("perguntar", p.name, "não lido", f"formato {ext} não aceito; salve como DOCX, ODT, TXT, XLSX, CSV ou PDF")
                continue
        except Exception as erro:
            reg("perguntar", p.name, "não consegui ler", f"arquivo danificado ou protegido ({type(erro).__name__})")
            continue
        if textos:
            por_arquivo.append((p, textos))
    variaveis_do_nome(por_arquivo, reg, ajustes)
    textos = [t for _, ts in por_arquivo for t in ts]
    repetidos = sum(k - 1 for k in Counter(" ".join(t.conteudo.split()) for t in textos).values())
    if repetidos:
        reg("conferir", "corpus", f"{repetidos} textos repetidos, mantidos",
            "respostas iguais podem ser legítimas ou colagem duplicada")
    return textos, reg

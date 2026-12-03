"""Importação de documentos OpenDocument (.odt)."""
import re
import zipfile
import xml.etree.ElementTree as ET

_TEXTO = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
_OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
_SVG = "{urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0}"
_PARAGRAFOS = {_TEXTO + "p", _TEXTO + "h"}
_IGNORADOS = {_OFFICE + "annotation", _OFFICE + "annotation-end", _OFFICE + "binary-data",
              _TEXTO + "tracked-changes", _TEXTO + "note-citation", _SVG + "title", _SVG + "desc"}


def _literal(texto):
    """Espaço em branco do XML vale um só espaço (regra do OpenDocument)."""
    return re.sub(r"[ \t\r\n]+", " ", texto or "")


def _paragrafo(elemento, linhas):
    partes, depois = [], []  # notas e caixas de texto saem depois do parágrafo

    def percorrer(e):
        partes.append(_literal(e.text))
        for filho in e:
            if filho.tag == _TEXTO + "s":
                partes.append(" " * int(filho.get(_TEXTO + "c", "1")))
            elif filho.tag == _TEXTO + "tab":
                partes.append("\t")
            elif filho.tag == _TEXTO + "line-break":
                partes.append("\n")
            elif filho.tag in _PARAGRAFOS:
                _paragrafo(filho, depois)
            elif filho.tag not in _IGNORADOS:
                if filho.tag.endswith(("}note-body", "}text-box")):
                    _blocos(filho, depois)
                else:
                    percorrer(filho)
            partes.append(_literal(filho.tail))

    percorrer(elemento)
    if partes[0].startswith(" "):  # espaço literal no começo do parágrafo é descartado
        partes[0] = partes[0][1:]
    linhas.append("".join(partes))
    linhas.extend(depois)


def _blocos(elemento, linhas):
    for filho in elemento:
        if filho.tag in _PARAGRAFOS:
            _paragrafo(filho, linhas)
        elif filho.tag not in _IGNORADOS:
            _blocos(filho, linhas)


def ler_odt(caminho):
    """Texto de um .odt, um parágrafo ou título por linha."""
    try:
        with zipfile.ZipFile(caminho) as pacote:
            raiz = ET.fromstring(pacote.read("content.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as erro:
        raise ValueError(f"Não é um arquivo .odt válido: {caminho}") from erro
    corpo = raiz.find(f"{_OFFICE}body/{_OFFICE}text")
    if corpo is None:
        raise ValueError(f"O arquivo não contém um documento de texto: {caminho}")
    linhas = []
    _blocos(corpo, linhas)
    return "\n".join(linhas)

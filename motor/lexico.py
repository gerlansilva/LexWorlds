"""Léxico do português: um arquivo "forma<TAB>lema<TAB>classe", comprimido ou não.

São milhões de formas flexionadas, e um corpus usa só alguns milhares: lê-se o arquivo uma vez,
guardando apenas as formas pedidas.
"""
import gzip
from pathlib import Path

NOMES = ("lexico_pt.tsv.gz", "lexico_pt.tsv")


def achar(pasta):
    return next((Path(pasta) / n for n in NOMES if (Path(pasta) / n).exists()), None)


class Lexico:
    def __init__(self, caminho):
        self.caminho = Path(caminho)

    def buscar(self, formas):
        """{forma: [lema, classe]} para as formas que o léxico conhece."""
        pedidas, achadas = set(formas), {}
        abrir = gzip.open if self.caminho.suffix == ".gz" else open
        with abrir(self.caminho, "rt", encoding="utf-8") as f:
            for linha in f:
                forma, _, resto = linha.partition("\t")
                if forma in pedidas:
                    achadas[forma] = resto.rstrip("\r\n").split("\t")
        return achadas

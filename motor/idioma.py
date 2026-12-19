"""Detector de idioma por palavras funcionais, sem bibliotecas (Python puro; roda no Pyodide).

Ideia: palavras gramaticais (artigos, preposições, conjunções, pronomes, auxiliares) são as mais frequentes em
qualquer texto e quase sempre bastam para separar pt, en e es. Comparamos SEM acento, para que resumos sem
acentos (comuns em bases) funcionem. Palavras que aparecem em mais de uma lista (ex.: "de", "a", "no") não votam.
Sinais extras: letras (ã õ ñ ç ¿ ¡) e terminações (-ção/-cao, -ción/-cion, -tion, -ing).
"""
import re
import unicodedata

_PT = ("de da do das dos em no na nos nas um uma uns umas o a os as e ou mas que se por para com como mais menos "
       "ao aos pelo pela pelos pelas entre sobre sob ate apos desde sem ja nao sim muito muitos muitas pouco "
       "este esta estes estas esse essa esses essas isso isto aquele aquela eles elas ele ela nos voce voces "
       "foi foram sao era eram ser sera serao tem tinha tinham ter haver ha houve sido sendo estar estao estava "
       "seu sua seus suas nosso nossa onde quando quem qual quais cujo tambem ainda apenas somente porque "
       "pois portanto assim entao ha cada outro outra outros outras mesmo mesma todo toda todos todas "
       "neste nesta nestes nestas deste desta destes destas nesse nessa dele dela deles delas num numa "
       "segundo conforme durante atraves ante contra perante tal tais algum alguma alguns algumas nenhum "
       "nenhuma ao pode podem podem deve devem foram fez fazer feito foi vez veses").split()
_EN = ("the of and to in is are was were be been being a an that this these those it its for on with as by at from "
       "or not but which who whom whose their there they we our us you your he she his her him have has had having "
       "do does did done can could will would shall should may might must than then when where while what how "
       "why also more most less least such other another each both between among into over under about after "
       "before during through within without against only very however thus therefore although because since "
       "if so no nor all any some many much few several one two three first second per via upon whether").split()
_ES = ("el la los las un una unos unas de del al y o pero que se por para con como mas menos entre sobre sin "
       "hasta desde ya no si muy mucho muchos muchas poco este esta estos estas ese esa esos esas eso esto "
       "aquel aquella ellos ellas ella nosotros ustedes fue fueron son era eran ser sera seran tiene tenia "
       "tener haber hay hubo sido siendo estar estan estaba su sus nuestro nuestra donde cuando quien cual "
       "cuales tambien aun solo solamente porque pues asi entonces cada otro otra otros otras mismo misma "
       "todo toda todos todas segun durante mediante contra tal tales algun alguna algunos algunas ningun "
       "puede pueden debe deben lo le les me te nos os mi tu otros").split()
_FR = ("le la les un une des du de et ou mais que qui dans pour par avec sur sous sans est sont etait ete etre "
       "ce cette ces il elle ils elles nous vous leur leurs son sa ses au aux pas plus tres aussi comme").split()
_IT = ("il lo la i gli le un uno una di del della dei delle e o ma che in per con su tra fra come piu non sono "
       "era erano essere ha hanno questo questa questi queste nel nella nei nelle degli alle agli").split()
_DE = ("der die das den dem des ein eine einer eines und oder aber dass nicht ist sind war waren sein mit von zu "
       "im in auf fur bei nach uber auch wie als wir sie es ich du ihr").split()
LISTAS = {"pt": set(_PT), "en": set(_EN), "es": set(_ES), "fr": set(_FR), "it": set(_IT), "de": set(_DE)}
LISTAS_MIN = {k: set(v) for k, v in LISTAS.items()}

def _sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")

_PALAVRA = re.compile(r"[^\W\d_]+", re.U)
# palavras que votam: as que estão em uma só lista (as ambíguas, como "de", "a", "no", "me", não votam)
_conta = {}
for _l, _s in LISTAS.items():
    for _w in _s:
        _conta.setdefault(_w, set()).add(_l)
EXCLUSIVAS = {l: {w for w, ls in _conta.items() if ls == {l}} for l in LISTAS}

_SUF = {"pt": ("cao", "coes", "dade", "dades", "agem"),
        "es": ("cion", "ciones", "dad", "dades"),
        "en": ("tion", "tions", "ing", "ity", "ities", "ness")}

def pontuar(texto):
    """Pontos por idioma: palavras exclusivas (peso 1), terminações (0,5 por palavra) e letras (peso 2)."""
    bruto = unicodedata.normalize("NFC", texto).lower()
    pts = {l: 0.0 for l in LISTAS}
    pts["pt"] += 2 * len(re.findall(r"[ãõ]", bruto)) + 0.5 * len(re.findall(r"ç", bruto))
    pts["es"] += 3 * len(re.findall(r"[ñ¿¡]", bruto))
    palavras = [_sem_acento(p) for p in _PALAVRA.findall(bruto)]
    for p in palavras:
        ls = _conta.get(p)
        if ls:
            for l in ls:
                pts[l] += 1.0 / len(ls)
        if len(p) > 5:
            for l, sufs in _SUF.items():
                if p.endswith(sufs):
                    pts[l] += 0.5
    return pts, len(palavras)

def detectar(texto, minimo=None, folga=1.5):
    """(código, confiança 0–1). Devolve ("?", 0) quando não há sinal suficiente ou há empate.
    minimo: pontos exigidos; por padrão 2 em textos longos e menos em textos curtos (20% das palavras, de 1 a 2)."""
    pts, n = pontuar(texto)
    if minimo is None:
        minimo = max(1.0, min(2.0, 0.2 * n))
    ordem = sorted(pts.items(), key=lambda x: -x[1])
    (a, pa), (b, pb) = ordem[0], ordem[1]
    if n == 0 or pa < minimo or pa < folga * pb:
        # textos curtíssimos: aceita 1 ponto se o segundo for 0
        if n and pa >= 1 and pb == 0 and n <= 6:
            return a, round(min(1, pa / 3), 2)
        return "?", 0.0
    return a, round(min(1.0, (pa - pb) / max(pa, 1)), 2)

def por_sentenca(texto):
    """Idioma de cada sentença: [(sentença, código)]; serve para resumos com versão em outro idioma."""
    partes = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", texto) if s.strip()]
    return [(s, detectar(s, minimo=2.0)[0]) for s in partes]

def principal(texto):
    """Idioma da maioria das palavras e a parte do texto que está nele (0–1)."""
    cont, total = {}, 0
    for s, c in por_sentenca(texto):
        n = len(_PALAVRA.findall(s))
        cont[c] = cont.get(c, 0) + n
        total += n
    if not total:
        return "?", 0.0
    c = max(cont, key=cont.get)
    return c, round(cont[c] / total, 2)

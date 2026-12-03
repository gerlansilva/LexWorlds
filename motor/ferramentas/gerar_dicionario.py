"""Monta o léxico do LexWorlds a partir das listas do MorphoBr (Apache-2.0).

Uso: python3 -I gerar_dicionario.py PASTA_COM_nouns_adjectives_adverbs_verbs SAIDA.tsv.gz

Entrada: linhas "forma<TAB>lema+CLASSE+traços". Saída: "forma<TAB>lema<TAB>classe", uma análise por forma.
O MorphoBr não traz artigos, preposições, pronomes nem conjunções, e não diz qual análise é a mais comum;
as listas e a ordem de preferência abaixo são critério deste programa.
"""
import gzip, sys
from collections import defaultdict
from pathlib import Path

# ---- palavras gramaticais: classe -> formas (lema = a própria forma, salvo "forma=lema")
FECHADAS = {
    "art_def": "o a=o os=o as=o",
    "art_ind": "um uma=um uns=um umas=um",
    "pre": """de em para por com sem sob sobre entre até após ante contra desde perante trás durante mediante conforme
        do=de da=de dos=de das=de no=em na=em nos=em nas=em ao=a aos=a à=a às=a pelo=por pela=por pelos=por pelas=por
        dum=de duma=de duns=de dumas=de num=em numa=em nuns=em numas=em pra=para pro=para pras=para pros=para""",
    "con": """e ou mas porém contudo todavia entretanto porque pois que se como quando enquanto embora caso logo portanto
        nem conquanto porquanto""",
    "pro_per": """eu tu ele ela=ele nós vós eles=ele elas=ele me te se lhe lhes=lhe mim ti si comigo contigo consigo
        conosco convosco você vocês=você lo=o la=o los=o las=o""",
    "pro_pos": """meu minha=meu meus=meu minhas=meu teu tua=teu teus=teu tuas=teu seu sua=seu seus=seu suas=seu
        nosso nossa=nosso nossos=nosso nossas=nosso vosso vossa=vosso vossos=vosso vossas=vosso dele dela=dele
        deles=dele delas=dele""",
    "pro_dem": """este esta=este estes=este estas=este esse essa=esse esses=esse essas=esse aquele aquela=aquele
        aqueles=aquele aquelas=aquele isto isso aquilo deste=este desta=este destes=este destas=este desse=esse
        dessa=esse desses=esse dessas=esse daquele=aquele daquela=aquele daqueles=aquele daquelas=aquele neste=este
        nesta=este nestes=este nestas=este nesse=esse nessa=esse nesses=esse nessas=esse naquele=aquele
        naquela=aquele naqueles=aquele naquelas=aquele disto=isto disso=isso daquilo=aquilo nisto=isto nisso=isso
        naquilo=aquilo àquele=aquele àquela=aquele àquilo=aquilo""",
    "pro_ind": """algum alguma=algum alguns=algum algumas=algum nenhum nenhuma=nenhum todo toda=todo todos=todo
        todas=todo outro outra=outro outros=outro outras=outro muito muita=muito muitos=muito muitas=muito pouco
        pouca=pouco poucos=pouco poucas=pouco certo=certo vários várias=vários tanto tanta=tanto tantos=tanto
        tantas=tanto quanto quanta=quanto quantos=quanto quantas=quanto qualquer quaisquer=qualquer alguém ninguém
        tudo nada cada algo outrem mesmo mesma=mesmo mesmos=mesmo mesmas=mesmo próprio própria=próprio
        próprios=próprio próprias=próprio tal tais=tal""",
    "pro_rel": "qual quais=qual quem cujo cuja=cujo cujos=cujo cujas=cujo onde aonde",
    "adj_num": """dois duas=dois três quatro cinco seis sete oito nove dez onze doze treze catorze quatorze quinze
        dezesseis dezessete dezoito dezenove vinte trinta quarenta cinquenta sessenta setenta oitenta noventa cem
        cento mil milhão milhões=milhão primeiro primeira=primeiro segundo segunda=segundo terceiro
        terceira=terceiro""",
    "ono": "ah eh oh uh ahn hum hein né aham uhum ai ui opa ixe ué",
    "adv_sup": """não sim já ainda também só apenas mais menos bem mal muito aqui ali lá cá aí então assim agora hoje
        sempre nunca jamais depois antes talvez tão quase inclusive até mesmo realmente exatamente simplesmente
        totalmente geralmente principalmente justamente aliás enfim afinal daí""",
}
# verbos de ligação e auxiliares; verbos e nomes muito gerais (ficam como suplementares)
AUXILIARES = "ser estar ter haver ir ficar"
VERBOS_GERAIS = "poder dever querer saber fazer dizer dar ver vir achar começar continuar conseguir precisar passar"
NOMES_GERAIS = "coisa vez tipo parte forma maneira jeito modo gente momento questão sentido"
ADJETIVOS_GERAIS = "bom grande próprio mesmo certo possível determinado diverso"

# verbos muito usados: desempatam formas de dois verbos (ex.: "foi" é de "ser"), na ordem desta lista
COMUNS = (AUXILIARES + " " + VERBOS_GERAIS + """ falar gostar usar trabalhar ensinar aprender entender pensar levar
    trazer deixar chegar olhar mostrar buscar encontrar sentir viver conhecer pôr colocar tentar seguir criar tornar
    acabar pedir perder ouvir ler escrever contar ajudar chamar voltar sair entrar receber considerar apresentar
    acreditar perceber lembrar existir parecer permitir realizar desenvolver""").split()
# formas em que o verbo é muito mais comum que o nome ou adjetivo homógrafo
FORMA_DE_VERBO = """falo falamos acho acha achamos leva levo passa passo fica fico pode podem deve devem quer vai vem
    dá dou está estou são é tem têm vê sei sabe usa penso pensa gosta entende ensina aprende trabalha traz deixa chega
    começa precisa consegue sente vive era eram fui foi gosto gostamos""".split()


def sufixo_de_adjetivo(forma):
    return forma.rstrip("s").endswith(("vel", "vei", "oso", "osa", "ivo", "iva", "al", "ai", "ar",
                                       "nte", "ense", "ês"))


def ler(pasta):
    analises = defaultdict(set)                     # forma -> {(classe, lema, traços)}
    for sub, esperada in (("nouns", "N"), ("adjectives", "A"), ("adverbs", "ADV"), ("verbs", "V")):
        for arquivo in sorted(Path(pasta, sub).glob("*.dict")):
            with open(arquivo, encoding="utf-8") as f:
                for linha in f:
                    forma, _, analise = linha.strip().partition("\t")
                    partes = analise.split("+")
                    if len(partes) < 2 or not forma or " " in forma or "-" in forma:
                        continue
                    classe = partes[1].split(".")[0]
                    if classe == esperada:
                        analises[forma.lower()].add((classe, partes[0].lower(), tuple(partes[2:])))
    return analises


def escolher(forma, opcoes):
    """Uma análise (lema, classe) para a forma."""
    por = defaultdict(list)
    for classe, lema, tracos in opcoes:
        por[classe].append((lema, tracos))
    ordem = {v: i for i, v in enumerate(COMUNS)}
    verbo = None
    if por["V"]:
        lemas = {l for l, t in por["V"]}
        verbo = min(lemas, key=lambda l: (l != forma, ordem.get(l, len(ordem)), "PTPST" in str(por["V"]), len(l), l))
    if verbo and (forma == verbo or forma in FORMA_DE_VERBO):
        return verbo, "ver"                          # infinitivo, ou forma tipicamente verbal
    if por["ADV"] and (forma.endswith("mente") or not (por["N"] or por["A"])):
        return min(l for l, _ in por["ADV"]), "adv"
    nome = min((l for l, _ in por["N"]), key=lambda l: (l != forma, len(l), l), default=None)
    adjetivo = min((l for l, _ in por["A"]), key=lambda l: (l != forma, len(l), l), default=None)
    if nome and adjetivo:
        # "matemática", "estatística": o nome tem lema próprio, o adjetivo remete ao masculino
        if nome != adjetivo and (nome == forma or (nome.endswith("a") and adjetivo.endswith("o"))):
            return nome, "nom"
        return (adjetivo, "adj") if sufixo_de_adjetivo(forma) else (nome, "nom")
    if nome:
        return nome, "nom"
    if adjetivo:
        return adjetivo, "adj"
    return verbo, "ver"


def montar(analises):
    saida = {f: escolher(f, o) for f, o in analises.items()}
    # lemas muito gerais viram suplementares
    for lemas, classe, nova in ((AUXILIARES, "ver", "aux"), (VERBOS_GERAIS, "ver", "ver_sup"),
                                (NOMES_GERAIS, "nom", "nom_sup"), (ADJETIVOS_GERAIS, "adj", "adj_sup")):
        alvo = set(lemas.split())
        for forma, (lema, c) in list(saida.items()):
            if lema in alvo and c == classe:
                saida[forma] = (lema, nova)
    # infinitivo antes de pronome ("ensiná-lo" é lido como "ensiná lo")
    for forma, (lema, c) in list(saida.items()):
        if forma == lema and forma.endswith(("ar", "er", "ir")) and c in ("ver", "aux", "ver_sup"):
            curta = forma[:-2] + {"ar": "á", "er": "ê", "ir": "i"}[forma[-2:]]
            saida.setdefault(curta, (lema, c))
    for classe, texto in FECHADAS.items():
        for item in texto.split():
            forma, _, lema = item.partition("=")
            saida[forma] = (lema or forma, classe)
    return saida


def main(entrada, destino):
    lexico = montar(ler(entrada))
    with open(destino, "wb") as bruto, gzip.GzipFile(filename="", mode="wb", fileobj=bruto, mtime=0) as z:
        for forma in sorted(lexico):
            lema, classe = lexico[forma]
            z.write(f"{forma}\t{lema}\t{classe}\n".encode())
    print(len(lexico), "formas")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

"""Testes das planilhas: casos comuns e estragados. Uso: python3 testes/tabelas_teste.py"""
import csv, random, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from questionario import analisar_planilha

random.seed(4)
base = Path(tempfile.mkdtemp())


def rodar(nome, linhas, ajustes=None):
    p = base / f"{nome}.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        csv.writer(f, delimiter=";").writerows(linhas)
    saida = base / nome
    r = analisar_planilha(p, ajustes, saida)
    return r, saida


falhas = []
def confere(nome, cond):
    print(("ok    " if cond else "FALHA ") + nome)
    cond or falhas.append(nome)


perfis = [("urbana", "sim", "alta", "gosta"), ("rural", "não", "baixa", "evita"), ("campo", "talvez", "média", "tolera")]
linhas = [["id", "escola", "usa software", "confiança", "atitude", "idade"]]
for i in range(150):
    g = perfis[i % 3]
    linhas.append([i, *[v if random.random() < .85 else random.choice(perfis)[k] for k, v in enumerate(g)], random.randint(18, 70)])
r, s = rodar("quest", linhas)
confere("arquivos do questionário", all((s / n).exists() for n in
        ("frequencias.csv", "cruzamentos_resumo.csv", "decisoes.md")))
confere("idade e id fora das variáveis", all(x not in (s / "frequencias.csv").read_text("utf-8-sig") for x in ("idade;", "id;")))

voc = ["gráfico", "gráficos", "média", "chance", "dado", "tabela", "difícil", "pesquisa", "número", "sorte",
       "moda", "mediana", "amostra", "população", "censo", "erro"]
linhas = [["sexo", "palavra 1", "palavra 2", "palavra 3"]]
for i in range(100):
    linhas.append([random.choice("FM"), *random.choices(voc, weights=range(len(voc), 0, -1), k=3)])
r, s = rodar("evoc", linhas)
confere("evocações reconhecidas", r.get("prototipica") is not None and (s / "prototipica.md").exists())
confere("avisa grafias parecidas", "mesma palavra" in (s / "decisoes.md").read_text("utf-8"))
r, s = rodar("juntar", linhas, {"juntar_palavras": {"gráficos": "gráfico"}})
confere("junta quando pedido", "gráficos" not in (s / "prototipica.csv").read_text("utf-8-sig"))

r, s = rodar("vazia", [["a", "b"]])
confere("só cabeçalho", "sem linhas" in (s / "decisoes.md").read_text("utf-8"))
r, s = rodar("ids", [["nome"]] + [[f"pessoa {i}"] for i in range(50)])
confere("só identificação pergunta", "não reconheci" in (s / "decisoes.md").read_text("utf-8"))
r, s = rodar("iguais", [["a", "b"]] + [["x", "y"]] * 20 + [["z", "w"]] * 20)
confere("dados degenerados não quebram", (s / "decisoes.md").exists())
r, s = rodar("ordem", [["palavra1", "palavra2", "ordem1"]] + [["a", "b", "1"]] * 5)
confere("ordem incompleta pergunta", "precisam ser iguais" in (s / "decisoes.md").read_text("utf-8"))
r, s = rodar("falta", linhas, {"colunas_evocacao": ["não existe"]})
confere("coluna inexistente avisa", "não encontradas" in (s / "decisoes.md").read_text("utf-8"))
r, s = rodar("minimo", linhas, {"frequencia_minima": 10000})
confere("mínimo alto demais", "não feita" in (s / "decisoes.md").read_text("utf-8"))
print(f"\n{len(falhas)} falhas")
sys.exit(bool(falhas))

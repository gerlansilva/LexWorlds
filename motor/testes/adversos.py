# Casos difíceis. Precisa de python-docx, openpyxl e reportlab para fabricar os arquivos.
# Uso: python3 testes/adversos.py corpus_ficticio.txt pasta_dicionarios
import csv, random, shutil, sys, tempfile, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import docx, openpyxl
from reportlab.pdfgen import canvas
from analisar import analisar, salvar
from preparo import ler_corpus_marcado

base = ler_corpus_marcado(open(sys.argv[1], encoding="utf-8-sig").read())
dic = sys.argv[2]
T = Path(tempfile.mkdtemp())
falhas = []


def caso(nome, ok, detalhe=""):
    print(("ok    " if ok else "FALHOU"), nome, detalhe)
    ok or falhas.append(nome)


ref = analisar([sys.argv[1]], dic)
RC = ref["classes"]


def igual(r):
    return r["classes"] == RC


def resumo(r):
    c = r.get("corpus")
    return f"(textos {len(r['textos'])}, segmentos {len(c.segmentos) if c else 0}, classes iguais: {igual(r)})"


def perguntas(r):
    return [d["decisao"] for d in r["decisoes"] if d["nivel"] == "perguntar"]


# 1. planilhas
x = openpyxl.Workbook(); ws = x.active
ws.append(["id", "rede", "etapa", "resposta"])
for i, t in enumerate(base):
    ws.append([f"P{i:03d}", t.variaveis.get("rede", ""), t.variaveis.get("etapa", ""), t.conteudo])
x.save(T / "q.xlsx")
r = analisar([T / "q.xlsx"], dic)
caso("XLSX", igual(r) and set(r["textos"][0].variaveis) == {"rede", "etapa"}, resumo(r))
with open(T / "q.csv", "w", encoding="cp1252", newline="") as f:
    w = csv.writer(f, delimiter=";")
    for l in ws.iter_rows(values_only=True):
        w.writerow(l)
r = analisar([T / "q.csv"], dic)
caso("CSV do Excel (cp1252, ponto e vírgula)", igual(r), resumo(r))

# 2. entrevistas em DOCX com falas do entrevistador, tempos e anotações
P = T / "entrevistas"; P.mkdir()
for i, t in enumerate(base):
    d = docx.Document()
    d.add_paragraph(f"Entrevista {i + 1} - transcrição")
    frases = t.conteudo.split(". ")
    meio = len(frases) // 2
    d.add_paragraph("[00:00:05] Pesquisadora: Como foi a sua experiência com isso?")
    d.add_paragraph("Professora: " + ". ".join(frases[:meio]) + ". (risos)")
    d.add_paragraph("[00:03:10] Pesquisadora: Pode falar um pouco mais sobre a escola?")
    d.add_paragraph("Professora: [inaudível] " + ". ".join(frases[meio:]))
    d.save(P / f"E{i:02d}_{t.variaveis['rede']}_{t.variaveis['etapa']}.docx")
antes = {p.name: hashlib.md5(p.read_bytes()).hexdigest() for p in P.iterdir()}
r = analisar([P], dic)
junto = " ".join(t.conteudo for t in r["textos"])
caso("DOCX: entrevistador, tempos e anotações saem",
     "experiência com isso" not in junto and "risos" not in junto and "inaudível" not in junto and "00:0" not in junto,
     resumo(r))
caso("DOCX: mesmas classes do original", igual(r))
caso("DOCX: variáveis a partir do nome", {"nome2", "nome3", "falante"} <= set(r["textos"][0].variaveis),
     str(r["textos"][0].variaveis))
caso("originais intactos", antes == {p.name: hashlib.md5(p.read_bytes()).hexdigest() for p in P.iterdir()})
salvar(r, T / "saida")

# 3. PDF com cabeçalho repetido, número de página e hifenização
c = canvas.Canvas(str(T / "d.pdf")); y, pag = 760, 1
def cab():
    c.drawString(40, 800, "Relatório de campo da pesquisa")
cab()
for t in base[:20]:
    palavras, linha = t.conteudo.split(), ""
    for p in palavras + [None]:
        if p is None or len(linha + p) > 80:
            if y < 80:
                c.drawString(300, 30, str(pag)); c.showPage(); pag += 1; y = 760; cab()
            c.drawString(40, y, linha.strip()); y -= 14; linha = ""
        if p:
            linha += p + " "
c.drawString(300, 30, str(pag)); c.save()
r = analisar([T / "d.pdf"], dic)
j = r["textos"][0].conteudo if r["textos"] else ""
caso("PDF: sem cabeçalho e sem número de página", bool(j) and "Relatório de campo" not in j, f"({pag} páginas)")

# 4. codificação do Mac antigo
(T / "mac.txt").write_bytes("A educação é a nossa questão. Não há solução fácil, né? Você sabe.".encode("mac_roman"))
r = analisar([T / "mac.txt"], dic)
caso("Mac Roman reconhecido", "educação" in r["textos"][0].conteudo)

# 5. coisas que não podem derrubar o programa
(T / "vazio.txt").write_text("")
(T / "quebrado.docx").write_bytes(b"isto nao e um docx")
(T / "foto.jpg").write_bytes(b"\xff\xd8\xff")
(T / "curto.txt").write_text("Bom dia a todos.")
(T / "ingles.txt").write_text(" ".join(random.Random(1).choice("the school teacher student learning with data and graphs in class".split()) + "." * (i % 9 == 8) for i in range(3000)))
(T / "uma.txt").write_text(("escola " * 5000))
(T / "so_pontos.txt").write_text("... !!! ???\n" * 50)
with open(T / "so_ids.csv", "w") as f:
    f.write("id;nota\n1;5\n2;7\n")
for n in ["vazio.txt", "quebrado.docx", "foto.jpg", "curto.txt", "ingles.txt", "uma.txt", "so_pontos.txt", "so_ids.csv"]:
    try:
        r = analisar([T / n], dic)
        caso(f"{n}: avisa sem quebrar", bool(perguntas(r)), f"-> {perguntas(r)[:2]}")
    except Exception as e:
        caso(f"{n}: avisa sem quebrar", False, repr(e))

# 6. falsos falantes e entrevistador ambíguo
(T / "prosa.txt").write_text("A pesquisa teve um objetivo.\nObs: nada.\nResultado: bom.\nO resto é texto corrido sobre a escola.")
r = analisar([T / "prosa.txt"], dic)
caso("prosa com dois-pontos não vira transcrição", len(r["textos"]) == 1 and "Resultado" in r["textos"][0].conteudo)
(T / "pe.txt").write_text("P: o que você acha?\nMaria: eu gosto muito.\nP: por quê?\nMaria: porque sim.\n")
r = analisar([T / "pe.txt"], dic)
caso("sigla ambígua: pergunta e mantém", len(r["textos"]) == 2 and any("quem entrevista" in p for p in perguntas(r)))
r = analisar([T / "pe.txt"], dic, {"falantes_fora": ["P"]})
caso("ajuste do usuário é obedecido", [t.variaveis["falante"] for t in r["textos"]] == ["maria"])
(T / "grupo.txt").write_text("Moderadora: vamos lá.\nP1: acho bom.\nP2: acho ruim.\nP1: depende.\nP3: concordo.\nModeradora: obrigada.\n")
r = analisar([T / "grupo.txt"], dic)
caso("grupo focal: participante que fala uma vez", sorted(t.variaveis["falante"] for t in r["textos"]) == ["p1", "p2", "p3"])
(T / "todos.txt").write_text("Entrevistador: oi?\nPesquisador: eu pesquiso escolas.\nEntrevistador: e?\nPesquisador: muito.\n")
r = analisar([T / "todos.txt"], dic)
caso("nunca apaga o arquivo inteiro", len(r["textos"]) == 2 and any("mantive" in p for p in perguntas(r)))
(T / "semrotulo.txt").write_text("Pesquisadora: como foi?\nFoi muito bom para mim.\nPesquisadora: e depois?\nDepois mudou tudo.\n")
r = analisar([T / "semrotulo.txt"], dic)
caso("só quem pergunta marcado: avisa", any("só quem pergunta" in p for p in perguntas(r)))
dois = random.Random(3)
temas = ["escola aluno professor aula ensinar aprender turma sala caderno lição prova nota".split(),
         "hospital médico paciente remédio consulta exame dor febre leito enfermeira cirurgia alta".split()]
(T / "dois_temas.txt").write_text("".join(f"**** *tema_{i % 2}\n" + ". ".join(" ".join(dois.choices(temas[i % 2], k=12))
                                  for _ in range(6)) + ".\n" for i in range(40)))
(T / "corrido.txt").write_text(" ".join(t.conteudo for t in base))
for nome_c, p in [("dois_temas", T / "dois_temas.txt"), ("corrido", T / "corrido.txt")]:
    try:
        r = analisar([p], dic); salvar(r, T / nome_c)
        caso(f"relatórios: {nome_c}", (T / nome_c / "resultados.md").exists() and (T / nome_c / "perfis.csv").exists(),
             f"(classes: {max(r['classes'])})")
    except Exception as e:
        caso(f"relatórios: {nome_c}", False, repr(e))
for nome_t in ["curto.txt", "so_pontos.txt", "uma.txt", "ingles.txt", "vazio.txt"]:
    try:
        salvar(analisar([T / nome_t], dic), T / ("s_" + nome_t))
        caso(f"relatórios não quebram: {nome_t}", True)
    except Exception as e:
        caso(f"relatórios não quebram: {nome_t}", False, repr(e))
(T / "dup").mkdir(); shutil.copy(sys.argv[1], T / "dup/a.txt"); shutil.copy(sys.argv[1], T / "dup/b.txt")
r = analisar([T / "dup"], dic)
caso("arquivo duplicado não conta duas vezes", igual(r))

print(f"\n{len(falhas)} falhas. Arquivos em {T}")

"""Liga a interface ao motor dentro do navegador: mesmas rotas do servidor local, sem rede."""
import json, re, sys, traceback
from pyodide.ffi import to_js
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, "/app/programa")
import servidor, trabalho
from servidor import Falha, Programa


class ProgramaWeb(Programa):
    """No navegador não há processos à parte: a análise roda aqui mesmo, e a tela espera."""
    erros = {}

    def analisar(self, pid):
        p = self.pasta(pid)
        if not any((p / "originais").iterdir()):
            raise Falha("adicione ao menos um arquivo")
        self.erros.pop(pid, None)
        try:
            trabalho.main(str(p), str(self.dicionarios))
        except Exception as e:
            traceback.print_exc()
            self.erros[pid] = f"{type(e).__name__}: {e}"
        return {"estado": "calculando"}

    def estado(self, pid):
        if pid in self.erros:
            return {"estado": "falhou", "erro": self.erros[pid]}
        return super().estado(pid)

    def cancelar(self, pid):
        return self.estado(pid)


P = ProgramaWeb("/projetos", "/app/app/dicionarios")


def chamar(metodo, caminho, corpo):
    """Devolve (codigo, tipo, bytes)."""
    if hasattr(corpo, "to_py"):
        corpo = bytes(corpo.to_py())
    codigo, tipo, saida = _chamar(metodo, caminho, corpo)
    return codigo, tipo, to_js(saida)


def _chamar(metodo, caminho, corpo):
    def json_(c, x):
        return c, "application/json", json.dumps(x, ensure_ascii=False).encode()
    url = urlparse(caminho)
    q = parse_qs(url.query)
    um = lambda k: q.get(k, [""])[0]
    dados = lambda: json.loads(corpo or b"{}")
    try:
        partes = url.path.strip("/").split("/")[1:]
        if partes == ["projetos"]:
            return json_(200, P.listar() if metodo == "GET" else {"id": P.criar(dados().get("nome"))})
        if partes == ["exemplo"] and metodo == "POST":
            return json_(200, P.exemplo())
        if len(partes) >= 2 and partes[0] == "projeto":
            pid, acao = partes[1], partes[2] if len(partes) > 2 else ""
            rota = (metodo, acao)
            if rota == ("GET", ""): r = P.ver(pid)
            elif rota == ("POST", ""): r = P.mudar(pid, dados())
            elif rota == ("POST", "arquivo"): r = P.receber(pid, um("nome"), corpo)
            elif rota == ("DELETE", "arquivo"): r = P.retirar(pid, um("nome"))
            elif rota == ("GET", "previa"): r = P.previa(pid)
            elif rota == ("POST", "analisar"): r = P.analisar(pid)
            elif rota == ("POST", "cancelar"): r = P.cancelar(pid)
            elif rota == ("GET", "estado"): r = P.estado(pid)
            elif rota == ("GET", "resultado"): r = P.resultado(pid)
            elif rota == ("GET", "grafico"): r = P.grafico(pid, um("qual"), q)
            elif rota == ("GET", "trechos"): r = P.trechos(pid, um("palavra"))
            elif rota == ("GET", "limpeza"): r = P.limpeza(pid)
            elif rota == ("GET", "serie"): r = P.serie(pid, um("variavel"))
            elif rota == ("GET", "rede"): r = P.rede(pid, um("termos") or 6, um("variaveis") if um("variaveis") not in (None, "") else 1)
            elif rota == ("GET", "especificidades"): r = P.especificidades(pid, um("variavel"))
            elif rota == ("POST", "subprojeto"): r = P.subprojeto(pid, dados())
            elif rota == ("GET", "exportar"):
                return 200, "application/zip", P.exportar(pid)
            else:
                return json_(404, {"erro": "não encontrado"})
            return json_(200, r)
        return json_(404, {"erro": "não encontrado"})
    except Falha as e:
        return json_(400, {"erro": str(e)})
    except Exception as e:
        traceback.print_exc()
        return json_(500, {"erro": f"algo deu errado ({type(e).__name__}: {e})"})

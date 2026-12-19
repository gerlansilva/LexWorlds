"""Análise completa com estabilidade, fusões, associação com variáveis, diário e relatório.

Uso: python3 aprofundar_cli.py ARQUIVO_OU_PASTA... --dicionarios PASTA [--ajustes ajustes.json]
         [--saida PASTA] [--repeticoes 30] [--fundir auto | "1+2,3+4" | nenhum]

A classificação do programa fica como está (arquivos da pasta de saída). O que este programa
acrescenta vai para `saida/aprofundamento/`.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

import aprofundar as ap
from analisar import analisar, salvar
from estatisticas import perfis


def _csv(caminho, cabecalho, linhas):
    with open(caminho, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cabecalho)
        for l in linhas:
            w.writerow(["" if v is None else (f"{v:.6g}".replace(".", ",") if isinstance(v, float) else v) for v in l])


def ler_grupos(texto, existentes):
    grupos = []
    for g in texto.split(","):
        ids = sorted({int(x) for x in g.split("+") if x.strip()})
        if len(ids) < 2 or any(i not in existentes for i in ids):
            raise SystemExit(f"fusão inválida “{g}”: use classes que existem, como 1+2")
        grupos.append(ids)
    return grupos


def principal(caminhos, dicionarios, ajustes, saida, repeticoes=30, fundir="auto"):
    saida = Path(saida)
    res = analisar(caminhos, dicionarios, ajustes)
    salvar(res, saida)
    pasta = saida / "aprofundamento"
    pasta.mkdir(exist_ok=True)
    diario = ap.Diario(pasta)
    if not res.get("classes"):
        diario.registrar("classificação", "não houve classes", {"decisoes": [d["decisao"] for d in res["decisoes"]][-3:]})
        print("Sem classes; veja decisoes.md.")
        return res
    c, ativas = res["corpus"], res["ativas"]
    classes = np.array(res["classes"], dtype=int)
    k = len(set(classes) - {0})
    diario.registrar("classificação", f"{k} classes (Reinert)", {"ajustes": ajustes, "corpus": ap.assinatura_corpus(c),
                                                                "textos": len(c.textos), "segmentos": len(c.segmentos)})
    extras = {"k_original": k}
    est = ap.estabilidade(res["unidades"], res["classes_unidades"], ativas, divisoes=int(ajustes.get("divisoes", 9)),
                          repeticoes=repeticoes, mincl=int(ajustes.get("minimo_por_classe", 0)))
    extras["estabilidade"] = est
    diario.registrar("estabilidade", f"{repeticoes} reamostragens de {est['fracao']:.0%}",
                     {"semente": est["semente"]}, {"ari_medio": est["ari_medio"], "numero_de_classes": est["numero_de_classes"]})
    _csv(pasta / "estabilidade.csv", ["classe", "unidades", "estabilidade", "leitura"],
         [(x["classe"], x["unidades"], x["estabilidade"], x["leitura"]) for x in est["classes"]])

    passos = ap.sugerir_fusoes(c, classes, ativas)
    extras["fusoes"] = passos
    _csv(pasta / "fusoes.csv", ["passo", "classes_a", "classes_b", "cosseno", "formas_que_distinguem", "sugerida"],
         [(p["passo"], "+".join(map(str, p["classes_originais_a"])), "+".join(map(str, p["classes_originais_b"])),
           p["cosseno"], p["formas_que_distinguem"], "sim" if p["sugerida"] else "não") for p in passos])
    sug = ap.grupos_sugeridos(passos)
    diario.registrar("fusões", f"{len(sug)} fusões sugeridas" if sug else "nenhuma fusão sugerida",
                     {"grupos": sug, "regra": "maior salto relativo do cosseno (>= 2 vezes)"})

    finais = classes
    grupos = []
    if fundir == "auto":
        grupos = sug
    elif fundir not in ("nenhum", "", None):
        grupos = ler_grupos(fundir, set(classes) - {0})
    if grupos:
        finais, mapa = ap.renumerar(classes, grupos)
        origem = "sugestão automática" if fundir == "auto" else "pedido seu"
        desc = "; ".join("+".join(map(str, g)) for g in grupos)
        extras["fundidas"] = {"grupos": grupos, "mapa": mapa, "descricao": f"classes {desc} ({origem})"}
        diario.registrar("fusões", f"fusão aplicada: {desc}", {"origem": origem, "mapa_antiga_para_nova": mapa})
        P = perfis(c, finais, ativas)
        t_ = [[("palavra", l[4], l[3]) for l in e["perfil"]["ativas"][:15]] for e in P]
        _csv(pasta / "perfis_fundidos.csv", ["classe", "percentual", "palavras (qui²)"],
             [(e["classe"], e["percentual"], "; ".join(f"{p[1]} ({p[2]:.1f})".replace(".", ",") for p in t)) for e, t in zip(P, t_)])
        with open(pasta / "segmentos_fundidos.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["segmento", "classe_original", "classe_fundida", "origem"])
            for i, (t, _) in enumerate(c.segmentos):
                w.writerow([i + 1, int(classes[i]), int(finais[i]), c.textos[t].origem])

    a = ap.associacoes(c, finais)
    extras["associacoes"] = a
    _csv(pasta / "associacoes_globais.csv", ["variavel", "textos", "qui2", "gl", "p", "q", "v_de_cramer", "celulas_esperado_menor_5"],
         [(g["variavel"], g["textos"], g["qui2"], g["gl"], g["p"], g["q"], g["v_de_cramer"], g["celulas_esperado_menor_5"]) for g in a["globais"]])
    _csv(pasta / "associacoes.csv",
         ["variavel", "modalidade", "classe", "na_classe", "textos_da_classe", "textos_da_modalidade", "percentual_na_classe",
          "percentual_no_total", "razao", "qui2", "phi", "p", "q", "teste"],
         [(x["variavel"], x["modalidade"], x["classe"], x["na_classe"], x["textos_da_classe"], x["textos_da_modalidade"],
           x["percentual_na_classe"], x["percentual_no_total"], x["razao"], x["qui2"], x["phi"], x["p"], x["q"], x["teste"])
          for x in sorted(a["celulas"], key=lambda x: x["q"])])
    diario.registrar("associações", f"{len(a['celulas'])} testes classe × modalidade, correção de Benjamini-Hochberg",
                     {"unidade": "texto (classe mais frequente)"}, {"q_menor_que_0.05": sum(x["q"] < 0.05 for x in a["celulas"])})

    tend = ap.tendencias(c, finais)
    extras["tendencias"] = tend
    if tend:
        _csv(pasta / "tendencias.csv", ["variavel", "classe", "z", "p", "q", "sentido", "percentual_por_valor"],
             [(x["variavel"], x["classe"], x["z"], x["p"], x["q"], x["sentido"],
               "; ".join(f"{int(v) if v == int(v) else v}: {p}%" for v, p in x["percentual_por_valor"].items())) for x in tend])
        diario.registrar("tendências", "Cochran-Armitage por classe", {}, {"q_menor_que_0.05": sum(x["q"] < 0.05 for x in tend)})

    res["classes_finais"] = finais
    (pasta / "relatorio_metodologico.md").write_text(
        ap.relatorio_metodologico({**res, "classes": finais}, extras, diario.ler()), encoding="utf-8")
    diario.registrar("relatório", "relatório metodológico gerado", {})
    return {**res, "extras": extras}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("caminhos", nargs="+")
    p.add_argument("--dicionarios", required=True)
    p.add_argument("--ajustes")
    p.add_argument("--saida", default="resultado")
    p.add_argument("--repeticoes", type=int, default=30)
    p.add_argument("--fundir", default="auto")
    a = p.parse_args()
    principal(a.caminhos, a.dicionarios, json.load(open(a.ajustes, encoding="utf-8")) if a.ajustes else {},
              a.saida, a.repeticoes, a.fundir)
    print("pronto:", Path(a.saida) / "aprofundamento")

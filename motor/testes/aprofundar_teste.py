"""Testes do módulo aprofundar: estatísticas contra scipy (se houver) e o fluxo num corpus inventado.

Uso: python3 testes/aprofundar_teste.py
"""
import math, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
import aprofundar as ap

def verifica(nome, cond):
    print(("ok   " if cond else "FALHOU"), nome)
    if not cond:
        raise SystemExit(1)

rng = np.random.default_rng(1)
# valores calculados à mão
verifica("Fisher 2×2 conhecido", abs(ap._fisher_bicaudal(1, 9, 11, 3) - 0.002759456) < 1e-6)
verifica("BH: monotônico e >= p", all(q >= p for p, q in zip([.01, .02, .03, .5], ap.benjamini_hochberg([.01, .02, .03, .5]))))
verifica("BH conhecido", np.allclose(ap.benjamini_hochberg([0.01, 0.04, 0.03, 0.005]), [0.02, 0.04, 0.04, 0.02]))
verifica("ARI de partições iguais com rótulos trocados = 1", abs(ap._ari([0, 0, 1, 1, 2], [5, 5, 3, 3, 9]) - 1) < 1e-12)
try:
    from scipy import stats
    from sklearn.metrics import adjusted_rand_score
    for _ in range(200):
        a, b, c, d = rng.integers(0, 25, 4)
        if min(a + b, c + d, a + c, b + d) == 0:
            continue
        assert abs(ap._fisher_bicaudal(a, b, c, d) - stats.fisher_exact([[a, b], [c, d]])[1]) < 1e-9
    x = rng.integers(0, 4, 300); y = np.where(rng.random(300) < .7, x, rng.integers(0, 5, 300))
    assert abs(ap._ari(x, y) - adjusted_rand_score(x, y)) < 1e-12
    verifica("Fisher e ARI conferem com scipy/sklearn", True)
except ImportError:
    print("(scipy/sklearn ausentes: conferência cruzada pulada)")
verifica("renumerar funde e renumera", list(ap.renumerar([1, 2, 3, 4, 0], [[2, 3]])[0]) == [1, 2, 2, 3, 0])
with tempfile.TemporaryDirectory() as t:
    d = ap.Diario(t); d.registrar("a", "b", {"x": np.int64(3)})
    verifica("diário grava e lê", d.ler()[0]["parametros"]["x"] == 3)
print("tudo certo")

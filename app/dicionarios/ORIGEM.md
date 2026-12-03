# Léxico do português

`lexico_pt.tsv.gz` é derivado do **MorphoBr** (https://github.com/LR-POR/MorphoBr), de Leonel F. de Alencar,
Alexandre Rademaker e Bruno Cuconato, distribuído sob a licença Apache 2.0 (cópia em
`LICENCA-MorphoBr-Apache-2.0.txt`). Revisão usada: `8243b79dd3f97ba25a3c9dfc890d171709bf9267`.

Modificações do LexWorlds: uma só análise por forma (ordem de preferência própria), sem formas com hífen,
palavras gramaticais e listas de palavras suplementares escritas para este programa.
Para refazer: `python3 -I motor/ferramentas/gerar_dicionario.py PASTA_DO_MORPHOBR app/dicionarios/lexico_pt.tsv.gz`.

O MorphoBr informa que seus dados derivam, salvo indicação em contrário, do DELAF_PB (Unitex-PB), dos dados
de português do FreeLing (por sua vez derivados do LABEL-LEX) e de dados não publicados de Garcia e colegas.
Essas fontes têm termos próprios, que não foram verificados aqui: confira antes de distribuir o programa
comercialmente.

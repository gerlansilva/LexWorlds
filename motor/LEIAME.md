# LexWorlds: motor de análise

Do arquivo original aos resultados:

    python3 analisar.py MINHA_PASTA --dicionarios ../app/dicionarios --saida resultado

Lê TXT, DOCX, ODT, XLSX, CSV, PDF com texto (o PDF precisa de `pypdf`) e corpus já marcado com `****`.
Precisa de `numpy`. Os originais só são lidos.

## Análises
- Classificação hierárquica descendente (método de Reinert), com dendrograma, perfis e trechos característicos;
  sobre os segmentos ou sobre os textos inteiros.
- Análise fatorial de correspondência (coordenadas principais).
- Similitude, com comunidades e halos.
- Frequências, nuvem de palavras e especificidades (hipergeométrica, como em Lafon).
- Evocações: análise prototípica (Vergès) e similitude.
- Questionários: frequências, respostas múltiplas e cruzamentos (qui-quadrado e V de Cramér).

## Saídas
Comece por `resultado/resultados.md` e `resultado/decisoes.md` (o que o programa decidiu e o que pergunta a você).
Tabelas: `segmentos.csv`, `perfis.csv`, `formas.csv`, `variaveis.csv`, `afc_fatores.csv`, `afc_coordenadas.csv`,
`especificidades_*.csv`, `similitude.csv`. Desenhos em SVG. Também `corpus_marcado.txt` e `corpus_com_classes.txt`.

## Critérios deste programa
Outros programas podem chegar a números diferentes. Para escrever o método, considere:

- **Léxico:** uma só análise (lema e classe gramatical) por forma, sem desambiguar pelo contexto.
- **Classes:** um grupo só é dividido quando a divisão supera divisões obtidas em versões aleatorizadas do mesmo
  grupo (teste por permutação, semente fixa, com folga mínima de 4 desvios-padrão). Esse limiar foi calibrado em
  dados simulados, não validado em corpora reais. `divisoes` (padrão 9) é o teto. Temas fracos podem não ser
  separados. Os detalhes estão na documentação de `chd.py`.
- **Tamanho mínimo de classe:** calculado a partir do número de unidades e de divisões, se você não informar.
- **AFC:** o sentido dos eixos é arbitrário.
- **Evocações:** sem colunas de ordem, a ordem é a posição da coluna.

## Ajustes
`--ajustes ajustes.json`, por exemplo `{"falantes_fora": ["P"], "tamanho_segmento": 40}`.

Leitura: `codificacao`, `coluna_texto`, `variaveis`, `falantes_fora`, `falantes_dentro`, `separar_falantes`,
`remover_anotacoes`, `variaveis_do_nome`, `renomear_variaveis`, `subcorpus`.
Análise: `tamanho_segmento`, `lematizar`, `lemas`, `classes_gramaticais`, `maximo_ativas`,
`classificacao` (`segmentos` ou `textos`), `divisoes`, `minimo_por_classe`, `especificidades`,
`frequencia_minima_especificidades`, `similitude_formas`, `similitude_indice` (`cooc` ou `jaccard`),
`similitude_retirar`.

## Questionários e evocações
    python3 questionario.py respostas.xlsx --saida resultado

A primeira linha da planilha tem os nomes das colunas. Ajustes: `colunas_evocacao`, `colunas_ordem`,
`colunas_variaveis`, `frequencia_minima`, `limite_frequencia`, `limite_ordem`, `juntar_palavras`, `multiplas`,
`filtro`.

## Testes
    python3 testes/testar.py
    python3 testes/tabelas_teste.py
    python3 testes/adversos.py corpus_marcado.txt ../app/dicionarios

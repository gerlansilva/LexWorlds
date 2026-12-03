# LexWorlds: programa

## Abrir no Mac (sem instalar o aplicativo)
Dê dois cliques em **Abrir LexWorlds.command**, na pasta de cima. Se o macOS bloquear, clique com o botão
direito no arquivo e escolha **Abrir** (a autorização é sua). Na primeira vez ele baixa `numpy` e `pypdf`.
O programa abre no navegador e roda só no seu computador. Para fechar, feche a janela do Terminal.

Os projetos ficam em `~/LexWorlds` (ou em `~/AnaliseTextual`, se essa pasta já existia). O léxico de português está em `app/dicionarios`.

## O que há
`servidor.py` (programa local, só em 127.0.0.1, com chave de sessão), `trabalho.py` (faz a análise em separado,
para poder cancelar), `interface/` (HTML, CSS e JavaScript, sem etapa de montagem), `../motor/` (as análises),
`../app/` (o aplicativo em Tauri; veja o LEIAME de lá).

## O que ainda falta
- Gerar e testar o aplicativo no macOS.
- Teste com dados reais, sobretudo da classificação.
- Categorização de respostas abertas; há só o agrupamento de palavras evocadas.

Licença: GNU GPL, versão 3 (`../LICENSE`). Créditos em `../CREDITOS.md`.

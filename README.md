# LexWorlds

**Do texto aos mundos de palavras.** Análise de entrevistas, respostas abertas, documentos e questionários em
português, pensada para pesquisadores de Humanas. Não é preciso formatar o corpus, tudo roda no próprio
computador e os arquivos originais não são alterados.

> **Em desenvolvimento.** O aplicativo para macOS ainda não foi gerado nem testado, e a classificação ainda não
> foi validada com corpora reais.

**Experimente no navegador, sem instalar nada:** https://gerlansilva.github.io/LexWorlds/ (os textos não saem do seu computador).

![Tela inicial](docs/img/01-inicio.png)

## Como funciona
1. **Traga o material** como está: DOCX, ODT, PDF com texto, TXT, XLSX ou CSV.
2. **Confira** o que o programa reconheceu e o que decidiu; ajuste se quiser.
3. **Interprete:** leia os trechos, nomeie as classes e exporte figuras e tabelas.

## Análises

| Classes de assunto (método de Reinert) | Dendrograma |
|---|---|
| ![Classes](docs/img/05-classes.png) | ![Dendrograma](docs/img/06-dendrograma.png) |
| **Similitude, com comunidades e halos** | **Nuvem de palavras** |
| ![Similitude](docs/img/08-similitude.png) | ![Nuvem](docs/img/09-nuvem.png) |

Também: mapa fatorial (AFC), frequências, especificidades, análise prototípica de evocações e frequências e
cruzamentos de questionários.

*As telas usam dados fictícios, feitos para teste.*

## Começar
No Mac, com Python 3 instalado: em **Code → Download ZIP**, baixe o projeto, descompacte e abra
`Abrir LexWorlds.command`. Na primeira vez é preciso internet. O programa abre no navegador.

## Documentação
- [Guia de uso](docs/GUIA.md): passo a passo, com todas as telas.
- [Critérios de cálculo](motor/LEIAME.md): o que informar na metodologia.
- [Como gerar o aplicativo](app/LEIAME.md).

## Créditos e licença
© 2026 Gerlan Silva da Silva. Concepção e desenvolvimento com assistência de inteligência artificial.
Inspirado no IRaMuTeQ, de Pierre Ratinaud, sem vínculo com o autor dele. Léxico derivado do MorphoBr
(Apache 2.0). Veja [CREDITOS.md](CREDITOS.md). Licença GNU GPL, versão 3 ([LICENSE](LICENSE)).

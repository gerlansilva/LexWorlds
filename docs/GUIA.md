# Guia de uso do LexWorlds

As telas deste guia usam **dados fictícios**, com frases montadas a partir de um molde. Por isso as classes saem
muito mais nítidas do que costumam sair com dados reais.

- [Abrir o programa](#abrir-o-programa)
- [1. Trazer os textos](#1-trazer-os-textos)
- [2. Conferir](#2-conferir)
- [3. Resultados](#3-resultados)
- [Questionários e evocações](#questionários-e-evocações)
- [Exportar](#exportar)
- [O que informar na pesquisa](#o-que-informar-na-pesquisa)

## Abrir o programa
É preciso ter o [Python 3](https://www.python.org/downloads/). Dê dois cliques em `Abrir LexWorlds.command`.
Se o macOS bloquear, autorize em **Ajustes do Sistema → Privacidade e Segurança**. Na primeira vez o programa
baixa `numpy` e `pypdf`. Para fechar, feche a janela do Terminal.

Na tela inicial, arraste os arquivos, comece um projeto vazio ou abra o exemplo pronto. Os projetos ficam
salvos na pasta `LexWorlds` do seu usuário.

![Tela inicial](img/01-inicio.png)

## 1. Trazer os textos
Aceita DOCX, ODT, PDF com texto (PDF escaneado, que é imagem, não é lido), TXT, XLSX, CSV, texto colado e
corpus já marcado com `****`.

![Textos](img/02-textos.png)

- **Entrevistas transcritas** (`Nome: fala`): o programa separa as falas por pessoa e tenta reconhecer quem
  conduz a entrevista. Você confere quem entra e quem sai.
- **Planilhas:** a coluna com as respostas mais longas é tratada como texto, e colunas com poucos valores que se
  repetem viram variáveis. Dá para escolher outra coluna.
- **Nomes de arquivo:** com quatro ou mais arquivos no mesmo padrão (`E01_publica_inicial.docx`), as partes
  repetidas viram variáveis, que você pode renomear.

## 2. Conferir
Antes de analisar, o programa mostra o que reconheceu, o que decidiu e o que precisa da sua decisão. Confira se há
nomes de participantes antes de publicar qualquer trecho.

![Conferir](img/03-conferir.png)

Aqui também é possível analisar só uma parte do material, renomear variáveis, escolher como ler cada arquivo,
mudar o tamanho dos trechos (padrão: 40 palavras) e o máximo de divisões (padrão: 9), e definir quais classes
gramaticais entram.

## 3. Resultados

### Resumo
Tamanho do corpus, aproveitamento e as palavras principais de cada classe.

![Resumo](img/04-resumo.png)

### Classes
Leia os trechos que mais representam cada classe, depois dê a ela um nome e uma cor. A tabela mostra as palavras
características e o qui-quadrado. Clicar numa palavra abre os trechos em que ela aparece. Também é possível
analisar só uma classe, num projeto novo.

![Classes](img/05-classes.png)

### Dendrograma
Mostra como o conjunto foi se dividindo. Há formatos diferentes, opção em tons de cinza e salvamento em PNG de
alta resolução ou SVG.

![Dendrograma](img/06-dendrograma.png)

### Mapa fatorial (AFC)
Classes e palavras num plano. Aparece quando há três classes ou mais. No exemplo fictício, muitas palavras têm a
mesma posição e ficam sobrepostas.

![Mapa fatorial](img/07-afc.png)

### Similitude
Palavras que aparecem nos mesmos trechos ficam ligadas, e cada cor é uma comunidade. Aqui foram retiradas
“quando”, “envolver”, “importante” e “partir”, presentes em quase todas as frases do exemplo.

![Similitude](img/08-similitude.png)

### Nuvem de palavras
![Nuvem](img/09-nuvem.png)

### Especificidades
O que um grupo (uma etapa, uma rede, um perfil) usa mais ou menos que o esperado. O escore é hipergeométrico, em
escala logarítmica: a partir de 1,3 (ou −1,3), p fica abaixo de 0,05.

![Especificidades](img/10-especificidades.png)

### Palavras e decisões
Em **Palavras** há a lista de frequências, e dá para corrigir o lema ou a classe gramatical de uma palavra (depois,
recalcule). Em **O que foi decidido** ficam registradas as escolhas do programa.

## Questionários e evocações
Envie a planilha com os nomes das colunas na primeira linha e indique que os arquivos são “questionário ou
palavras evocadas”. Colunas como `palavra 1`, `palavra 2`, `palavra 3` são lidas como evocações.

### Análise prototípica
Cruza frequência e ordem de evocação (Vergès): zona do núcleo, primeira periferia, contraste e segunda
periferia. Os cortes são as médias, e podem ser alterados.

![Prototípica](img/11-prototipica.png)

### Frequências e cruzamentos
Tabelas das respostas, perguntas de múltipla escolha e cruzamentos com qui-quadrado, p e V de Cramér.

![Cruzamentos](img/12-cruzamentos.png)

## Exportar
**Exportar tudo** gera um `.zip` com as tabelas (CSV), os desenhos (SVG), o registro das decisões e, nos
projetos de texto, o corpus marcado e o corpus com as classes.

## O que informar na pesquisa
- O programa e a versão (LexWorlds 0.1.0), deixando claro que os cálculos não são os do IRaMuTeQ.
- Cada palavra recebe um único lema e uma única classe gramatical, sem olhar o contexto.
- Um grupo só é dividido quando a divisão supera o que o acaso produziria. Esse critério foi calibrado em dados
  simulados e ainda não foi validado em corpora reais.
- O tamanho dos trechos, o número máximo de divisões, as palavras retiradas e o aproveitamento.

Os detalhes estão em [Critérios de cálculo](../motor/LEIAME.md).

# LexWorlds: aplicativo (Tauri)

A janela é feita em Tauri; a análise é o mesmo Python de `motor/` e `programa/`, empacotado pelo PyInstaller num
executável que vai dentro do aplicativo. Quem usa não precisa instalar Python, R nem outro programa.

## Gerar no Mac

Precisa de Python 3, Rust e Node. Na pasta do projeto:

    python3 -m venv .venv && source .venv/bin/activate
    pip install -r app/requirements.txt
    bash app/construir_motor.sh
    cd app && npx @tauri-apps/cli@2 build

O aplicativo e o `.dmg` saem em `app/src-tauri/target/release/bundle/`.

## Gerar no GitHub

O arquivo `mac.yml` (entregue na conversa) precisa ser colocado por você em `.github/workflows/mac.yml`; a
ferramenta que gravou o resto não tem permissão para escrever nessa pasta. Com ele no repositório, o GitHub gera os
`.dmg` para Mac com chip Apple e com Intel (rodar manualmente em “Actions”, ou ao criar uma etiqueta `v...`).

## Assinatura

Gratuita (ad hoc, `signingIdentity: "-"`), sem notarização. Um aplicativo baixado da internet assim é barrado na
primeira abertura: a pessoa precisa autorizar em Ajustes do Sistema → Privacidade e Segurança → “Abrir Mesmo Assim”.

## Estado

Compilado e aberto em Linux, com o motor embutido analisando o exemplo. **Ainda não foi gerado nem testado em macOS**
(falta conferir principalmente a assinatura e o salvamento de arquivos pela janela).

## Licença e origem do código

GNU GPL, versão 3 (`../LICENSE`). Créditos em `../CREDITOS.md`. Ao distribuir o aplicativo, disponibilize também o
código-fonte correspondente.

- Os módulos `preparo.py`, `chd.py`, `estatisticas.py`, `similitude.py`, `tabelas.py` e `importar.py`, que antes
  eram tradução de código GPL, foram reescritos em 2026 a partir de uma descrição do comportamento baseada nos
  métodos publicados. A descrição foi feita por um assistente de IA que tinha visto o código anterior; o código novo,
  por outra instância que não o viu. Isso não é um parecer jurídico.
- Léxico: derivado do MorphoBr (Apache 2.0). Leia `dicionarios/ORIGEM.md`, inclusive a ressalva sobre as fontes dele.
- Empacotamento: o PyInstaller é GPL com uma exceção que permite distribuir os programas empacotados sob qualquer
  licença. `numpy`, `pypdf` e Tauri têm licenças permissivas; confira as versões usadas antes de distribuir.

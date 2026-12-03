// Janela do programa. Quem faz o trabalho é o motor em Python (sidecar), que serve a interface
// só neste computador; aqui apenas o iniciamos, abrimos o endereço dele e salvamos os downloads.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::io::{BufRead, BufReader};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;

use tauri::webview::DownloadEvent;
use tauri::{Manager, WebviewUrl, WebviewWindow, WebviewWindowBuilder};

// guarda o processo: enquanto ele existir aqui, a entrada dele fica aberta
struct Motor(#[allow(dead_code)] Mutex<Option<Child>>);

fn caminho_livre(pasta: PathBuf, nome: &str) -> PathBuf {
    let (base, ext) = match nome.rsplit_once('.') {
        Some((b, e)) => (b.to_string(), format!(".{e}")),
        None => (nome.to_string(), String::new()),
    };
    let mut destino = pasta.join(nome);
    let mut i = 2;
    while destino.exists() {
        destino = pasta.join(format!("{base} ({i}){ext}"));
        i += 1;
    }
    destino
}

fn mostrar_erro(janela: &WebviewWindow, texto: &str) {
    let seguro: String = texto.chars().filter(|c| !matches!(c, '\\' | '\'' | '\n' | '\r')).collect();
    let _ = janela.eval(&format!("document.getElementById('estado').textContent='{seguro}'"));
}

fn iniciar(janela: WebviewWindow) -> Result<Child, String> {
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    let motor = exe.parent().ok_or("pasta do aplicativo não encontrada")?.join("lexworlds-motor");
    let mut filho = Command::new(motor)
        .args(["--sem-navegador", "--sair-com-a-entrada"])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|e| format!("O motor de análise não abriu: {e}"))?;
    let saida = filho.stdout.take().ok_or("sem saída do motor")?;
    std::thread::spawn(move || {
        let mut abriu = false;
        for linha in BufReader::new(saida).lines().map_while(Result::ok) {
            if !abriu && linha.starts_with("http://127.0.0.1:") {
                if let Ok(url) = linha.trim().parse() {
                    abriu = janela.navigate(url).is_ok();
                }
            }
        }
        if !abriu {
            mostrar_erro(&janela, "O motor de análise parou antes de abrir. Feche e abra de novo.");
        }
    });
    Ok(filho)
}

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let pasta = app
                .path()
                .download_dir()
                .or_else(|_| app.path().home_dir())
                .unwrap_or_else(|_| std::env::temp_dir());
            let janela = WebviewWindowBuilder::new(app, "principal", WebviewUrl::App("index.html".into()))
                .title("LexWorlds")
                .inner_size(1280.0, 860.0)
                .min_inner_size(760.0, 560.0)
                .disable_drag_drop_handler() // deixa o arrastar-e-soltar da própria página funcionar
                .on_download(move |_, evento| {
                    if let DownloadEvent::Requested { destination, .. } = evento {
                        let nome = destination
                            .file_name()
                            .and_then(|n| n.to_str())
                            .unwrap_or("resultado")
                            .to_string();
                        *destination = caminho_livre(pasta.clone(), &nome);
                    }
                    true
                })
                .build()?;
            let filho = match iniciar(janela.clone()) {
                Ok(f) => Some(f),
                Err(texto) => {
                    mostrar_erro(&janela, &texto);
                    None
                }
            };
            app.manage(Motor(Mutex::new(filho)));
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("não foi possível abrir o aplicativo");
}

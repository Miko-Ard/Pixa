use notify::{Event, RecursiveMode, Watcher};
use std::process::{Child, Command};
use std::sync::Mutex;
use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    Emitter, Manager, WindowEvent,
};
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};

struct SidecarState(Mutex<Option<Child>>);

fn spawn_python_sidecar() -> Option<Child> {
    let mut cmd = Command::new("python");
    cmd.args(["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "18765"])
        .current_dir("backend");
    cmd.spawn().ok()
}

fn start_brain_watcher(app_handle: tauri::AppHandle) {
    std::thread::spawn(move || {
        let Some(home) = dirs::home_dir() else {
            return;
        };
        let brain_dir = home.join(".gemini").join("antigravity-cli").join("brain");
        if !brain_dir.is_dir() {
            return;
        }
        let handle = app_handle.clone();
        let Ok(mut watcher) = notify::recommended_watcher(move |res: notify::Result<Event>| {
            if let Ok(event) = res {
                for path in event.paths {
                    if path.file_name().and_then(|n| n.to_str()) == Some("transcript.jsonl") {
                        let _ = handle.emit("pixa:transcript-changed", path.to_string_lossy().to_string());
                    }
                }
            }
        }) else {
            return;
        };
        let _ = watcher.watch(&brain_dir, RecursiveMode::Recursive);
        loop {
            std::thread::sleep(std::time::Duration::from_secs(3600));
        }
    });
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .manage(SidecarState(Mutex::new(spawn_python_sidecar())))
        .plugin(
            tauri_plugin_global_shortcut::Builder::new()
                .with_handler(|app, _shortcut, event| {
                    if event.state() == ShortcutState::Pressed {
                        if let Some(window) = app.get_webview_window("main") {
                            let _ = window.show();
                            let _ = window.eval("window.dispatchEvent(new CustomEvent('pixa:toggle-record'));");
                        }
                    }
                })
                .build(),
        )
        .setup(|app| {
            let shortcut = Shortcut::new(Some(Modifiers::CONTROL | Modifiers::SHIFT), Code::Space);
            let _ = app.global_shortcut().register(shortcut);

            let show_i = MenuItem::with_id(app, "show", "Show / Focus Pixa", true, None::<&str>)?;
            let quit_i = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show_i, &quit_i])?;

            TrayIconBuilder::new()
                .menu(&menu)
                .on_menu_event(|app, event| match event.id().as_ref() {
                    "show" => {
                        if let Some(w) = app.get_webview_window("main") {
                            let _ = w.show();
                            let _ = w.set_focus();
                        }
                    }
                    "quit" => {
                        if let Some(state) = app.try_state::<SidecarState>() {
                            if let Ok(mut guard) = state.0.lock() {
                                if let Some(mut child) = guard.take() {
                                    let _ = child.kill();
                                }
                            }
                        }
                        app.exit(0);
                    }
                    _ => {}
                })
                .build(app)?;

            start_brain_watcher(app.handle().clone());
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                let _ = window.hide();
                api.prevent_close();
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running Pixa Tauri application");
}

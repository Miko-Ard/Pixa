use notify::{Event, RecursiveMode, Watcher};
use std::path::PathBuf;
use std::process::{Child, Command};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};
#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;
use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    Emitter, Manager, PhysicalPosition, PhysicalSize, Position, Size, WindowEvent,
};
use tauri_plugin_global_shortcut::{Code, GlobalShortcutExt, Modifiers, Shortcut, ShortcutState};

const LOGICAL_EXPANDED_W: f64 = 412.0;
const LOGICAL_EXPANDED_H: f64 = 656.0;
const LOGICAL_COLLAPSED_W: f64 = 68.0;
const LOGICAL_COLLAPSED_H: f64 = 144.0;
const COLLAPSE_DELAY: Duration = Duration::from_millis(360);

struct SidecarState(Mutex<Option<Child>>);

#[derive(Clone)]
struct NotchState {
    pinned: bool,
    busy: bool,
    expanded: bool,
    dock_side: String,
    dock_y_percent: i32,
    monitor_index: i32,
    monitor_left: i32,
    monitor_right: i32,
    exp_x: i32,
    exp_y: i32,
    exp_w: i32,
    exp_h: i32,
    col_x: i32,
    col_y: i32,
    col_w: i32,
    col_h: i32,
    outside_since: Option<Instant>,
}

struct NotchControllerState(Arc<Mutex<NotchState>>);

#[cfg(target_os = "windows")]
#[repr(C)]
struct WinPoint {
    x: i32,
    y: i32,
}

#[cfg(target_os = "windows")]
extern "system" {
    fn GetCursorPos(lp_point: *mut WinPoint) -> i32;
}

#[cfg(target_os = "windows")]
fn get_cursor_pos() -> Option<(i32, i32)> {
    let mut pt = WinPoint { x: 0, y: 0 };
    let ok = unsafe { GetCursorPos(&mut pt) };
    if ok != 0 {
        Some((pt.x, pt.y))
    } else {
        None
    }
}

#[cfg(not(target_os = "windows"))]
fn get_cursor_pos() -> Option<(i32, i32)> {
    None
}

fn apply_rect(app: &tauri::AppHandle, x: i32, y: i32, w: i32, h: i32) {
    if let Some(win) = app.get_webview_window("main") {
        let _ = win.set_size(Size::Physical(PhysicalSize {
            width: w.max(1) as u32,
            height: h.max(1) as u32,
        }));
        let _ = win.set_position(Position::Physical(PhysicalPosition { x, y }));
    }
}

fn emit_notch_state(app: &tauri::AppHandle, expanded: bool) {
    if let Some(win) = app.get_webview_window("main") {
        let flag = if expanded { "true" } else { "false" };
        let js = format!(
            "window.dispatchEvent(new CustomEvent('pixa:notch-state', {{ detail: {{ expanded: {flag} }} }}));"
        );
        let _ = win.eval(&js);
    }
}

fn compute_and_apply_geometry(app: &tauri::AppHandle, shared: &Arc<Mutex<NotchState>>) {
    let (monitor_index, dock_side, dock_y_percent) = {
        let Ok(g) = shared.lock() else { return };
        (g.monitor_index, g.dock_side.clone(), g.dock_y_percent)
    };

    let Some(win) = app.get_webview_window("main") else {
        return;
    };

    let monitors = win.available_monitors().unwrap_or_default();
    let target = if !monitors.is_empty() {
        let idx = (monitor_index.max(0) as usize).min(monitors.len() - 1);
        monitors[idx].clone()
    } else if let Ok(Some(m)) = win.primary_monitor() {
        m
    } else {
        return;
    };

    let scale = target.scale_factor();
    let m_pos = target.position();
    let m_size = target.size();
    let m_left = m_pos.x;
    let m_top = m_pos.y;
    let m_right = m_pos.x + (m_size.width as i32);
    let m_bottom = m_pos.y + (m_size.height as i32);
    let m_h = (m_bottom - m_top).max(200);

    let exp_w = (LOGICAL_EXPANDED_W * scale).round() as i32;
    let exp_h = (LOGICAL_EXPANDED_H * scale).round() as i32;
    let col_w = (LOGICAL_COLLAPSED_W * scale).round() as i32;
    let col_h = (LOGICAL_COLLAPSED_H * scale).round() as i32;

    let (exp_x, col_x) = if dock_side == "left" {
        (m_left, m_left)
    } else {
        (m_right - exp_w, m_right - col_w)
    };

    let frac = (dock_y_percent.clamp(5, 95) as f64) / 100.0;
    let exp_y = m_top + (((m_h - exp_h).max(0) as f64) * frac).round() as i32;
    let anchor_cy = exp_y + exp_h / 2;
    let col_y = (anchor_cy - col_h / 2).clamp(m_top, (m_bottom - col_h).max(m_top));

    if let Ok(mut g) = shared.lock() {
        g.monitor_left = m_left;
        g.monitor_right = m_right;
        g.exp_x = exp_x;
        g.exp_y = exp_y;
        g.exp_w = exp_w;
        g.exp_h = exp_h;
        g.col_x = col_x;
        g.col_y = col_y;
        g.col_w = col_w;
        g.col_h = col_h;
    }

    // Always keep OS window at fixed expanded bounds (zero resize flicker / swapchain reallocation!)
    apply_rect(app, exp_x, exp_y, exp_w, exp_h);
}

fn expand_window(app: &tauri::AppHandle, shared: &Arc<Mutex<NotchState>>) {
    {
        let Ok(mut g) = shared.lock() else { return };
        g.outside_since = None;
        if g.expanded {
            return;
        }
        g.expanded = true;
    }
    if let Some(win) = app.get_webview_window("main") {
        let _ = win.set_ignore_cursor_events(false);
        let _ = win.show();
    }
    emit_notch_state(app, true);
}

fn collapse_window(app: &tauri::AppHandle, shared: &Arc<Mutex<NotchState>>) {
    {
        let Ok(mut g) = shared.lock() else { return };
        if !g.expanded || g.pinned || g.busy {
            return;
        }
        g.expanded = false;
        g.outside_since = None;
    }
    if let Some(win) = app.get_webview_window("main") {
        let _ = win.set_ignore_cursor_events(true);
    }
    emit_notch_state(app, false);
}

fn start_hover_poll(app_handle: tauri::AppHandle, shared: Arc<Mutex<NotchState>>) {
    std::thread::spawn(move || loop {
        if let Some((cx, cy)) = get_cursor_pos() {
            let action = {
                let Ok(mut g) = shared.lock() else {
                    std::thread::sleep(Duration::from_millis(60));
                    continue;
                };
                if !g.expanded {
                    let near = if g.dock_side == "left" {
                        cx >= g.monitor_left - 2
                            && cx <= g.monitor_left + g.col_w + 14
                            && cy >= g.col_y
                            && cy <= g.col_y + g.col_h
                    } else {
                        cx >= g.monitor_right - g.col_w - 14
                            && cx <= g.monitor_right + 2
                            && cy >= g.col_y
                            && cy <= g.col_y + g.col_h
                    };
                    if near {
                        Some("expand")
                    } else {
                        None
                    }
                } else if !g.pinned && !g.busy {
                    let inside = if g.dock_side == "left" {
                        cx >= g.monitor_left - 2
                            && cx <= g.monitor_left + g.exp_w
                            && cy >= g.exp_y
                            && cy <= g.exp_y + g.exp_h
                    } else {
                        cx >= g.exp_x
                            && cx <= g.monitor_right + 2
                            && cy >= g.exp_y
                            && cy <= g.exp_y + g.exp_h
                    };
                    if inside {
                        g.outside_since = None;
                        None
                    } else {
                        let now = Instant::now();
                        match g.outside_since {
                            None => {
                                g.outside_since = Some(now);
                                None
                            }
                            Some(t) if now.duration_since(t) >= COLLAPSE_DELAY => Some("collapse"),
                            Some(_) => None,
                        }
                    }
                } else {
                    g.outside_since = None;
                    None
                }
            };
            match action {
                Some("expand") => expand_window(&app_handle, &shared),
                Some("collapse") => collapse_window(&app_handle, &shared),
                _ => {}
            }
        }
        std::thread::sleep(Duration::from_millis(40));
    });
}

#[tauri::command]
fn set_pinned(value: bool, state: tauri::State<'_, NotchControllerState>) -> bool {
    if let Ok(mut guard) = state.0.lock() {
        guard.pinned = value;
        if value {
            guard.outside_since = None;
        }
    }
    true
}

#[tauri::command]
fn set_busy(value: bool, state: tauri::State<'_, NotchControllerState>) -> bool {
    if let Ok(mut guard) = state.0.lock() {
        guard.busy = value;
        if value {
            guard.outside_since = None;
        }
    }
    true
}

#[tauri::command]
fn set_expanded(
    value: bool,
    app: tauri::AppHandle,
    state: tauri::State<'_, NotchControllerState>,
) -> bool {
    if value {
        expand_window(&app, &state.0);
    } else {
        collapse_window(&app, &state.0);
    }
    true
}

#[tauri::command]
fn set_monitor(
    index: i32,
    app: tauri::AppHandle,
    state: tauri::State<'_, NotchControllerState>,
) -> bool {
    if let Ok(mut guard) = state.0.lock() {
        guard.monitor_index = index.max(0);
        guard.outside_since = None;
    }
    compute_and_apply_geometry(&app, &state.0);
    true
}

#[tauri::command]
fn set_dock_position(
    side: String,
    y_percent: i32,
    app: tauri::AppHandle,
    state: tauri::State<'_, NotchControllerState>,
) -> bool {
    if let Ok(mut guard) = state.0.lock() {
        guard.dock_side = if side == "left" {
            "left".to_string()
        } else {
            "right".to_string()
        };
        guard.dock_y_percent = y_percent.clamp(5, 95);
        guard.outside_since = None;
    }
    compute_and_apply_geometry(&app, &state.0);
    true
}

#[tauri::command]
fn quit_app(app: tauri::AppHandle) {
    if let Some(state) = app.try_state::<SidecarState>() {
        if let Ok(mut guard) = state.0.lock() {
            if let Some(mut child) = guard.take() {
                let _ = child.kill();
            }
        }
    }
    app.exit(0);
}

fn find_backend_dir() -> Option<PathBuf> {
    if PathBuf::from("backend/.venv/Scripts/python.exe").is_file() {
        return Some(PathBuf::from("backend"));
    }
    if let Ok(exe_path) = std::env::current_exe() {
        for ancestor in exe_path.ancestors() {
            let candidate = ancestor.join("backend");
            if candidate.join(".venv/Scripts/python.exe").is_file() {
                return Some(candidate);
            }
        }
    }
    None
}

fn spawn_python_sidecar() -> Option<Child> {
    let bundled_sidecar = PathBuf::from("pixa-backend.exe");
    let mut cmd = if bundled_sidecar.is_file() {
        Command::new(bundled_sidecar)
    } else if let Some(backend_dir) = find_backend_dir() {
        let python_bin = backend_dir.join(".venv/Scripts/python.exe");
        let mut c = Command::new(python_bin);
        c.args(["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "18765"])
            .current_dir(backend_dir);
        c
    } else {
        let mut c = Command::new("python");
        c.args(["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "18765"])
            .current_dir("backend");
        c
    };
    #[cfg(target_os = "windows")]
    cmd.creation_flags(0x08000000); // CREATE_NO_WINDOW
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
    let notch_state = Arc::new(Mutex::new(NotchState {
        pinned: false,
        busy: false,
        expanded: false,
        dock_side: "right".to_string(),
        dock_y_percent: 50,
        monitor_index: 0,
        monitor_left: 0,
        monitor_right: 1920,
        exp_x: 0,
        exp_y: 0,
        exp_w: LOGICAL_EXPANDED_W as i32,
        exp_h: LOGICAL_EXPANDED_H as i32,
        col_x: 0,
        col_y: 0,
        col_w: LOGICAL_COLLAPSED_W as i32,
        col_h: LOGICAL_COLLAPSED_H as i32,
        outside_since: None,
    }));

    tauri::Builder::default()
        .manage(SidecarState(Mutex::new(spawn_python_sidecar())))
        .manage(NotchControllerState(Arc::clone(&notch_state)))
        .invoke_handler(tauri::generate_handler![
            set_pinned,
            set_busy,
            set_expanded,
            set_monitor,
            set_dock_position,
            quit_app,
        ])
        .plugin(
            tauri_plugin_global_shortcut::Builder::new()
                .with_handler(|app, _shortcut, event| {
                    if event.state() == ShortcutState::Pressed {
                        if let Some(state) = app.try_state::<NotchControllerState>() {
                            expand_window(app, &state.0);
                        }
                        if let Some(window) = app.get_webview_window("main") {
                            let _ = window.eval("window.dispatchEvent(new CustomEvent('pixa:toggle-record'));");
                        }
                    }
                })
                .build(),
        )
        .setup(move |app| {
            let shortcut = Shortcut::new(Some(Modifiers::CONTROL | Modifiers::SHIFT), Code::Space);
            let _ = app.global_shortcut().register(shortcut);

            let show_i = MenuItem::with_id(app, "show", "Show / Focus Pixa", true, None::<&str>)?;
            let quit_i = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show_i, &quit_i])?;

            TrayIconBuilder::new()
                .menu(&menu)
                .on_menu_event(|app, event| match event.id().as_ref() {
                    "show" => {
                        if let Some(state) = app.try_state::<NotchControllerState>() {
                            expand_window(app, &state.0);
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
            compute_and_apply_geometry(app.handle(), &notch_state);
            if let Some(win) = app.get_webview_window("main") {
                let _ = win.set_ignore_cursor_events(true);
            }
            start_hover_poll(app.handle().clone(), Arc::clone(&notch_state));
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

// Unified desktop shell bridge supporting PyWebView (current) and Tauri v2 (Rust target).
type TauriInternals = {
  invoke?: <T = unknown>(cmd: string, args?: Record<string, unknown>) => Promise<T>;
};

declare global {
  interface Window {
    pywebview?: {
      api?: {
        set_always_on_top?: (value: boolean) => void;
        set_pinned?: (value: boolean) => void;
        set_busy?: (value: boolean) => void;
        set_expanded?: (value: boolean) => void;
        set_monitor?: (index: number) => void;
        set_dock_position?: (side: string, yPercent: number) => void;
        quit_app?: () => void;
      };
    };
    __TAURI_INTERNALS__?: TauriInternals;
  }
}

function invokeTauri(cmd: string, args?: Record<string, unknown>): void {
  const fn = window.__TAURI_INTERNALS__?.invoke;
  if (typeof fn === "function") {
    void fn(cmd, args).catch(() => {
      // ignore if command is unavailable in current shell
    });
  }
}

export const desktopBridge = {
  setPinned(value: boolean): void {
    if (window.pywebview?.api?.set_pinned) {
      window.pywebview.api.set_pinned(value);
      return;
    }
    if (window.pywebview?.api?.set_always_on_top) {
      window.pywebview.api.set_always_on_top(value);
      return;
    }
    invokeTauri("set_pinned", { value });
  },

  setBusy(value: boolean): void {
    if (window.pywebview?.api?.set_busy) {
      window.pywebview.api.set_busy(value);
      return;
    }
    invokeTauri("set_busy", { value });
  },

  setExpanded(value: boolean): void {
    if (window.pywebview?.api?.set_expanded) {
      window.pywebview.api.set_expanded(value);
      return;
    }
    invokeTauri("set_expanded", { value });
  },

  setMonitor(index: number): void {
    if (window.pywebview?.api?.set_monitor) {
      window.pywebview.api.set_monitor(index);
      return;
    }
    invokeTauri("set_monitor", { index });
  },

  setDockPosition(side: "left" | "right", yPercent: number): void {
    if (window.pywebview?.api?.set_dock_position) {
      window.pywebview.api.set_dock_position(side, yPercent);
      return;
    }
    invokeTauri("set_dock_position", { side, yPercent });
  },

  quitApp(): void {
    if (window.pywebview?.api?.quit_app) {
      window.pywebview.api.quit_app();
      return;
    }
    invokeTauri("quit_app");
  },
};

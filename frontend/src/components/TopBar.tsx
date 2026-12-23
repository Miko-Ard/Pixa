import { Pin, RefreshCw, Settings } from "lucide-react";
import type { SessionInfo } from "../types";

interface TopBarProps {
  sessions: SessionInfo[];
  selectedSessionId: string;
  onSelectSession: (id: string) => void;
  onRefreshSessions: () => void;
  loadingSessions: boolean;
  alwaysOnTop: boolean;
  onToggleAlwaysOnTop: () => void;
  onOpenSettings: () => void;
}

function formatRelativeTime(iso: string): string {
  if (!iso) return "";
  const diffSec = Math.max(0, Math.floor((Date.now() - Date.parse(iso)) / 1000));
  if (diffSec < 60) return `${diffSec}s lalu`;
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m lalu`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}j lalu`;
  return `${Math.floor(diffSec / 86400)}h lalu`;
}

export function TopBar({
  sessions,
  selectedSessionId,
  onSelectSession,
  onRefreshSessions,
  loadingSessions,
  alwaysOnTop,
  onToggleAlwaysOnTop,
  onOpenSettings,
}: TopBarProps) {
  return (
    <header className="top-bar">
      <div className="session-select-wrap">
        <select
          className="select-control"
          aria-label="Sesi Antigravity CLI"
          value={selectedSessionId}
          onChange={(e) => onSelectSession(e.target.value)}
        >
          <option value="">Tanpa konteks sesi</option>
          {sessions.map((s) => (
            <option key={s.id} value={s.id}>
              {s.title} ({formatRelativeTime(s.modified_at)})
            </option>
          ))}
        </select>
      </div>

      <button
        type="button"
        className="icon-btn"
        title="Muat ulang daftar sesi"
        onClick={onRefreshSessions}
      >
        <RefreshCw size={14} className={loadingSessions ? "spin" : ""} />
      </button>

      <button
        type="button"
        className={`icon-btn ${alwaysOnTop ? "active" : ""}`}
        title={alwaysOnTop ? "Selalu di atas (aktif)" : "Selalu di atas (nonaktif)"}
        onClick={onToggleAlwaysOnTop}
      >
        <Pin size={14} />
      </button>

      <button
        type="button"
        className="icon-btn"
        title="Pengaturan"
        onClick={onOpenSettings}
      >
        <Settings size={14} />
      </button>
    </header>
  );
}

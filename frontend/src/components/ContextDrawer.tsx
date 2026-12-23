import { Loader2, RefreshCw } from "lucide-react";
import type { ContextSnapshotResponse } from "../types";

interface ContextDrawerProps {
  snapshot: ContextSnapshotResponse | null;
  syncing: boolean;
  onSync: (forceFull: boolean) => void;
}

export function ContextDrawer({ snapshot, syncing, onSync }: ContextDrawerProps) {
  if (!snapshot) {
    return (
      <div className="drawer-panel">
        <span style={{ color: "var(--text-muted)" }}>
          Pilih sesi Antigravity CLI untuk melihat Context Snapshot.
        </span>
      </div>
    );
  }

  return (
    <div className="drawer-panel">
      <div className="drawer-head">
        <strong style={{ fontSize: "12px" }}>Context Snapshot</strong>
        <div className="editor-actions">
          <button
            type="button"
            className="btn-secondary"
            disabled={syncing}
            onClick={() => onSync(false)}
          >
            {syncing ? <Loader2 size={12} className="spin" /> : <RefreshCw size={12} />}
            Sync delta
          </button>
          <button
            type="button"
            className="btn-secondary"
            disabled={syncing}
            onClick={() => onSync(true)}
          >
            Rebuild
          </button>
        </div>
      </div>

      <pre className="snapshot-pre">
        {snapshot.context_summary || "(Belum disinkronkan. Klik Sync delta untuk membuat snapshot pertama.)"}
      </pre>

      {snapshot.vocabulary_hints && (
        <div style={{ fontSize: "11px", color: "var(--text-muted)" }}>
          Vocab hint Whisper: {snapshot.vocabulary_hints}
        </div>
      )}

      <div style={{ fontSize: "11px", color: "var(--text-muted)" }}>
        Last step synced: {snapshot.last_synced_msg_id} | Pesan mentah terakhir disertakan:{" "}
        {snapshot.recent_messages.length}
      </div>
    </div>
  );
}

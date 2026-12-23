import { Trash2 } from "lucide-react";
import type { HistoryItem } from "../types";

interface HistoryDrawerProps {
  items: HistoryItem[];
  onLoad: (item: HistoryItem) => void;
  onDelete: (id: number) => void;
}

export function HistoryDrawer({ items, onLoad, onDelete }: HistoryDrawerProps) {
  return (
    <div className="drawer-panel">
      <div className="drawer-head">
        <strong style={{ fontSize: "12px" }}>Riwayat prompt ({items.length})</strong>
      </div>

      {items.length === 0 ? (
        <span style={{ color: "var(--text-muted)" }}>Belum ada riwayat prompt.</span>
      ) : (
        items.map((item) => (
          <div key={item.id} className="history-item" onClick={() => onLoad(item)}>
            <div className="history-meta">
              <span>{item.style}</span>
              <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                {item.created_at.slice(0, 16).replace("T", " ")}
                <button
                  type="button"
                  style={{ background: "none", border: "none", cursor: "pointer", color: "var(--text-muted)" }}
                  title="Hapus"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDelete(item.id);
                  }}
                >
                  <Trash2 size={12} />
                </button>
              </span>
            </div>
            <div className="history-preview">{item.refined_prompt}</div>
          </div>
        ))
      )}
    </div>
  );
}

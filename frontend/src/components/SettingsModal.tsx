import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { api } from "../api";
import type { AudioDevice, HealthResponse, SettingsModel } from "../types";

interface SettingsModalProps {
  settings: SettingsModel;
  health: HealthResponse | null;
  onUpdate: (updates: Partial<SettingsModel>) => void;
  onClose: () => void;
}

export function SettingsModal({ settings, health, onUpdate, onClose }: SettingsModalProps) {
  const [devices, setDevices] = useState<AudioDevice[]>([]);

  useEffect(() => {
    api
      .audioDevices()
      .then((list) => setDevices(list))
      .catch(() => setDevices([]));
  }, []);

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-head">
          <strong style={{ fontSize: "13.5px" }}>Pengaturan Pixa</strong>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Tutup">
            <X size={14} />
          </button>
        </div>

        <div className="modal-field">
          <label htmlFor="stt-engine">Engine STT</label>
          <select
            id="stt-engine"
            className="select-control"
            value={settings.stt_engine}
            onChange={(e) =>
              onUpdate({ stt_engine: e.target.value as "web_speech" | "whisper" })
            }
          >
            <option value="web_speech">Web Speech (Real-time, seperti Claude)</option>
            <option value="whisper">faster-whisper (Lokal offline)</option>
          </select>
        </div>

        <div className="modal-field">
          <label htmlFor="stt-language">Bahasa transkripsi</label>
          <select
            id="stt-language"
            className="select-control"
            value={settings.language}
            onChange={(e) =>
              onUpdate({ language: e.target.value as "id" | "auto" | "en" })
            }
          >
            <option value="id">Bahasa Indonesia (ID + istilah EN)</option>
            <option value="auto">Auto-detect</option>
            <option value="en">English</option>
          </select>
        </div>

        <div className="modal-field">
          <label htmlFor="mic-device">Mikrofon</label>
          <select
            id="mic-device"
            className="select-control"
            value={settings.mic_device_id}
            onChange={(e) => onUpdate({ mic_device_id: e.target.value })}
          >
            <option value="">Default sistem</option>
            {devices.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
                {d.is_default ? " (default)" : ""}
              </option>
            ))}
          </select>
        </div>

        <div className="modal-field">
          <label htmlFor="whisper-model">Model faster-whisper (lokal)</label>
          <select
            id="whisper-model"
            className="select-control"
            value={settings.whisper_model}
            onChange={(e) =>
              onUpdate({ whisper_model: e.target.value as "small" | "large-v3-turbo" })
            }
          >
            <option value="small">small — Cepat &amp; ringan (CPU/GPU)</option>
            <option value="large-v3-turbo">large-v3-turbo — Akurasi tinggi ID+EN</option>
          </select>
        </div>

        <label className="toggle-label">
          <input
            type="checkbox"
            checked={settings.use_vocab_hints}
            onChange={(e) => onUpdate({ use_vocab_hints: e.target.checked })}
          />
          Kirim istilah teknis dari Context Snapshot ke Whisper (initial_prompt)
        </label>

        <label className="toggle-label">
          <input
            type="checkbox"
            checked={settings.auto_refine}
            onChange={(e) => onUpdate({ auto_refine: e.target.checked })}
          />
          Auto-refine otomatis setelah tombol Stop ditekan
        </label>

        <div className="snapshot-pre" style={{ fontSize: "11px" }}>
          STT device: {health?.stt.device ?? "unloaded"} ({health?.stt.compute_type ?? "-"})
          {"\n"}Hotkey global: {settings.hotkey}
          {"\n"}CLI: {health?.agy_executable ?? "agy"}
        </div>
      </div>
    </div>
  );
}

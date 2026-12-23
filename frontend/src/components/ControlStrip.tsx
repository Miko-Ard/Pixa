import type { ModelInfo, PromptStyleType } from "../types";

interface ControlStripProps {
  models: ModelInfo[];
  selectedModelId: string;
  onSelectModel: (id: string) => void;
  style: PromptStyleType;
  onSelectStyle: (style: PromptStyleType) => void;
}

const STYLES: { value: PromptStyleType; label: string }[] = [
  { value: "singkat", label: "Singkat" },
  { value: "teknis_detail", label: "Detail" },
  { value: "bug_report", label: "Bug" },
];

export function ControlStrip({
  models,
  selectedModelId,
  onSelectModel,
  style,
  onSelectStyle,
}: ControlStripProps) {
  return (
    <div className="control-strip">
      <select
        className="select-control"
        aria-label="Model AI formatter"
        value={selectedModelId}
        onChange={(e) => onSelectModel(e.target.value)}
      >
        {models.map((m) => (
          <option key={m.id} value={m.id}>
            {m.name}
          </option>
        ))}
      </select>

      <div className="style-pills" role="group" aria-label="Gaya prompt">
        {STYLES.map((item) => (
          <button
            key={item.value}
            type="button"
            className={`style-pill ${style === item.value ? "active" : ""}`}
            onClick={() => onSelectStyle(item.value)}
          >
            {item.label}
          </button>
        ))}
      </div>
    </div>
  );
}

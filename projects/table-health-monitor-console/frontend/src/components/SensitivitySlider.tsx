interface Props {
  value: number;
  onChange: (v: number) => void;
}

export function SensitivitySlider({ value, onChange }: Props) {
  return (
    <label className="slider">
      <span>Sensitivity</span>
      <input
        type="range"
        min={0}
        max={1}
        step={0.05}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        aria-label="Sensitivity"
      />
      <output>{Math.round(value * 100)}%</output>
    </label>
  );
}

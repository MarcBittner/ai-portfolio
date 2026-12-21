import { useId, type InputHTMLAttributes } from "react";

type Props = { label: string; hint?: string; error?: string } & Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "id"
>;

export function TextField({ label, hint, error, ...rest }: Props) {
  const id = useId();
  const described = [hint && `${id}-h`, error && `${id}-e`].filter(Boolean).join(" ") || undefined;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        {...rest}
        aria-invalid={error ? true : undefined}
        aria-describedby={described}
      />
      {hint && (
        <span id={`${id}-h`} className="hint">
          {hint}
        </span>
      )}
      {error && (
        <span id={`${id}-e`} className="err" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}

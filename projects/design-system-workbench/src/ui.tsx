import { ButtonHTMLAttributes, createContext, InputHTMLAttributes, ReactNode, useContext, useId } from "react";

export type ButtonVariant = "primary" | "secondary" | "danger";
export type ButtonSize = "sm" | "md";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
}

const VARIANT: Record<ButtonVariant, string> = {
  primary: "bg-brand text-brand-ink border-transparent",
  secondary: "bg-surface text-ink border-line",
  danger: "bg-danger text-surface border-transparent",
};
const SIZE: Record<ButtonSize, string> = { sm: "px-2 py-1 text-sm", md: "px-4 py-2 text-base" };

export function Button({ variant = "primary", size = "md", className = "", ...rest }: ButtonProps) {
  return (
    <button
      {...rest}
      className={`rounded-ds border font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:opacity-50 ${VARIANT[variant]} ${SIZE[size]} ${className}`}
    />
  );
}

export function Badge({ children }: { children: ReactNode }) {
  return <span className="inline-block rounded-full border border-line px-2 text-xs text-muted">{children}</span>;
}

interface FieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
}

export function TextField({ label, error, ...rest }: FieldProps) {
  const id = useId();
  const errId = `${id}-err`;
  return (
    <div className="flex flex-col gap-1">
      {label ? <label htmlFor={id} className="text-sm font-medium text-ink">{label}</label> : null}
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errId : undefined}
        className="rounded-ds border border-line bg-surface px-3 py-2 text-ink"
        {...rest}
      />
      {error ? <p id={errId} role="alert" className="text-sm text-danger">{error}</p> : null}
    </div>
  );
}

const CardCtx = createContext<string>("");

export function Card({ children }: { children: ReactNode }) {
  const id = useId();
  return (
    <CardCtx.Provider value={id}>
      <section aria-labelledby={id} className="rounded-ds border border-line bg-surface p-4">
        {children}
      </section>
    </CardCtx.Provider>
  );
}
Card.Header = function CardHeader({ children }: { children: ReactNode }) {
  const id = useContext(CardCtx);
  return <h3 id={id} className="mb-2 text-lg font-semibold text-ink">{children}</h3>;
};
Card.Body = function CardBody({ children }: { children: ReactNode }) {
  return <div className="text-ink">{children}</div>;
};

import type { ButtonHTMLAttributes, ReactNode } from "react";

type Name = { children: ReactNode; label?: string } | { children?: undefined; label: string };
type Props = Name & {
  variant?: "primary" | "secondary" | "danger";
} & Omit<ButtonHTMLAttributes<HTMLButtonElement>, "children" | "aria-label">;

export function Button({ variant = "primary", label, children, ...rest }: Props) {
  const cls = variant === "primary" ? "btn" : `btn ${variant}`;
  return (
    <button type="button" {...rest} className={cls} aria-label={children ? undefined : label}>
      {children ?? <span aria-hidden="true">✕</span>}
    </button>
  );
}

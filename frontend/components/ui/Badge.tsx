import { cn } from "@/lib/utils";

export type BadgeTone =
  | "neutral"
  | "crimson"
  | "success"
  | "warning"
  | "danger"
  | "info";

interface BadgeProps {
  children: React.ReactNode;
  tone?: BadgeTone;
  dot?: boolean;
  mono?: boolean;
  className?: string;
}

const toneClasses: Record<BadgeTone, string> = {
  neutral: "border-hairline-strong bg-raised text-ink-secondary",
  crimson: "border-accent/25 bg-accent-subtle text-accent",
  success: "border-success/25 bg-success/10 text-success",
  warning: "border-warning/25 bg-warning/10 text-warning",
  danger: "border-danger/25 bg-danger/10 text-danger",
  info: "border-info/25 bg-info/10 text-info",
};

const dotClasses: Record<BadgeTone, string> = {
  neutral: "bg-ink-muted",
  crimson: "bg-accent",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  info: "bg-info",
};

export function Badge({
  children,
  tone = "neutral",
  dot = false,
  mono = false,
  className,
}: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-[6px] border px-2 py-0.5 text-xs font-medium leading-5",
        mono && "font-mono tabular-nums",
        toneClasses[tone],
        className
      )}
    >
      {dot ? (
        <span
          aria-hidden="true"
          className={cn("h-1.5 w-1.5 rounded-full shrink-0", dotClasses[tone])}
        />
      ) : null}
      <span>{children}</span>
    </span>
  );
}

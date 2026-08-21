import { cn } from "@/lib/utils";

interface BrandMarkProps {
  className?: string;
  size?: number;
}

export function BrandMark({ className, size = 28 }: BrandMarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 28 28"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      className={cn("text-accent shrink-0", className)}
    >
      <rect
        x="2"
        y="2"
        width="24"
        height="24"
        rx="6"
        stroke="currentColor"
        strokeWidth="1.75"
      />
      <circle
        cx="14"
        cy="14"
        r="6"
        stroke="currentColor"
        strokeWidth="1.75"
      />
      <circle cx="14" cy="14" r="2" fill="currentColor" />
      <path
        d="M14 5V8M14 20V23M5 14H8M20 14H23"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
    </svg>
  );
}

import { type IconProps, outlineIconProps } from "@/components/icons/icon-props";

export function GamepadIcon({ className }: IconProps) {
  return (
    <svg {...outlineIconProps} className={className} aria-hidden>
      <path d="M6 11h4" />
      <path d="M8 9v4" />
      <path d="M15 12h.01" />
      <path d="M18 10h.01" />
      <path d="M17.32 5H6.68a4 4 0 0 0-3.98 3.59l-.69 6.1A3 3 0 0 0 5 18c1 0 1.6-.5 2.1-1.1L8.5 15h7l1.4 1.9c.5.6 1.1 1.1 2.1 1.1a3 3 0 0 0 2.99-3.31l-.69-6.1A4 4 0 0 0 17.32 5Z" />
    </svg>
  );
}

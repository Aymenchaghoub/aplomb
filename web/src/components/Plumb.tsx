/** The weight of the logo, under its thread. Always this shape. */
export const WEIGHT = "M7 13H13V17L20 23L10 42L0 23L7 17Z";

/** An empty plumb: nothing was found, or brought back. Its thread goes up out of its box. */
export function EmptyPlumb({ className }: { className: string }) {
  return (
    <svg className={className} viewBox="0 0 20 42" aria-hidden="true">
      <path d="M10-1000V13" />
      <path d={WEIGHT} />
    </svg>
  );
}

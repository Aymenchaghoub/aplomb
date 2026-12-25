/** The plumb line of the green screens. Empty: nothing holds the thread. Decorative. */
export function Plumb({ isEmpty = false }: { isEmpty?: boolean }) {
  return (
    <svg
      className="plumb"
      viewBox="0 0 96 420"
      data-empty={isEmpty || undefined}
      aria-hidden="true"
    >
      <path d="M48-2000V296" />
      <path className="plumb__weight" d="M40 296h16v14h-16zM18 310h60v34L48 412 18 344z" />
    </svg>
  );
}

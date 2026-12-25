import { WEIGHT } from "./Plumb";

const UNDER = Array.from({ length: 11 }, (_, rank) => 11 - rank);
const LINES = [60, 74, 88, 102, 116, 270, 284, 298];
const ROWS = [176, 196, 216, 236];

/** A pile of printed sheets, and the plumb line beside one cell of a table. Decorative. */
export function Sheets() {
  return (
    <svg className="sheets" viewBox="0 0 450 420" aria-hidden="true">
      {/* A flat sheet of 250 by 320, seen from the side and from above. */}
      {UNDER.map((rank) => (
        <rect
          key={rank}
          className="sheets__page"
          data-dark={rank % 2 === 1 || undefined}
          width="250"
          height="320"
          transform={`matrix(.88 .3 -.62 .52 ${215 + ((rank * 5) % 7) - 3} ${50 + 9 * rank})`}
        />
      ))}
      <g transform="matrix(.88 .3 -.62 .52 215 50)">
        <rect className="sheets__page" width="250" height="320" />
        <path className="sheets__title" d="M28 32H190" />
        <path
          className="sheets__text"
          d={LINES.map((y, rank) => `M28 ${y}H${rank === 4 ? 150 : 222}`).join("")}
        />
        <path className="sheets__rules" d="M28 140H222M28 162H222M28 250H222" />
        <path className="sheets__text" d="M100 151H126M146 151H172M192 151H218" />
        <path
          className="sheets__text"
          d={ROWS.map((y) => `M32 ${y}H76M100 ${y}H126M146 ${y}H172M192 ${y}H218`).join("")}
        />
        <rect className="sheets__cell" x="138" y="205" width="42" height="22" />
      </g>
      <g className="sheets__line">
        <path d="M172-1000V160" />
        <path className="sheets__weight" d={WEIGHT} transform="translate(154 138) scale(1.8)" />
      </g>
    </svg>
  );
}

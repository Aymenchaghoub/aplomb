import { type CSSProperties, useEffect, useId, useRef, useState } from "react";
import type { Article } from "../api";
import { Link } from "../router";

function authorsOf(names: string[]): string {
  if (names.length <= 3) return names.join(", ");
  return `${names.slice(0, 2).join(", ")} et ${names.length - 2} autres`;
}

/** One article of the pile, seen from the side: a little thicker when it has more pages. */
export function Slab({
  article,
  isReachable,
  onReach,
  onDelete,
}: {
  article: Article;
  isReachable: boolean;
  onReach: () => void;
  onDelete: () => void;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const id = useId();

  useEffect(() => {
    if (!isOpen) return;
    const close = (event: Event) => {
      if (!box.current?.contains(event.target as Node)) setIsOpen(false);
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("focusin", close);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("focusin", close);
    };
  }, [isOpen]);

  const style = {
    "--thickness": `${Math.min(article.page_count, 60) / 3}px`,
    "--read": article.last_page / article.page_count,
    "--shift": `${(article.id * 7) % 5}px`,
  } as CSSProperties;

  return (
    <li className="slab" style={style} data-article={article.id} onFocus={onReach}>
      <Link href={`/article/${article.id}`} className="slab__link" tabIndex={isReachable ? 0 : -1}>
        <strong lang="en">{article.title}</strong>
        <span>{authorsOf(article.authors)}</span>
        <span className="slab__place">
          Version {article.version},{" "}
          {article.opened_at
            ? `page ${article.last_page} sur ${article.page_count}`
            : `${article.page_count} pages, pas encore ouvert`}
        </span>
      </Link>
      {article.last_page > 1 && <i className="slab__bookmark" aria-hidden="true" />}
      {/* biome-ignore lint/a11y/noStaticElementInteractions: Escape closes the menu from any of its buttons */}
      <div
        ref={box}
        className="slab__menu"
        onKeyDown={(event) => {
          if (event.key !== "Escape" || !isOpen) return;
          setIsOpen(false);
          button.current?.focus();
        }}
      >
        <button
          ref={button}
          type="button"
          aria-expanded={isOpen}
          aria-controls={id}
          aria-label={`Options de «\u00a0${article.title}\u00a0»`}
          tabIndex={isReachable ? 0 : -1}
          onClick={() => setIsOpen(!isOpen)}
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="5" cy="12" r="2" />
            <circle cx="12" cy="12" r="2" />
            <circle cx="19" cy="12" r="2" />
          </svg>
        </button>
        <div id={id} hidden={!isOpen}>
          <button
            type="button"
            onClick={() => {
              setIsOpen(false);
              onDelete();
            }}
          >
            Supprimer
          </button>
        </div>
      </div>
    </li>
  );
}

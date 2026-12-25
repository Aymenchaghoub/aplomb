import { useDeferredValue, useId, useState } from "react";
import { addressOf, GLOSSARY, SOURCES, type Term } from "./glossary";

const plain = (text: string) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

const SORTED = [...GLOSSARY].sort((a, b) => a.english.localeCompare(b.english, "en"));

export function TermList({ terms }: { terms: Term[] }) {
  return (
    <ul className="terms">
      {terms.map((term) => (
        <li key={term.english}>
          <details>
            <summary>
              <strong lang="en">{term.english}</strong>
              {term.french !== term.english && <> : {term.french}</>}
            </summary>
            <p>{term.text}</p>
            <p className="tools__note">
              D’après{" "}
              <a href={addressOf(term)} target="_blank" rel="noopener noreferrer">
                {SOURCES[term.source].name}
              </a>
              , {SOURCES[term.source].licence}.
            </p>
          </details>
        </li>
      ))}
    </ul>
  );
}

export function Glossary() {
  const id = useId();
  const [search, setSearch] = useState("");
  const wanted = useDeferredValue(plain(search.trim()));
  const shown = SORTED.filter((term) =>
    [term.english, term.french, ...(term.also ?? [])].some((form) => plain(form).includes(wanted)),
  );
  return (
    <details className="fold glossary">
      <summary>
        <h2>Glossaire</h2>
      </summary>
      <p className="tools__note">Explications d’Aplomb, absentes de l’article.</p>
      <label htmlFor={id}>Chercher un mot en français ou en anglais</label>
      <input
        id={id}
        type="search"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
      />
      <p role="status" className="tools__note">
        {shown.length === 0
          ? "Aucun mot ne correspond. Ce glossaire est court : il ne contient pas tout."
          : `${shown.length} ${shown.length > 1 ? "mots" : "mot"}`}
      </p>
      <TermList terms={shown} />
    </details>
  );
}

import { useEffect, useRef } from "react";
import { HomePage } from "./pages/HomePage";
import { ImportPage } from "./pages/ImportPage";
import { LibraryPage } from "./pages/LibraryPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { ReaderPage } from "./pages/ReaderPage";
import { usePath } from "./router";

function page(path: string) {
  const [, section, id] = path.split("/");
  if (path === "/") return <HomePage />;
  if (path === "/bibliotheque") return <LibraryPage />;
  if (section === "import" && id) return <ImportPage key={id} jobId={id} />;
  if (section === "article" && /^\d+$/.test(id ?? ""))
    return <ReaderPage key={id} id={Number(id)} />;
  return <NotFoundPage />;
}

export function App() {
  const path = usePath();
  const previous = useRef(path);
  // A new screen starts at its title, for a screen reader as for the eye.
  useEffect(() => {
    if (previous.current === path) return;
    previous.current = path;
    window.scrollTo(0, 0);
    document.querySelector<HTMLElement>("h1")?.focus({ preventScroll: true });
  }, [path]);
  return page(path);
}

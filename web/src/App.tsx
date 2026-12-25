import { useEffect, useRef } from "react";
import { HomePage } from "./pages/HomePage";
import { ImportPage } from "./pages/ImportPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { ReaderPage } from "./pages/ReaderPage";
import { usePath } from "./router";

function page(path: string) {
  const [, section, id] = path.split("/");
  if (path === "/") return <HomePage />;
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
    document.querySelector<HTMLElement>("h1")?.focus({ preventScroll: true });
  }, [path]);
  return page(path);
}

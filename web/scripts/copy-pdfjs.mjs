// PDF.js reads these files at run time: character maps, substitute fonts, image decoders.
import { cpSync, rmSync } from "node:fs";

const target = new URL("../public/pdfjs/", import.meta.url);
rmSync(target, { recursive: true, force: true });
for (const folder of ["cmaps", "standard_fonts", "wasm", "iccs"]) {
  const source = new URL(`../node_modules/pdfjs-dist/${folder}/`, import.meta.url);
  cpSync(source, new URL(folder, target), { recursive: true });
}

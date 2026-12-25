// Files served as they are: what PDF.js reads at run time, and the licence of each delivered package.
import { cpSync, mkdirSync, readFileSync, rmSync } from "node:fs";

const root = new URL("../", import.meta.url);
const fresh = (folder) => {
  const target = new URL(`public/${folder}/`, root);
  rmSync(target, { recursive: true, force: true });
  mkdirSync(target, { recursive: true });
  return target;
};

const pdfjs = fresh("pdfjs");
for (const folder of ["cmaps", "standard_fonts", "wasm", "iccs"]) {
  cpSync(new URL(`node_modules/pdfjs-dist/${folder}/`, root), new URL(folder, pdfjs), {
    recursive: true,
    // GPL 2 with exceptions, which does not mix with the AGPL 3. A system font replaces it.
    filter: (path) => !/liberation/i.test(path),
  });
}

const licences = fresh("licences");
const { dependencies } = JSON.parse(readFileSync(new URL("package.json", root), "utf8"));
for (const name of [...Object.keys(dependencies), "scheduler"]) {
  const file = `${name.replace("@", "").replace("/", "-")}.txt`;
  cpSync(new URL(`node_modules/${name}/LICENSE`, root), new URL(file, licences));
}

// Print a Markdown table of the npm packages installed in the current folder.
// The licence is copied from each package, never guessed.
import { existsSync, readFileSync } from "node:fs";

const read = (path) => JSON.parse(readFileSync(path, "utf8"));
const rows = [];
for (const [path, { dev }] of Object.entries(read("package-lock.json").packages)) {
  if (!path || !existsSync(`${path}/package.json`)) continue;
  const { version, license } = read(`${path}/package.json`);
  // @napi-rs/canvas is an optional part of PDF.js for Node: the browser never receives it.
  const isDelivered = !dev && !path.includes("@napi-rs/");
  rows.push([path.replace("node_modules/", ""), version, license ?? "**Inconnue**", isDelivered]);
}
rows.sort((a, b) => b[3] - a[3] || (a[0] < b[0] ? -1 : 1));
console.log("| Paquet | Version | Licence | Livré au navigateur |");
console.log("|---|---|---|---|");
for (const [name, version, licence, isDelivered] of rows) {
  console.log(`| ${name} | ${version} | ${licence} | ${isDelivered ? "Oui" : "Non"} |`);
}

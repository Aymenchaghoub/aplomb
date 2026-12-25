"""Print a Markdown table of the Python packages installed where this script runs.

Inside a virtual environment, the packages of the base Python are listed too.

The licence is copied from the package metadata, never guessed. When the metadata says
nothing, the first lines of the shipped licence file are quoted, or the licence is "Inconnue".
"""

import re
import sys
import sysconfig
from importlib.metadata import Distribution, distributions

GENERIC = {"License :: OSI Approved"}


def shipped_heading(dist: Distribution) -> str:
    """Return the first two lines of the first licence file shipped with a package."""
    for file in dist.files or []:
        if re.match(r"(LICEN[CS]E|COPYING)", file.name, re.IGNORECASE):
            text = file.read_text(encoding="utf-8")
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            return f"« {', '.join(lines[:2])} »"
    return ""


def licence(dist: Distribution) -> tuple[str, str]:
    """Return the licence of a package and where it was read."""
    meta = dist.metadata
    if expression := meta.get("License-Expression"):
        return expression, "Expression SPDX"
    classifiers = [
        c.split(" :: ")[-1]
        for c in meta.get_all("Classifier") or []
        if c.startswith("License ::") and c not in GENERIC
    ]
    field = (meta.get("License") or "").strip()
    if field and "\n" not in field and len(field) <= 60:
        if len(classifiers) > 1:
            return f"{field} ({'; '.join(classifiers)})", "Champ License et classifieurs"
        return field, "Champ License"
    if classifiers:
        return "; ".join(classifiers), "Classifieur"
    if heading := shipped_heading(dist):
        return heading, "Début du fichier livré"
    return "**Inconnue**", "Rien de déclaré"


def main() -> None:
    """Print one row per package and version, sorted by name."""
    base = sysconfig.get_path("purelib", vars={"base": sys.base_prefix})
    found = distributions(path=[*sys.path, base])
    rows = {(d.metadata["Name"], d.version, *licence(d)) for d in found}
    print("| Paquet | Version | Licence | Lue dans |")
    print("|---|---|---|---|")
    for row in sorted(rows, key=lambda r: (r[0].lower(), r[1])):
        print("| " + " | ".join(row) + " |")


if __name__ == "__main__":
    main()

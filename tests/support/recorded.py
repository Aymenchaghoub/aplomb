"""Recorded outputs for the invented article: one question for each state of the answer.

They were written by hand in the format of the model, to show the interface. They measure nothing.
"""

from __future__ import annotations

import re

from tests.support.fake_ollama import claim, output

TABLE = {"ligne": "Quillon (large)", "groupe": "BLEU", "colonne": "EN-DE", "valeur": "28.16"}


def recorded(prompt: str) -> str:
    """The answer to the question at the end of the prompt, citing the passages by their text."""
    question = prompt.rsplit("Question : ", 1)[1]
    passages = re.findall(r"<passage numero=(\d+)[^>]*>\n(.*?)\n</passage>", prompt, re.S)

    def cite(words: str) -> int:
        return next((int(number) for number, text in passages if words in text), 99)

    table, results = cite("Table 1: BLEU"), cite("Translation models spend")
    if "scores" in question:
        return output(
            claim("Quillon (large) obtient un score de 28,16 vers l’allemand.", table, **TABLE),
            claim("Le modèle de base atteint 27,53 de l’anglais vers l’allemand.", results),
            claim("Quillon (large) obtient un score de 27,35 vers l’allemand.", table, **TABLE),
        )
    if "limites" in question:
        limits = cite("The gate looks at one token")
        return output(
            claim("La porte ne regarde qu’un mot et ignore ses voisins.", limits),
            claim("Le budget est réglé à la main.", limits),
        )
    if "matériel" in question:
        return output(abstention="totale")
    if "retirer" in question:
        return output(claim("Le modèle a coûté 987,65 euros à entraîner.", 1))
    return "Voici ma réponse."

"""What the words of a sentence say of its figures (ADR 0004).

The figure may be right and the sentence wrong: « n’atteint pas 41,8 », « dépasse 41,8 ».
These checks only refuse. Passing them does not prove that the passage supports the sentence.
"""

from __future__ import annotations

import re

from aplomb.figures import Figure, figures, squash, unit_named

ORDINALS = (
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth "
    "fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth"
).split()
_FRENCH_ORDINALS = (
    "deuxième troisième quatrième cinquième sixième septième huitième neuvième dixième onzième "
    "douzième treizième quatorzième quinzième seizième dix-septième dix-huitième dix-neuvième "
    "vingtième"
).split()

# « Ne… que » limits, it does not deny. « Pas » is also a step: « 8 pas », « un pas ».
_NOT = re.compile(
    r"\bn(?:e\s|[’'])(?!(?:(?!pas\b|plus\b)[\w-]+\s){1,5}qu(?:e\b|[’']))|\b(?:jamais|aucune?|nullement|ni)\b"
    r"|(?<!\d\s)(?<!un\s)(?<!le\s)(?<!les\s)(?<!des\s)(?<!de\s)(?<!par\s)\bpas\b",
    re.I,
)
_NOT_IN_ENGLISH = re.compile(
    r"\b(?:not(?! only)|never|cannot|neither|nor|without|none|fails?|failed|no (?:more|less|fewer"
    r"|longer))\b|n[’']t\b",
    re.I,
)

# « Gagne 41,8 points », « un gain de 41,8 », « 41,8 de plus »: a difference, not a value.
_CHANGE = (
    r"(?:gagn|perd[srua]|gains?\b|hausses?\b|baiss|écarts?\b|différences?\b|amélior|augment|rédui"
    r"|réduction|diminu|progress|chut|tomb|recul|grimp|bond|supérieure?s?\b|inférieure?s?\b)\w*"
)
_CHANGE_BEFORE = re.compile(
    rf"\b(?:{_CHANGE}\s+(?:(?:(?:le|la|les|son|sa|ses)\s+)?\w+\s+)?(?:de\s+|d[’'])"
    r"|(?:gagn|perd[srua])\w*\s+(?:\w+\s+){0,2}"
    r"|\b(?:écarts?|hausses?|baisses?|gains?|pertes? de|différences?|réductions?|augmentations?"
    r"|diminutions?|améliorations?|chutes?)\b[^.;:]*\b(?:est|atteint|sont)\s+(?:de\s+|d[’'])?"
    r"|(?:dépass|surpass|devanc|bat)\w*\s+(?:(?!avec|en|par|score)\w+\s+){1,8}?(?:de\s+|d[’']))$",
    re.I,
)
_CHANGE_AFTER = re.compile(r"^\s*(?:\w+\s+)?(?:de plus|de moins|supplémentaires?)\b", re.I)
_CHANGE_IN_ENGLISH = re.compile(
    r"\b(?:gaps?\b|margin|improv|gain|increas|decreas|reduc|drop(?!out)|differ|chang|delta"
    r"|more|less|fewer|higher|lower"
    r"|better|worse|faster|slower|outperform|exceed|surpass|additional|extra|rais|sav)|Δ",
    re.I,
)
_CHANGE_IN_HEADER = re.compile(
    r"\b(?:improvement|gain|increase|decrease|reduction|drop|difference|change|delta)|Δ", re.I
)

# A quantity without a figure, and what the article must say then.
_QUANTITIES = {
    r"moitiés?|demie?s?": r"half|halv|\b50\b|\.5\b|1/2|semi|twice|two times|factor of (?:2|two)\b",
    r"doubl\w+": r"doubl|twice|two|dual|both|\b2\b|2[x×]|twofold",
    r"tripl\w+": r"tripl|three|threefold|\b3\b|3[x×]",
    r"quadrupl\w+": r"quadrupl|four|\b4\b|4[x×]",
    r"quintupl\w+": r"quintupl|five|\b5\b|5[x×]",
    r"sextupl\w+": r"sextupl|six|\b6\b|6[x×]",
    r"décupl\w+": r"tenfold|ten times|\b10\b|10[x×]",
    r"nul(?:le)?s?": r"\bzero\b|\b0(?:\.0+)?\b|\bnull\b",
    r"journées?": r"\bdays?\b|\b24 hours",
    r"(?:chaque|tous les) jours?|quotidien\w*": r"\bdaily\b|(?:per|each|every|a) day\b",
    r"une? (?:quatr|cinqu|six|sept|huit|neuv|dix)ième (?:des?|du|d[’'])": r"1/\d|one[- ]\w+th\b"
    r"|\b(?:fourth|quarter|fifth|sixth|seventh|eighth|ninth|tenth) of",
    r"tiers": r"third|\b33\b|third-party",
    r"quarts?": r"quarter|fourth|\b25\b|1/4",
    r"dizaines?": r"\bten|\b[1-9]\d\b",
    r"douzaines?": r"dozen|twelve|\b12\b",
    r"quinzaines?": r"fifteen|\b15\b",
    r"vingtaines?": r"twenty|\b20\b",
    r"trentaines?": r"thirty|\b30\b",
    r"quarantaines?": r"forty|\b40\b",
    r"cinquantaines?": r"fifty|\b50\b",
    r"soixantaines?": r"sixty|\b60\b",
    r"centaines?": r"hundred|\b\d{3}\b",
    r"milliers?": r"thousand|\d,\d{3}|\b\d{4,}\b|\d[kK]\b",
    r"(?:des|de|quelques|plusieurs) millions?": r"million|\dM\b|\d,\d{3},\d{3}|10\^[678]\b",
    r"(?:des|de|quelques|plusieurs) milliards?": r"billion|\dB\b|10\^(?:9|1\d)\b",
    r"(?:des|de|quelques|plusieurs) billions?": r"trillion|\dT\b|10\^1[2-4]\b",
    r"(?:des|de|quelques|plusieurs) trillions?": r"quintillion|10\^(?:1[89]|20)\b",
    r"dixièmes?": r"tenth|0\.\d",
    r"centièmes?": r"hundredth|0\.\d\d",
    r"millièmes?": r"thousandth|0\.\d{3}",
    r"semestres?": r"semester|six months",
    r"trimestres?": r"quarter|three months",
    r"décennies?": r"decade|ten years",
    r"siècles?": r"centur",
    r"négati(?:f|ve|fs|ves)": r"negativ|(?<!\w)[-−]\s?\d",
}

# A short word right after a figure is a unit, unless it is one of these.
_SHORT_WORDS = frozenset(
    "à au aux ce ces de des du en est et eux il ils la le les lui ne ni on ont or ou où par pas "
    "peu que qui sa se ses si son sur un une y car puis".split()
)


def ranked(rank: int, text: str, after: str = "") -> bool:
    """« 6e » is written « 6th » or « sixth » in the article, and of the same thing.

    ``after`` follows the rank in the French sentence: « 2e couche » is not « second model ».
    """
    spelled = ORDINALS[rank - 1] if 1 <= rank <= len(ORDINALS) else "(?!)"
    if rank == 2:  # « 1 second » and « per second » are durations
        spelled = r"(?<!\d\s)(?<!per\s)(?<!one\s)(?<!each\s)(?<!every\s)second(?!s)"
    if rank == 1:
        spelled += "|initial"
    written = rf"(?<![\w.])(?:{rank}(?:st|nd|rd|th)|(?:{spelled})(?:ly)?)\b"
    noun = re.match(r"s?\s+([^\W\d_]{3,})", after)
    if not noun or noun[1].lower() in NEUTRAL - {"modèle", "modèles"}:
        return bool(re.search(written, text, re.I))
    names = "|".join(meanings(noun[1].lower(), {})) or f"{squash(noun[1])[:4]}\\w*"
    in_figures = "one|1" if rank == 1 else str(rank)
    return bool(
        re.search(rf"{written}(?:\W+\w+){{0,2}}?\W+(?:{names})\b", text, re.I)
        or re.search(rf"\b(?:{names})\s+(?:{in_figures})\b(?!\.\d)", text, re.I)
    )


def absent_quantity(sentence: str, texts: list[str]) -> str:
    """« La moitié » or « la deuxième couche » is a quantity too: the article must have it."""
    text = "\n".join(texts)
    for french, english in _QUANTITIES.items():
        said = re.search(rf"\b(?:{french})\b", sentence, re.I)
        if said and not re.search(english, text, re.I):
            return said[0]
    for said in re.finditer(r"\bpremi(?:er|ère)(?=s?\b)", sentence, re.I):
        if not ranked(1, text, sentence[said.end() :]):
            return said[0]
    # « La seconde couche » is a rank, « une seconde » is a duration.
    if said := re.search(
        r"\b(?:le|la|sa|son|ce|cette|au|du)\s+seconde?(?=\s+(?!pour|par|avec|dans|sur)[^\W\d_]{3,})",
        sentence,
        re.I,
    ):
        if not ranked(2, text, sentence[said.end() :]):
            return said[0]
    # « Huit dizaines » is eighty, whatever the article says of eight.
    if said := re.search(r"\b(?:dizaines?|douzaines?|centaines?|milliers?)\b", sentence, re.I):
        if any(not sentence[f.end : said.start()].strip() for f in figures(sentence, "fr")):
            return said[0]
    for match in re.finditer(r"\b[\w-]*ième(?=s?\b)", sentence.lower()):
        word = match[0]
        if word in _FRENCH_ORDINALS:
            if word == "dixième" and re.search(_QUANTITIES["dixièmes?"], text, re.I):
                continue
            if not ranked(_FRENCH_ORDINALS.index(word) + 2, text, sentence[match.end() :]):
                return word
        elif word not in {"centième", "millième", "énième"}:
            return word
    return ""


_PER = re.compile(
    r"^\s*(?:[\w’'-]+\s+){0,2}?par\s+(?:seconde|minute|heure|jour|semaine|mois|an|année|étape|époque"
    r"|itération|modèle|phrase|mot|token|image|exemple|couche|tête|GPU|machine|test|lot|question"
    r"|requête|personne|utilisateur)s?\b",
    re.I,
)
_PER_IN_ENGLISH = re.compile(
    r"\bper\b|\beach\b|\bevery\b|\w/\w|\ban? (?:second|minute|hour|day|week|month|year)\b", re.I
)
_BETWEEN = r"^\s*(?:[^\W\d_][\w’'-]*\s+){0,2}?"
_JOINED = re.compile(rf"{_BETWEEN}(?:(?P<sign>/|÷|[×x*])|sur|parmi|des)\s*(?:les\s+)?$", re.I)
_RANGE = re.compile(r"^\s*(?:[^\W\d_][\w’'-]*\s+)?(?:à|et|[-–])\s*$", re.I)
# « Passe de 71 à 21 » gives two values, not a range.
_GOES_FROM = re.compile(
    r"\b(?:pass|augment|rédui|baiss|mont|descen|diminu)\w*\s+(?:\w+\s+)?de\s*$", re.I
)
_RANGE_IN_ENGLISH = re.compile(r"^\s*(?:[a-z][\w-]*\s+)?(?:to|and|through|[-–])\s*$", re.I)
_JOINED_IN_ENGLISH = re.compile(
    rf"{_BETWEEN}(?:(?P<sign>/|÷|[×x*]|by|times)|(?:out )?of|in|on|from|over|among)\s*(?:the\s+)?$",
    re.I,
)


def _sentence_at(text: str, at: int) -> str:
    ends = [0, *(match.end() for match in re.finditer(r"[.!?]\s+(?=[A-Z])", text)), len(text)]
    return next((text[a:b] for a, b in zip(ends, ends[1:], strict=False) if a <= at < b), "")


def absent_relation(sentence: str, values: list[Figure], text: str) -> str:
    """« 8 par jour », « 2 sur 12 » or « 8 × 12 » says more than the two figures."""
    read = figures(text, "en")
    for figure in values:
        found = _PER.match(sentence[figure.end :])
        if not found:
            continue
        # « Each step takes 1 second » says nothing of the 8 GPUs of the sentence before.
        own = [_sentence_at(text, one.start) for one in read if one.value == figure.value]
        if not any(_PER_IN_ENGLISH.search(one) for one in own):
            return found[0].strip()
    joined = {
        (a.value, b.value, bool(link["sign"]))
        for a, b in zip(read, read[1:], strict=False)
        if (link := _JOINED_IN_ENGLISH.match(text[a.end : b.start]))
    }
    ranges = {
        (a.value, b.value)
        for a, b in zip(read, read[1:], strict=False)
        if _RANGE_IN_ENGLISH.match(text[a.end : b.start])
    }
    for a, b in zip(values, values[1:], strict=False):
        between = sentence[a.end : b.start]
        if a.unit and not between.strip():  # « 4 h 30 » is one duration
            return f"{a.text} {a.unit} {b.text}"
        before = sentence[: a.start]
        is_range = re.search(r"\b(?:de|entre)\s*$", before, re.I) and not _GOES_FROM.search(before)
        if is_range and _RANGE.match(between) and (a.value, b.value) not in ranges:
            return f"{a.text}{between}{b.text}"
        link = _JOINED.match(between)
        if link and (a.value, b.value, bool(link["sign"])) not in joined:
            # « 8 heures sur deux GPU » is a place, « 2 GPU sur 8 » is a share.
            is_share = (
                link["sign"]
                or "des" in between.split()
                or not re.match(r"\s*[^\W\d_]{2,}", sentence[b.end :])
            )
            if is_share:
                return f"{a.text}{between}{b.text}"
    return ""


def denies(sentence: str, figure: Figure) -> bool:
    """Whether the clause that holds the figure is negative: « n’utilise pas 8 GPU »."""
    before = re.split(r"[,;:]\s|\b(?:et|mais|car|donc|avec)\b", sentence[: figure.start])[-1]
    return is_negative(before)


def unknown_unit(sentence: str, figure: Figure, texts: list[str]) -> str:
    """« 8 pF »: a short word after a figure is refused, unless the article has it there."""
    if figure.unit:
        return ""
    long = re.match(
        r"[ \u00a0\u202f]?((?:kilo|méga|giga|téra|péta|micro|nano|pico|milli(?!er|on|ard))\w+)",
        sentence[figure.end :],
        re.I,
    )
    if long and squash(long[1])[:6] not in squash(" ".join(texts)):
        return long[1]
    found = re.match(r"[ \u00a0\u202f]?([^\W\d_]{1,3})(?![\w’'-])", sentence[figure.end :])
    if not found or found[1].lower() in _SHORT_WORDS:
        return ""
    word = found[1]
    if len(word) == 3:
        is_known = any(re.search(rf"\b{re.escape(word)}s?\b", text) for text in texts)
        return "" if is_known else word
    for text in texts:
        for read in figures(text, "en"):
            if read.value == figure.value and re.match(
                rf"[ \u00a0]?{re.escape(word)}\b", text[read.end :]
            ):
                return ""
    return word


def is_negative(sentence: str) -> bool:
    return bool(_NOT.search(sentence))


def meanings(word: str, measures: dict) -> set[str]:
    """What a French word of a sentence may be in an English table."""
    found = set(next((m for w, m in _MEANINGS.items() if re.fullmatch(w, word)), "").split())
    return found | next((m for w, m in measures.items() if re.fullmatch(w, word)), set())


def is_denied(text: str, figure: Figure) -> bool:
    """Whether the article says « not 8 » or « no more than 8 », in the same clause."""
    before = re.split(r"[.;:,]\s|\bbut\b", text[max(0, figure.start - 80) : figure.start])[-1]
    return bool(_NOT_IN_ENGLISH.search(before))


def has_negation(text: str) -> bool:
    return bool(_NOT_IN_ENGLISH.search(text) or re.search(r"\bno\b", text, re.I))


def is_change(sentence: str, figure: Figure) -> bool:
    """« Un gain de 2 points » gives a difference, « un score de 2 » gives a value."""
    return bool(
        _CHANGE_BEFORE.search(sentence[: figure.start])
        or _CHANGE_AFTER.search(sentence[figure.end :])
    )


def has_change(text: str, is_header: bool = False) -> bool:
    return bool((_CHANGE_IN_HEADER if is_header else _CHANGE_IN_ENGLISH).search(text))


def written_names(texts: list[str]) -> set[str]:
    """What the texts name, in whole words: « ResNet-10 » is not in « ResNet-101 »."""
    found = set()
    for text in texts:
        words = [squash(w) for w in re.findall(r"\d+(?:[.,]\d+)+|\d+|[^\W\d_]+", text)]
        for start in range(len(words)):
            for end in range(start + 1, min(len(words), start + 7) + 1):
                found.add("".join(words[start:end]))
    # « GPU » and « GPUs » are the same name.
    return found | {f"{one}s" for one in found} | {one.removesuffix("s") for one in found}


def absent_name(sentence: str, texts: list[str]) -> str:
    """« LSTM » or « ByteNet » in the sentence must be written in the place it speaks of."""
    known = written_names(texts)
    if (name := subject_name(sentence)) and squash(name) not in known:
        return name
    for match in re.finditer(r"(?<![\w])[^\W\d_][\w+-]*(?:(?<=\d)\.\d+)?", sentence):
        word = match[0].strip("-+")
        is_first = not re.sub(r"^.*[.!?:]\s", "", sentence[: match.start()], flags=re.S)
        capitals = sum(char.isupper() for char in word)
        if not capitals or (capitals == 1 and is_first) or unit_named(word):
            continue
        plain = squash(word)
        if plain not in known and plain.removesuffix("s") not in known:
            return word
    return ""


_SIZES = {
    "big": (r"grande?s?|gros(?:se|ses)?|big|large", r"big|bigger|large|larger|largest|biggest"),
    "small": (r"petite?s?|small|tiny", r"small|smaller|smallest|tiny"),
    "base": (r"base", r"base|baseline"),
}
_SIZED = r"(?:\)|\s+(?:[\w-]+\s+)?(?:models?|networks?|versions?|variants?|configurations?)\b)"


def is_other_size(sentence: str, source: str) -> bool:
    """« Le modèle de base » is not « our big model »."""
    said, theirs = set(), set()
    for size, (french, english) in _SIZES.items():
        if re.search(rf"\b(?:{french})\b", sentence, re.I):
            said.add(size)
        if re.search(rf"\b(?:{english}){_SIZED}", source, re.I):
            theirs.add(size)
    return bool(said and theirs and not said & theirs)


def own_names(article: list[dict]) -> list[str]:
    """What the authors call their own work, on the first page: « we propose …, the Alder »."""
    found = []
    for passage in article:
        if passage["page"] != 1:
            continue
        for match in re.finditer(
            r"\b(?:we (?:\w+ )?(?:propose|introduce|present|call|name|dub|develop)"
            r"|called|named|dubbed)\b"
            r"[^.;]{0,160}",
            passage["text"],
            re.I,
        ):
            after = match[0].split(" ", 1)[-1]
            if name := re.search(r"(?<![\w-])(?!RL\b|AI\b|ML\b)[A-Z][\w-]+", after):
                found.append(name[0])
    return found


# A cell gives one value. A sentence about it may use these words, and those of its table: any
# other one, such as « perd », « échoue » or « avant », may turn the value into something else.
NEUTRAL = frozenset(
    "le la les l un une des du de d et est sont a ont avec pour par que qui en au aux à dans sur "
    "ce cet cette ces il elle ils elles son sa ses leur leurs se s y dont selon c été ici soit "
    "ainsi également aussi lorsque quand chaque celui celle "
    "modèle modèles score scores valeur valeurs résultat résultats tâche tâches colonne ligne case "
    "tableau article auteurs version configuration variante système systèmes méthode approche "
    "mesure mesures métrique réseau architecture total performance performances qualité "
    "données jeu ensemble corpus évaluation référence texte taux nombre niveau point points "
    "paire égal égale "
    "vers depuis partir après pendant traduction traductions calcul calculs environ exactement "
    "avoir être obtenir atteindre".split()
)
_NEUTRAL_VERBS = re.compile(
    r"(?:obten|obtien|attei[gn]|donn|affich|réalis|présent|compt|utilis|occup|demand|nécessit"
    r"|mesur|vaut|valent|élèv|arriv|produi|enregistr|rapport|indiqu|contien|prend|prenn|pris"
    r"|possèd|comport|parvien|requi|évalu|consomm|trouv|effectu)\w*"
)
# What a table says in English, for a French sentence.
_MEANINGS = {
    r"moyen(?:ne)?s?": "mean average averaged avg",
    r"médian(?:e|es|s)?": "median",
    r"final(?:e|es|s)?|finaux": "final",
    r"couches?": "layer layers",
    r"faisceaux?": "beam",
    r"têtes?": "head heads h",
    r"étapes?|pas": "step steps",
    r"opérations?": "flops flop operations",
    r"entraîn\w*|apprentissage": "training trained train learning",
    r"phrases?": "sentence sentences",
    r"mots?": "word words",
    r"images?": "image images",
    r"graphes?": "graph graphs",
    r"nœuds?": "node nodes",
    r"arêtes?": "edge edges",
    r"classes?": "class classes",
    r"jeux": "game games",
    r"tests?": "test newstest",
    r"échantillons?": "sample samples",
    r"profondeur": "depth",
    r"largeur": "width",
    r"longueur": "length",
    r"dimensions?": "dimension dimensions",
    r"énergie": "energy",
    r"puissance": "power",
    r"débit": "throughput",
    r"latence": "latency",
    r"bruit": "noise",
    r"anglais\w*|allemand\w*|français\w*": "en de fr english german french",
    r"pourcentages?": "% percent percentage relative",
    r"relatif|relative|relatifs|relatives|rapport": "relative",
    r"humain(?:e|es|s)?": "human humans",
    r"meilleure?s?": "best",
    r"grande?s?|gros(?:se|ses)?": "big large",
    r"petite?s?": "small",
    r"seule?s?|unique|sans": "single without no",
}


def stranger(sentence: str, values: list[Figure], texts: list[str], measures: dict) -> str:
    """The first word of the sentence that neither the table nor the usual words explain."""
    text = " ".join(texts).lower()
    known = set(re.findall(r"\w+", text)) | ({"%"} if "%" in text else set())
    glued = squash(text)
    rest = sentence
    for figure in reversed(values):
        rest = f"{rest[: figure.start]} {rest[figure.end :]}"
    for match in re.finditer(r"[^\W\d_]+(?:-?\d\w*)?", rest):
        word = match[0].lower()
        if len(word) < 2 or word in NEUTRAL or word in known or _NEUTRAL_VERBS.fullmatch(word):
            continue
        if len(word) > 3 and squash(word) in glued:
            continue
        if len(word) > 5 and any(squash(other)[:5] == squash(word)[:5] for other in known):
            continue  # « complexité » and « complexity »
        if not meanings(word, measures) & known:
            return match[0]
    return ""


_PRONOUNS = frozenset(
    "il elle ils elles on cela ceci ce tout tous toutes chacun chacune rien personne qui".split()
)


def subject_name(sentence: str) -> str:
    """« Birch utilise… »: a first word without an article, before a verb, is a proper name."""
    found = re.match(r"([^\W\d_][\w-]*) (?:est|a|ont|sont|\w+) ", sentence)
    if not found or found[1].lower() in _PRONOUNS | NEUTRAL:
        return ""
    verb = sentence.split()[1].lower()
    is_verb = verb in {"est", "a", "sont", "ont", "était"} or _NEUTRAL_VERBS.fullmatch(verb)
    return found[1] if is_verb else ""

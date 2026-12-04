"""Forstår en talt sætning og finder den bedste titel i biblioteket.

Ingen Plex-afhængigheder her, så logikken kan testes alene.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from rapidfuzz import fuzz

# Ord der kan stå rundt om titlen, men aldrig er titlen alene.
FYLDORD = {
    "hej", "hallo", "kan", "du", "vil", "gider", "jeg", "gerne", "godt", "tænke", "mig",
    "at", "lad", "os", "må", "venligst", "please", "tak", "se", "vise", "vis", "afspil",
    "afspille", "spil", "spille", "start", "starte", "sæt", "sætte", "tænd", "for", "find",
    "finde", "filmen", "film", "serien", "serie", "programmet", "program", "den", "det",
    "en", "et", "noget", "på", "igen", "nu", "lige", "op", "lidt", "så", "og", "med",
    "have", "skal", "kunne", "gerne", "ville", "the", "a", "of", "i", "fra", "tv",
}

TALORD = {
    "første": 1, "en": 1, "et": 1, "anden": 2, "andet": 2, "to": 2, "tredje": 3, "tre": 3,
    "fjerde": 4, "fire": 4, "femte": 5, "fem": 5, "sjette": 6, "seks": 6, "syvende": 7,
    "syv": 7, "ottende": 8, "otte": 8, "niende": 9, "ni": 9, "tiende": 10, "ti": 10,
    "elleve": 11, "tolv": 12, "tretten": 13, "fjorten": 14, "femten": 15, "seksten": 16,
    "sytten": 17, "atten": 18, "nitten": 19, "tyve": 20,
}

_TAL = r"(\d+|" + "|".join(sorted(TALORD, key=len, reverse=True)) + r")"
_SAESON = re.compile(rf"\b(?:sæson|season)\s+{_TAL}\b")
_AFSNIT = re.compile(rf"\b(?:afsnit|episode|del)\s+{_TAL}\b")
_AFSNIT_FOER = re.compile(rf"\b{_TAL}\s+(?:afsnit|episode|del)\b")
_SAESON_FOER = re.compile(rf"\b{_TAL}\s+(?:sæson|season)\b")

STYRING = {
    "stop": {"stop", "stop det", "stop filmen", "stop serien", "stop afspilningen", "sluk",
             "sluk for det", "stop fjernsynet", "luk", "afslut"},
    "pause": {"pause", "hold pause", "sæt på pause", "pause filmen", "vent", "vent lidt"},
    "fortsæt": {"fortsæt", "spil videre", "fortsæt filmen", "fortsæt serien", "videre",
                "start igen", "afspil igen"},
}


def normaliser(tekst: str) -> str:
    """Små bogstaver, uden tegnsætning; æ, ø og å beholdes, andre accenter fjernes."""
    tekst = tekst.lower().replace("&", " og ")
    ud = []
    for tegn in tekst:
        if tegn in "æøå":
            ud.append(tegn)
            continue
        ud.extend(c for c in unicodedata.normalize("NFKD", tegn) if not unicodedata.combining(c))
    tekst = "".join(ud)
    tekst = re.sub(r"[^\w\s]", " ", tekst)
    return re.sub(r"\s+", " ", tekst).strip()


def _tal(ord_: str) -> int:
    return int(ord_) if ord_.isdigit() else TALORD[ord_]


@dataclass
class Kommando:
    handling: str  # "afspil", "stop", "pause", "fortsæt" eller "ingen"
    tekst: str = ""
    saeson: int | None = None
    afsnit: int | None = None
    verbum: bool = False  # sagde man "se", "vis", "afspil" osv.?


VERBER = {"se", "vise", "vis", "afspil", "afspille", "spil", "spille", "start", "starte",
          "sæt", "sætte", "tænd", "find", "finde"}


def kerne(tekst: str) -> str:
    """Teksten uden fyldord, fx til beskeder og til at tjekke rene titler."""
    return " ".join(o for o in tekst.split() if o not in FYLDORD)


def fortolk(saetning: str, vaekkeord: str = "") -> Kommando:
    tekst = normaliser(saetning)
    if vaekkeord:
        vaek = normaliser(vaekkeord)
        m = re.search(rf"\b{re.escape(vaek)}\b", tekst)
        if not m:
            return Kommando("ingen")
        tekst = tekst[m.end():].strip()

    for handling, saetninger in STYRING.items():
        if tekst in saetninger:
            return Kommando(handling)

    saeson = afsnit = None
    for monster, felt in ((_SAESON, "s"), (_SAESON_FOER, "s"), (_AFSNIT, "a"), (_AFSNIT_FOER, "a")):
        m = monster.search(tekst)
        if m:
            if felt == "s" and saeson is None:
                saeson = _tal(m.group(1))
            elif felt == "a" and afsnit is None:
                afsnit = _tal(m.group(1))
            tekst = (tekst[:m.start()] + " " + tekst[m.end():]).strip()
    tekst = re.sub(r"\s+", " ", tekst)

    if not tekst or all(o in FYLDORD for o in tekst.split()):
        return Kommando("ingen")
    verbum = any(o in VERBER for o in tekst.split())
    return Kommando("afspil", tekst, saeson, afsnit, verbum)


@dataclass
class Titel:
    noegle: str  # Plex ratingKey
    titel: str
    type: str  # "movie" eller "show"
    aar: int | None = None
    navne: list[str] = field(default_factory=list)  # normaliserede navne (titel + original)


@dataclass
class Fund:
    titel: Titel
    score: float


def find_titel(tekst: str, titler: list[Titel], taerskel: float = 72) -> Fund | None:
    """Prøver alle sammenhængende ordstykker i sætningen mod alle titler.

    Så virker både "jeg vil gerne se det forsømte forår" og "matador sæson to".
    """
    ord_ = tekst.split()
    stykker: list[str] = []
    for i in range(len(ord_)):
        for j in range(i + 1, len(ord_) + 1):
            del_ = ord_[i:j]
            if all(o in FYLDORD for o in del_):
                continue
            stykker.append(" ".join(del_))

    bedst: Fund | None = None
    bedst_laengde = 0
    for stykke in stykker:
        for t in titler:
            for navn in t.navne:
                score = fuzz.ratio(stykke, navn)
                # Korte stykker matcher for let; kræv næsten perfekt match.
                if len(stykke) <= 3 and score < 100:
                    continue
                laengde = len(stykke)
                if bedst is None or score > bedst.score or (
                    score == bedst.score and laengde > bedst_laengde
                ):
                    bedst = Fund(t, score)
                    bedst_laengde = laengde
    if bedst and bedst.score >= taerskel:
        return bedst
    return None


def sikker_nok(k: Kommando, fund: Fund | None) -> bool:
    """Uden et "se"/"vis" kan det være snak i stuen; så skal hele sætningen være titlen."""
    if fund is None:
        return False
    if k.verbum:
        return True
    sagt = kerne(k.tekst)
    return any(fuzz.ratio(sagt, kerne(n) or n) >= 85 for n in fund.titel.navne)

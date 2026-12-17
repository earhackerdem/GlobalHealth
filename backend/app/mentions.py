"""Whether a text names something the patient left out of a share.

Words are compared folded (lowercase, no accents) and whole: excluding "TOC"
does not touch "protocolo". Letters and digits are separate words, so
"sertralina100" names Sertralina. Mirrored in
frontend/src/components/Summary/mentions.ts for the preview: change both together.
"""

import re
import unicodedata
from collections.abc import Iterable


def fold(value: str) -> str:
    """Lowercase without accents, to compare names as a person would."""
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c)).strip()


def _words(value: str) -> str:
    """The words of ``value``, space separated and space padded, so a
    substring test is a whole-word test."""
    return " " + " ".join(re.findall(r"[^\W\d_]+|\d+", fold(value))) + " "


def mentions(value: str | None, terms: Iterable[str]) -> bool:
    """True if ``value`` contains any of ``terms`` as whole words."""
    if not value:
        return False
    words = _words(value)
    for term in terms:
        needle = _words(term)
        if needle.strip():
            if needle in words:
                return True
        # A name without letters or digits has no words: only itself matches.
        elif fold(term) and fold(term) == fold(value):
            return True
    return False


# How a catalog chronic condition gets named in free text: the label the app
# shows (frontend/src/locales/es-MX/profile.json, chronicCondition) and its
# obvious forms.
CHRONIC_CONDITION_NAMES: dict[str, tuple[str, ...]] = {
    "type2_diabetes": ("Diabetes tipo 2", "diabetes", "diabético", "diabética"),
    "hypertension": ("Hipertensión", "hipertenso", "hipertensa"),
    "asthma": ("Asma", "asmático", "asmática"),
    "hypothyroidism": ("Hipotiroidismo",),
    "high_cholesterol": ("Colesterol alto", "colesterol"),
    "copd": ("EPOC",),
    "arthritis": ("Artritis",),
    "epilepsy": ("Epilepsia", "epiléptico", "epiléptica"),
    "depression": ("Depresión", "depresivo", "depresiva"),
    "anxiety": ("Ansiedad",),
    "bipolar_disorder": ("Trastorno bipolar", "bipolar", "bipolaridad"),
    "substance_use": (
        "Consumo de alcohol u otras sustancias",
        "consumo de alcohol",
        "consumo de sustancias",
        "alcoholismo",
        "adicción",
        "adicciones",
        "drogas",
    ),
}

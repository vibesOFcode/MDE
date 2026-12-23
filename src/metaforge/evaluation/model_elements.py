"""Extraction des éléments d'un métamodèle Ecore pour la comparaison avec la référence.

Un métamodèle est réduit à quatre ensembles d'éléments normalisés :
  - classes      : nom de classe
  - attributs    : (classe, attribut)
  - references   : (classe source, classe cible)  -- le nom des références varie
                   beaucoup d'un LLM à l'autre, on compare donc les extrémités
  - heritages    : (sous-classe, super-classe)

Les noms sont normalisés (minuscules, sans accents, sans séparateurs) et un
fichier optionnel `synonyms.json` par domaine permet d'accepter des variantes,
par ex. {"classes": {"Membre": "Adherent"}, "attributs": {"mail": "email"}}.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from pyecore.ecore import EClass, EPackage
from pyecore.resources import URI, ResourceSet


def normalize(name: str | None) -> str:
    if not name:
        return ""
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", name.lower())


@dataclass
class Synonyms:
    classes: dict[str, str] = field(default_factory=dict)
    attributs: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path | None) -> "Synonyms":
        if path is None or not Path(path).exists():
            return cls()
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            classes={normalize(k): normalize(v) for k, v in data.get("classes", {}).items()},
            attributs={normalize(k): normalize(v) for k, v in data.get("attributs", {}).items()},
        )

    def cls(self, name: str | None) -> str:
        n = normalize(name)
        return self.classes.get(n, n)

    def attr(self, name: str | None) -> str:
        n = normalize(name)
        return self.attributs.get(n, n)


@dataclass
class ModelElements:
    classes: Counter = field(default_factory=Counter)
    attributs: Counter = field(default_factory=Counter)
    references: Counter = field(default_factory=Counter)
    heritages: Counter = field(default_factory=Counter)

    CATEGORIES = ("classes", "attributs", "references", "heritages")


def load_package(path: str | Path) -> EPackage:
    """Charge un fichier .ecore et renvoie son EPackage racine (lève une exception sinon)."""
    rs = ResourceSet()
    resource = rs.get_resource(URI(str(path)))
    if not resource.contents or not isinstance(resource.contents[0], EPackage):
        raise ValueError(f"{path} ne contient pas d'EPackage racine")
    return resource.contents[0]


def _all_classes(pkg: EPackage):
    for c in pkg.eClassifiers:
        if isinstance(c, EClass):
            yield c
    for sub in pkg.eSubpackages:
        yield from _all_classes(sub)


def extract(pkg: EPackage, synonyms: Synonyms | None = None) -> ModelElements:
    syn = synonyms or Synonyms()
    el = ModelElements()
    for c in _all_classes(pkg):
        cn = syn.cls(c.name)
        el.classes[cn] += 1
        for a in c.eAttributes:
            el.attributs[(cn, syn.attr(a.name))] += 1
        for r in c.eReferences:
            target = getattr(r.eType, "name", None)
            el.references[(cn, syn.cls(target))] += 1
        for s in c.eSuperTypes:
            el.heritages[(cn, syn.cls(getattr(s, "name", None)))] += 1
    return el


def extract_file(path: str | Path, synonyms: Synonyms | None = None) -> ModelElements:
    return extract(load_package(path), synonyms)

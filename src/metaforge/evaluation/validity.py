"""Vérification structurelle outillée (sans LLM) pour la métrique « taux de validité ».

NB : le validateur du système (metaforge.validation.structural, membre 1) doit à terme
être le même que celui-ci, pour que la validité mesurée soit celle vue par l'agent
Validateur. Si structural.py expose `validate(pkg) -> list[str]`, il est utilisé en
plus de ces vérifications.
"""
from __future__ import annotations

import re
from pathlib import Path

from pyecore.ecore import EClass, EEnum, EPackage

from .model_elements import load_package

IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _resolved(obj) -> bool:
    try:
        return obj is not None and bool(obj.name)
    except Exception:  # proxy pyecore non résolu
        return False


def check_package(pkg: EPackage) -> list[str]:
    errors: list[str] = []
    if not pkg.name:
        errors.append("EPackage sans nom")
    if not pkg.nsURI:
        errors.append("EPackage sans nsURI")

    seen: set[str] = set()
    for c in pkg.eClassifiers:
        if not c.name or not IDENT.match(c.name):
            errors.append(f"nom de classificateur invalide : {c.name!r}")
        elif c.name in seen:
            errors.append(f"classificateur dupliqué : {c.name}")
        seen.add(c.name or "")

        if isinstance(c, EEnum) and not c.eLiterals:
            errors.append(f"énumération sans littéral : {c.name}")
        if not isinstance(c, EClass):
            continue

        if not all(_resolved(s) for s in c.eSuperTypes):
            errors.append(f"{c.name} : super-type non résolu")
        else:
            try:
                if c in c.eAllSuperTypes():
                    errors.append(f"{c.name} : cycle d'héritage")
            except RecursionError:
                errors.append(f"{c.name} : cycle d'héritage")

        names: set[str] = set()
        for f in c.eStructuralFeatures:
            where = f"{c.name}.{f.name}"
            if not f.name or not IDENT.match(f.name):
                errors.append(f"{c.name} : nom de propriété invalide {f.name!r}")
            elif f.name in names:
                errors.append(f"{where} : propriété dupliquée")
            names.add(f.name or "")
            if not _resolved(f.eType):
                errors.append(f"{where} : type absent ou non résolu")
            if f.upperBound not in (-1, -2) and f.lowerBound > f.upperBound:
                errors.append(f"{where} : lowerBound > upperBound")
    return errors


def _external_validator():
    try:
        from metaforge.validation import structural
        return getattr(structural, "validate", None)
    except Exception:
        return None


def check_file(path: str | Path) -> list[str]:
    """Liste des erreurs ; liste vide = métamodèle valide."""
    try:
        pkg = load_package(path)
    except Exception as exc:
        return [f"chargement impossible : {exc}"]
    errors = check_package(pkg)
    external = _external_validator()
    if external is not None:
        errors += [e for e in map(str, external(pkg)) if e not in errors]
    return errors

"""Précision, rappel et F1 entre un métamodèle généré et le métamodèle de référence."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass

from .model_elements import ModelElements


@dataclass
class PRF:
    tp: int
    fp: int
    fn: int

    @property
    def _rien_a_comparer(self) -> bool:
        # corrigé vide ET copie vide (ex. un domaine sans héritage) : c'est parfait
        return self.tp == self.fp == self.fn == 0

    @property
    def precision(self) -> float:
        if self._rien_a_comparer:
            return 1.0
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        if self._rien_a_comparer:
            return 1.0
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    def to_dict(self) -> dict:
        return {**asdict(self), "precision": round(self.precision, 4),
                "recall": round(self.recall, 4), "f1": round(self.f1, 4)}


def prf(generated: Counter, reference: Counter) -> PRF:
    """Compare deux multi-ensembles (deux références entre les mêmes classes comptent deux fois)."""
    tp = sum((generated & reference).values())
    return PRF(tp=tp, fp=sum(generated.values()) - tp, fn=sum(reference.values()) - tp)


def compare(generated: ModelElements, reference: ModelElements) -> dict[str, PRF]:
    return {cat: prf(getattr(generated, cat), getattr(reference, cat))
            for cat in ModelElements.CATEGORIES}


def missing_and_extra(generated: ModelElements, reference: ModelElements) -> dict:
    """Détail des éléments manquants / en trop, utile pour l'analyse d'erreurs du rapport."""
    out = {}
    for cat in ModelElements.CATEGORIES:
        g, r = getattr(generated, cat), getattr(reference, cat)
        out[cat] = {"manquants": sorted(map(str, (r - g).elements())),
                    "en_trop": sorted(map(str, (g - r).elements()))}
    return out

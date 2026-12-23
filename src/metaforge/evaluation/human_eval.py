"""Évaluation humaine sur échelle de Likert (1 = très mauvais ... 5 = très bon).

  # 1. générer la grille à remplir (systèmes anonymisés pour une évaluation en aveugle)
  python -m metaforge.evaluation.human_eval template --evaluateurs A B C
  # -> results/human/grille.csv à remplir, results/human/cle_anonymisation.json à NE PAS montrer

  # 2. agréger les notes remplies
  python -m metaforge.evaluation.human_eval aggregate
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

from .runner import RESULTS

CRITERES = ["exactitude", "completude", "lisibilite", "pertinence_justifications"]


def make_template(evaluateurs: list[str], results: Path = RESULTS, seed: int = 0) -> Path:
    systems = sorted(p.name for p in results.iterdir()
                     if p.is_dir() and p.name != "human" and any(p.glob("*.ecore")))
    rng = random.Random(seed)
    codes = [f"S{i}" for i in range(1, len(systems) + 1)]
    rng.shuffle(codes)
    key = dict(zip(codes, systems))
    out = results / "human"
    out.mkdir(parents=True, exist_ok=True)
    (out / "cle_anonymisation.json").write_text(json.dumps(key, indent=2), encoding="utf-8")

    rows = []
    for code, system in key.items():
        for ecore in sorted((results / system).glob("*.ecore")):
            for ev in evaluateurs:
                rows.append({"evaluateur": ev, "code_systeme": code, "domaine": ecore.stem,
                             "fichier": f"{system}/{ecore.name}",
                             **{c: "" for c in CRITERES}, "commentaire": ""})
    rng.shuffle(rows)
    path = out / "grille.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["evaluateur"])
        w.writeheader()
        w.writerows(rows)
    return path


def aggregate(results: Path = RESULTS) -> dict:
    out = results / "human"
    key = json.loads((out / "cle_anonymisation.json").read_text(encoding="utf-8"))
    notes: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    with open(out / "grille.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            system = key[row["code_systeme"]]
            for c in CRITERES:
                if row[c].strip():
                    v = int(row[c])
                    if not 1 <= v <= 5:
                        raise ValueError(f"note hors échelle 1-5 : {row}")
                    notes[system][c].append(v)
    agg = {s: {c: {"moyenne": round(statistics.mean(v), 2),
                   "ecart_type": round(statistics.stdev(v), 2) if len(v) > 1 else 0.0,
                   "n": len(v)} for c, v in crit.items()} for s, crit in notes.items()}
    (out / "resultats_likert.json").write_text(json.dumps(agg, indent=2, ensure_ascii=False),
                                               encoding="utf-8")
    for s, crit in agg.items():
        print(s, {c: d["moyenne"] for c, d in crit.items()})
    return agg


def main(argv=None):
    p = argparse.ArgumentParser(prog="metaforge.evaluation.human_eval")
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("template")
    t.add_argument("--evaluateurs", nargs="+", required=True)
    sub.add_parser("aggregate")
    a = p.parse_args(argv)
    if a.cmd == "template":
        print("Grille :", make_template(a.evaluateurs))
    else:
        aggregate()


if __name__ == "__main__":
    main()

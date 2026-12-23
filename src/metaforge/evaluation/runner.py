"""Exécution de l'évaluation sur le corpus et production du tableau comparatif.

Commandes :
  # générer + évaluer (le LLM est fourni par une fabrique "module:fonction")
  python -m metaforge.evaluation.runner run --system zero_shot --llm mon_module:make_llm
  python -m metaforge.evaluation.runner run --system few_shot  --llm mon_module:make_llm
  python -m metaforge.evaluation.runner run --system complet   --factory metaforge.graph:make_system

  # ré-évaluer des .ecore déjà présents dans results/<systeme>/ (sans appel LLM)
  python -m metaforge.evaluation.runner score --system zero_shot

  # tableau comparatif de tous les systèmes -> results/summary.md et summary.csv
  python -m metaforge.evaluation.runner report
"""
from __future__ import annotations

import argparse
import csv
import importlib
import json
import statistics
import time
from dataclasses import asdict
from pathlib import Path

from .metrics import compare, missing_and_extra
from .model_elements import ModelElements, Synonyms, extract_file
from .systems import GenerationResult, System, few_shot, load_fewshot_examples, zero_shot
from .validity import check_file

ROOT = Path(__file__).resolve().parents[3]
CORPUS = ROOT / "corpus"
RESULTS = ROOT / "results"


def list_domains(corpus: Path = CORPUS) -> list[Path]:
    return sorted(d for d in (corpus / "domaines").iterdir()
                  if (d / "description.md").exists() and (d / "reference.ecore").exists())


def score_file(generated: Path, domain: Path) -> dict:
    """Validité + P/R/F1 d'un .ecore généré par rapport à la référence du domaine."""
    errors = check_file(generated)
    syn = Synonyms.load(domain / "synonyms.json")
    ref = extract_file(domain / "reference.ecore", syn)
    try:
        gen = extract_file(generated, syn)
    except Exception:
        gen = ModelElements()  # non chargeable : tout est manqué
    return {
        "valide": not errors,
        "erreurs": errors,
        "metriques": {k: v.to_dict() for k, v in compare(gen, ref).items()},
        "detail": missing_and_extra(gen, ref),
    }


def run_system(name: str, system: System, corpus: Path = CORPUS,
               results: Path = RESULTS) -> list[dict]:
    out = results / name
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for domain in list_domains(corpus):
        description = (domain / "description.md").read_text(encoding="utf-8")
        t0 = time.perf_counter()
        try:
            res = system(description)
        except Exception as exc:  # un échec de génération compte comme invalide
            res = GenerationResult(ecore_xml="", seconds=time.perf_counter() - t0)
            print(f"[{name}] {domain.name} : échec de génération ({exc})")
        if not res.seconds:
            res.seconds = time.perf_counter() - t0
        ecore = out / f"{domain.name}.ecore"
        ecore.write_text(res.ecore_xml, encoding="utf-8")
        cost = {k: v for k, v in asdict(res).items() if k != "ecore_xml"}
        row = {"systeme": name, "domaine": domain.name, "cout": cost,
               **score_file(ecore, domain)}
        (out / f"{domain.name}.json").write_text(
            json.dumps(row, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[{name}] {domain.name} : valide={row['valide']} "
              f"F1 classes={row['metriques']['classes']['f1']}")
        rows.append(row)
    return rows


def rescore(name: str, corpus: Path = CORPUS, results: Path = RESULTS) -> list[dict]:
    out = results / name
    rows = []
    for domain in list_domains(corpus):
        ecore = out / f"{domain.name}.ecore"
        if not ecore.exists():
            continue
        js = out / f"{domain.name}.json"
        cost = json.loads(js.read_text(encoding="utf-8")).get("cout", {}) if js.exists() else {}
        row = {"systeme": name, "domaine": domain.name, "cout": cost,
               **score_file(ecore, domain)}
        js.write_text(json.dumps(row, indent=2, ensure_ascii=False), encoding="utf-8")
        rows.append(row)
    return rows


def _mean(values) -> float:
    values = list(values)
    return round(statistics.mean(values), 4) if values else 0.0


def summarize(results: Path = RESULTS) -> list[dict]:
    summary = []
    for sysdir in sorted(p for p in results.iterdir() if p.is_dir()):
        rows = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(sysdir.glob("*.json"))]
        if not rows:
            continue
        line = {"systeme": sysdir.name, "domaines": len(rows),
                "taux_validite": _mean(1.0 if r["valide"] else 0.0 for r in rows)}
        for cat in ModelElements.CATEGORIES:
            for m in ("precision", "recall", "f1"):
                line[f"{cat}_{m}"] = _mean(r["metriques"][cat][m] for r in rows)
        line["tokens_entree_moy"] = _mean(r["cout"].get("input_tokens", 0) for r in rows)
        line["tokens_sortie_moy"] = _mean(r["cout"].get("output_tokens", 0) for r in rows)
        line["appels_llm_moy"] = _mean(r["cout"].get("llm_calls", 0) for r in rows)
        line["temps_moy_s"] = _mean(r["cout"].get("seconds", 0) for r in rows)
        summary.append(line)
    return summary


def write_report(results: Path = RESULTS) -> list[dict]:
    summary = summarize(results)
    if not summary:
        print("Aucun résultat dans", results)
        return summary
    with open(results / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)

    lines = ["# Résultats comparatifs", "",
             "| Système | Validité | F1 classes | F1 attributs | F1 références | F1 héritages "
             "| Tokens (entrée/sortie) | Appels LLM | Temps (s) |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s in summary:
        lines.append(
            f"| {s['systeme']} | {s['taux_validite']:.0%} | {s['classes_f1']:.2f} "
            f"| {s['attributs_f1']:.2f} | {s['references_f1']:.2f} | {s['heritages_f1']:.2f} "
            f"| {s['tokens_entree_moy']:.0f} / {s['tokens_sortie_moy']:.0f} "
            f"| {s['appels_llm_moy']:.1f} | {s['temps_moy_s']:.1f} |")
    lines += ["", "Moyennes sur les domaines du corpus. Détail par domaine : "
              "results/<système>/<domaine>.json."]
    (results / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return summary


def _load(ref: str):
    module, func = ref.split(":")
    return getattr(importlib.import_module(module), func)


def main(argv=None):
    p = argparse.ArgumentParser(prog="metaforge.evaluation.runner")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="générer puis évaluer")
    r.add_argument("--system", required=True, help="zero_shot, few_shot ou un nom libre")
    r.add_argument("--llm", help="fabrique du LLM 'module:fonction' (baselines)")
    r.add_argument("--factory", help="fabrique du système 'module:fonction' (système complet)")
    s = sub.add_parser("score", help="ré-évaluer des .ecore existants")
    s.add_argument("--system", required=True)
    sub.add_parser("report", help="tableau comparatif")
    for sp in (r, s, sub.choices["report"]):
        sp.add_argument("--corpus", type=Path, default=CORPUS)
        sp.add_argument("--results", type=Path, default=RESULTS)
    a = p.parse_args(argv)

    if a.cmd == "run":
        if a.factory:
            system = _load(a.factory)()
        elif a.llm and a.system in ("zero_shot", "few_shot"):
            llm = _load(a.llm)()
            system = zero_shot(llm) if a.system == "zero_shot" else \
                few_shot(llm, load_fewshot_examples(a.corpus / "fewshot"))
        else:
            p.error("--llm (pour zero_shot/few_shot) ou --factory est requis")
        run_system(a.system, system, a.corpus, a.results)
    elif a.cmd == "score":
        rescore(a.system, a.corpus, a.results)
    write_report(a.results)


if __name__ == "__main__":
    main()

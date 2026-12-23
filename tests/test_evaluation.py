import json
import shutil
from pathlib import Path

import pytest

from metaforge.evaluation import human_eval, runner
from metaforge.evaluation.metrics import compare
from metaforge.evaluation.model_elements import Synonyms, extract_file, normalize
from metaforge.evaluation.systems import (LLMResponse, extract_xml, few_shot,
                                          load_fewshot_examples, zero_shot)
from metaforge.evaluation.validity import check_file

CORPUS = Path(__file__).resolve().parents[1] / "corpus"
DOMAINS = runner.list_domains(CORPUS)
BIBLIO = CORPUS / "domaines" / "bibliotheque" / "reference.ecore"


def test_corpus_a_au_moins_6_domaines():
    assert len(DOMAINS) >= 6


@pytest.mark.parametrize("domain", DOMAINS, ids=lambda d: d.name)
def test_references_valides_et_non_vides(domain):
    assert check_file(domain / "reference.ecore") == []
    el = extract_file(domain / "reference.ecore")
    assert sum(el.classes.values()) >= 4 and sum(el.references.values()) >= 3
    assert len((domain / "description.md").read_text(encoding="utf-8")) > 300


def test_fewshot_hors_corpus():
    fewshot = {d.name for d in (CORPUS / "fewshot").iterdir()}
    assert fewshot and not fewshot & {d.name for d in DOMAINS}


def test_normalize():
    assert normalize("Adhérent") == normalize("adherent") == normalize("ADHERENT_")


def test_identique_donne_f1_parfait():
    el = extract_file(BIBLIO)
    assert all(r.f1 == 1.0 for r in compare(el, el).values())


def test_categorie_vide_des_deux_cotes_est_parfaite():
    from collections import Counter
    from metaforge.evaluation.metrics import prf
    m = prf(Counter(), Counter())
    assert (m.precision, m.recall, m.f1) == (1.0, 1.0, 1.0)
    assert prf(Counter(["a"]), Counter()).precision == 0.0   # invente sans raison
    assert prf(Counter(), Counter(["a"])).recall == 0.0      # oublie tout


def _modifie(tmp_path, *pairs):
    text = BIBLIO.read_text(encoding="utf-8")
    for old, new in zip(pairs[::2], pairs[1::2]):
        text = text.replace(old, new)
    p = tmp_path / "gen.ecore"
    p.write_text(text, encoding="utf-8")
    return p


def test_classe_renommee_compte_comme_erreur_puis_synonyme(tmp_path):
    gen = _modifie(tmp_path, 'name="Adherent"', 'name="Membre"', "#//Adherent", "#//Membre")
    ref = extract_file(BIBLIO)
    m = compare(extract_file(gen), ref)["classes"]
    assert (m.tp, m.fp, m.fn) == (7, 1, 1)
    syn = Synonyms.load(CORPUS / "domaines" / "bibliotheque" / "synonyms.json")
    assert compare(extract_file(gen, syn), extract_file(BIBLIO, syn))["classes"].f1 == 1.0


def test_validite_detecte_type_non_resolu(tmp_path):
    gen = _modifie(tmp_path, 'eType="#//Auteur"', 'eType="#//Inexistant"')
    errors = check_file(gen)
    assert errors and "Inexistant" in errors[0]


def test_validite_xml_casse(tmp_path):
    p = tmp_path / "gen.ecore"
    p.write_text("pas du xml", encoding="utf-8")
    assert check_file(p)


def test_extract_xml():
    xml = '<?xml version="1.0"?><ecore:EPackage/>'
    assert extract_xml(f"Voici :\n```xml\n{xml}\n```\nFin") == xml
    assert extract_xml(xml) == xml


class FakeLLM:
    """Renvoie la référence du domaine décrit : simule un LLM parfait."""

    def __init__(self):
        self.calls = []

    def __call__(self, prompt, system=None):
        self.calls.append(prompt)
        for d in DOMAINS:
            title = (d / "description.md").read_text(encoding="utf-8").splitlines()[0]
            if prompt.rfind(title) >= 0 and prompt.rfind(title) > prompt.rfind("### À toi") - 1:
                xml = (d / "reference.ecore").read_text(encoding="utf-8")
                return LLMResponse(f"```xml\n{xml}\n```", 100, 50)
        return LLMResponse("rien", 10, 1)


def test_few_shot_inclut_les_exemples():
    llm = FakeLLM()
    examples = load_fewshot_examples(CORPUS / "fewshot")
    few_shot(llm, examples)("Description test")
    assert all(desc in llm.calls[0] for desc, _ in examples)


def test_bout_en_bout(tmp_path):
    results = tmp_path / "results"
    rows = runner.run_system("zero_shot", zero_shot(FakeLLM()), CORPUS, results)
    assert len(rows) == len(DOMAINS) and all(r["valide"] for r in rows)
    summary = runner.write_report(results)
    assert summary[0]["taux_validite"] == 1.0 and summary[0]["classes_f1"] == 1.0
    assert summary[0]["tokens_entree_moy"] == 100
    assert (results / "summary.md").exists()

    # ré-évaluation après modification manuelle d'un fichier
    (results / "zero_shot" / "hopital.ecore").write_text("cassé", encoding="utf-8")
    runner.rescore("zero_shot", CORPUS, results)
    js = json.loads((results / "zero_shot" / "hopital.json").read_text(encoding="utf-8"))
    assert not js["valide"] and js["metriques"]["classes"]["recall"] == 0.0

    # évaluation humaine
    grille = human_eval.make_template(["A", "B"], results)
    lines = grille.read_text(encoding="utf-8").splitlines()
    filled = [lines[0]] + [l.replace(",,,,,", ",4,5,3,4,") for l in lines[1:]]
    grille.write_text("\n".join(filled) + "\n", encoding="utf-8")
    agg = human_eval.aggregate(results)
    assert agg["zero_shot"]["completude"]["moyenne"] == 5

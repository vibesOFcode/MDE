# Corpus d'évaluation

## Structure

```
corpus/
  domaines/<domaine>/
    description.md     entrée du système (texte du domaine)
    reference.ecore    métamodèle de référence (vérité terrain), écrit à la main
    synonyms.json      (optionnel) variantes de noms acceptées
  fewshot/<exemple>/   exemples pour la baseline few-shot, HORS corpus d'évaluation
```

| Domaine | Type | Classes | Points de modélisation testés |
|---|---|---|---|
| bibliotheque | métier | 8 | héritage (Document → Livre/Revue), enum, classe d'association (Emprunt) |
| hopital | métier | 9 | classe abstraite Personnel, référence optionnelle (chef) |
| ecommerce | métier | 7 | composition récursive (sous-catégories), 2 enums, lignes de commande |
| universite | métier | 9 | super-classe Personne, inscriptions et notes |
| machine_etats | technique | 8 | DSL, composite récursif, deux références vers la même classe |
| pipeline_cicd | technique | 7 | auto-référence (dépendances), attribut multivalué, 2 enums |

## Métriques (src/metaforge/evaluation)

- **Validité** : chargement PyEcore et vérifications structurelles outillées (noms, doublons,
  types résolus, cycles d'héritage, multiplicités).
- **Précision / rappel / F1** sur les classes (nom), les attributs (classe, nom),
  les références (classe source, classe cible) et les héritages (sous-classe, super-classe).
  Les noms sont normalisés (casse, accents, `_`), et `synonyms.json` accepte des variantes.
- **Coût** : tokens d'entrée et de sortie, nombre d'appels LLM, temps.
- **Likert** : grille anonymisée à remplir par les évaluateurs (`human_eval.py`).

## Commandes

```bash
python -m metaforge.evaluation.runner run --system zero_shot --llm module:make_llm
python -m metaforge.evaluation.runner run --system few_shot  --llm module:make_llm
python -m metaforge.evaluation.runner run --system complet   --factory module:make_system
python -m metaforge.evaluation.runner report          # -> results/summary.md
python -m metaforge.evaluation.human_eval template --evaluateurs A B C
python -m metaforge.evaluation.human_eval aggregate
```

`make_llm()` renvoie une fonction `(prompt, system=None) -> LLMResponse`, et `make_system()`
renvoie une fonction `description -> GenerationResult` (voir `evaluation/systems.py`).

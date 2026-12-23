"""Interfaces communes : un LLM et un « système » de génération à évaluer.

Le fournisseur de LLM n'est pas encore choisi par le groupe : toute fonction qui
respecte `LLM` convient (Claude, OpenAI, Ollama...). Le système complet (graphe
LangGraph) devra simplement exposer une fonction `description -> GenerationResult`.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol


@dataclass
class LLMResponse:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


class LLM(Protocol):
    def __call__(self, prompt: str, system: str | None = None) -> LLMResponse: ...


@dataclass
class GenerationResult:
    ecore_xml: str
    input_tokens: int = 0
    output_tokens: int = 0
    llm_calls: int = 0
    seconds: float = 0.0


System = Callable[[str], GenerationResult]

SYSTEM_PROMPT = (
    "Tu es un expert en Ingénierie Dirigée par les Modèles (EMF/Ecore). "
    "À partir de la description d'un domaine, tu produis un métamodèle Ecore "
    "complet au format XMI (.ecore). Règles : un seul EPackage avec name, nsURI "
    "et nsPrefix ; noms de classes en CamelCase et noms de propriétés en camelCase, "
    "en français sans accents ; types de données Ecore standard (EString, EInt, "
    "EDouble, EBoolean, EDate) ; EEnum pour les valeurs énumérées ; références de "
    "containment pour la composition. Réponds uniquement avec le XML dans un bloc ```xml."
)

_XML_BLOCK = re.compile(r"```(?:xml|ecore)?\s*(.*?)```", re.DOTALL)


def extract_xml(text: str) -> str:
    """Récupère le XML d'une réponse LLM (bloc ``` ou texte brut)."""
    m = _XML_BLOCK.search(text)
    xml = m.group(1) if m else text
    start = xml.find("<?xml")
    if start < 0:
        start = xml.find("<ecore:EPackage")
    return xml[start:].strip() if start >= 0 else xml.strip()


def zero_shot(llm: LLM) -> System:
    def run(description: str) -> GenerationResult:
        t0 = time.perf_counter()
        r = llm(f"Description du domaine :\n\n{description}\n\nProduis le métamodèle Ecore.",
                system=SYSTEM_PROMPT)
        return GenerationResult(extract_xml(r.text), r.input_tokens, r.output_tokens, 1,
                                time.perf_counter() - t0)
    return run


def load_fewshot_examples(fewshot_dir: str | Path) -> list[tuple[str, str]]:
    examples = []
    for d in sorted(Path(fewshot_dir).iterdir()):
        if (d / "description.md").exists() and (d / "reference.ecore").exists():
            examples.append(((d / "description.md").read_text(encoding="utf-8"),
                             (d / "reference.ecore").read_text(encoding="utf-8")))
    return examples


def few_shot(llm: LLM, examples: list[tuple[str, str]]) -> System:
    shots = "\n\n".join(
        f"### Exemple {i}\nDescription :\n{desc}\nMétamodèle :\n```xml\n{xml}\n```"
        for i, (desc, xml) in enumerate(examples, 1))

    def run(description: str) -> GenerationResult:
        t0 = time.perf_counter()
        prompt = (f"{shots}\n\n### À toi\nDescription :\n{description}\n"
                  "Produis le métamodèle Ecore.")
        r = llm(prompt, system=SYSTEM_PROMPT)
        return GenerationResult(extract_xml(r.text), r.input_tokens, r.output_tokens, 1,
                                time.perf_counter() - t0)
    return run

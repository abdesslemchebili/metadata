"""
extractor.py — Chaîne LangChain (LCEL) pour l'extraction de métadonnées.

Architecture LCEL (LangChain Expression Language) :
    prompt | llm | parser

Chaque composant est une « runnable » composable avec l'opérateur pipe (|).
"""

import os
from typing import Tuple

from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import ValidationError

from models import DocumentMetadata

# Groq expose une API compatible OpenAI — une seule URL à changer.
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
GROQ_DEFAULT_MODEL = "llama-3.3-70b-versatile"


def _get_llm_settings() -> dict:
    """
    Lit la configuration LLM depuis .env.

    Groq (recommandé) : GROQ_API_KEY + OPENAI_API_BASE (défaut Groq)
    OpenAI / Ollama   : OPENAI_API_KEY + OPENAI_API_BASE optionnel
    """
    api_key = os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY")
    return {
        "model": os.getenv("OPENAI_MODEL", GROQ_DEFAULT_MODEL),
        "api_key": api_key or "not-needed",
        "base_url": os.getenv("OPENAI_API_BASE", GROQ_BASE_URL),
        "temperature": 0,
    }


def _build_extraction_chain():
    """
    Construit et retourne la chaîne LCEL complète.

    Composants :
    1. PromptTemplate  — formate les instructions pour le LLM
    2. ChatOpenAI      — appelle le modèle compatible OpenAI
    3. JsonOutputParser — parse la réponse en dictionnaire Python
    """

    # -------------------------------------------------------------------------
    # JsonOutputParser
    # -------------------------------------------------------------------------
    # Le parser connaît le schéma Pydantic et :
    #   • injecte les instructions de format JSON dans le prompt
    #   • convertit la réponse textuelle du LLM en dict Python
    # Sans parser, il faudrait parser manuellement le JSON (fragile).
    parser = JsonOutputParser(pydantic_object=DocumentMetadata)

    # -------------------------------------------------------------------------
    # PromptTemplate
    # -------------------------------------------------------------------------
    # Un PromptTemplate est un modèle de texte avec des variables {nom}.
    # Ici, {document_text} sera remplacé par le contenu du fichier uploadé,
    # et {format_instructions} par le schéma JSON attendu (fourni par le parser).
    prompt = PromptTemplate(
        template=(
            "Tu es un assistant expert en analyse documentaire.\n"
            "Extrais les métadonnées du document suivant.\n\n"
            "Règles :\n"
            "- title : titre principal du document\n"
            "- author : auteur ou organisation (utilise 'Inconnu' si absent)\n"
            "- publication_date : format YYYY-MM-DD (utilise '1970-01-01' si absente)\n"
            "- keywords : liste de 3 à 8 mots-clés pertinents\n"
            "- document_type : type (article, rapport, mémo, lettre, manuel, etc.)\n\n"
            "Document :\n"
            "---\n"
            "{document_text}\n"
            "---\n\n"
            "{format_instructions}\n"
            "Réponds UNIQUEMENT avec le JSON, sans texte avant ou après."
        ),
        input_variables=["document_text"],
        partial_variables={"format_instructions": parser.get_format_instructions()},
    )

    # -------------------------------------------------------------------------
    # ChatOpenAI
    # -------------------------------------------------------------------------
    # Interface vers un modèle compatible OpenAI.
    # Avec Groq : base_url = https://api.groq.com/openai/v1 + clé Groq (gsk_…)
    # ChatOpenAI fonctionne tel quel — seuls l'URL et la clé changent.
    llm_settings = _get_llm_settings()
    llm = ChatOpenAI(
        model=llm_settings["model"],
        temperature=llm_settings["temperature"],
        api_key=llm_settings["api_key"],
        base_url=llm_settings["base_url"],
    )

    # -------------------------------------------------------------------------
    # Chaîne LCEL — opérateur pipe (|)
    # -------------------------------------------------------------------------
    # document_text → prompt → llm → parser → dict Python
    # Chaque étape passe sa sortie à la suivante automatiquement.
    chain = prompt | llm | parser

    return chain


# Instance réutilisable (évite de reconstruire la chaîne à chaque requête)
_extraction_chain = None


def get_extraction_chain():
    """Retourne la chaîne LCEL (lazy singleton)."""
    global _extraction_chain
    if _extraction_chain is None:
        _extraction_chain = _build_extraction_chain()
    return _extraction_chain


def extract_metadata(document_text: str) -> Tuple[dict | None, list[str]]:
    """
    Exécute la chaîne d'extraction et valide le résultat avec Pydantic.

    Returns:
        (metadata_dict, errors) — dict validé ou None + liste d'erreurs
    """
    errors: list[str] = []

    if not document_text or not document_text.strip():
        return None, ["Le document est vide ou illisible."]

    try:
        # Invocation LCEL : la clé correspond à input_variables du PromptTemplate
        raw_result = get_extraction_chain().invoke({"document_text": document_text})
    except Exception as exc:
        return None, [f"Erreur LangChain / LLM : {exc}"]

    # -------------------------------------------------------------------------
    # Validation Pydantic
    # -------------------------------------------------------------------------
    # Même si JsonOutputParser produit un dict, Pydantic vérifie :
    #   • les types (str, list, etc.)
    #   • nos règles métier (date YYYY-MM-DD, champs non vides)
    # C'est la « double barrière » : format JSON + sémantique métier.
    try:
        validated = DocumentMetadata.model_validate(raw_result)
        return validated.model_dump(), []
    except ValidationError as exc:
        for err in exc.errors():
            field = " → ".join(str(loc) for loc in err["loc"])
            errors.append(f"{field} : {err['msg']}")
        # Retourne quand même le JSON brut pour affichage pédagogique
        return raw_result, errors

"""
models.py — Schéma Pydantic pour les métadonnées extraites.

Pourquoi des données structurées ?
----------------------------------
Les LLM produisent du texte libre, difficile à exploiter par des programmes.
En imposant un schéma (title, author, etc.), on obtient des objets JSON
prévisibles, validables et réutilisables (base de données, recherche, API).
"""

import re
from typing import List

from pydantic import BaseModel, Field, field_validator


# Format ISO 8601 pour les dates : YYYY-MM-DD (ex. 2024-03-15)
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class DocumentMetadata(BaseModel):
    """
    Modèle Pydantic représentant les métadonnées d'un document.

    Pydantic valide automatiquement les types et exécute nos règles métier
    avant que les données ne soient utilisées ou sauvegardées.
    """

    title: str = Field(
        ...,
        description="Titre principal du document",
        min_length=1,
    )
    author: str = Field(
        ...,
        description="Auteur ou organisation responsable",
        min_length=1,
    )
    publication_date: str = Field(
        ...,
        description="Date de publication au format YYYY-MM-DD",
    )
    keywords: List[str] = Field(
        default_factory=list,
        description="Mots-clés thématiques du document",
    )
    document_type: str = Field(
        ...,
        description="Type de document (article, rapport, mémo, etc.)",
    )

    @field_validator("title", "author")
    @classmethod
    def strip_and_check_not_empty(cls, value: str) -> str:
        """
        Validation Pydantic : supprime les espaces et refuse les chaînes vides.

        Sans cette étape, un LLM pourrait renvoyer "   " comme titre valide.
        """
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Ce champ ne peut pas être vide.")
        return cleaned

    @field_validator("publication_date")
    @classmethod
    def validate_date_format(cls, value: str) -> str:
        """
        Validation Pydantic : la date doit respecter le format YYYY-MM-DD.

        Les données structurées restent inutilisables si les formats varient
        (ex. "15/03/2024" vs "2024-03-15"). Une règle stricte garantit
        l'interopérabilité avec d'autres systèmes.
        """
        cleaned = value.strip()
        if not DATE_PATTERN.match(cleaned):
            raise ValueError(
                "La date doit être au format YYYY-MM-DD (ex. 2024-03-15)."
            )
        return cleaned

    @field_validator("keywords", mode="before")
    @classmethod
    def normalize_keywords(cls, value) -> List[str]:
        """Nettoie la liste de mots-clés (supprime les entrées vides)."""
        if value is None:
            return []
        if isinstance(value, str):
            # Le LLM peut parfois renvoyer une chaîne au lieu d'une liste
            value = [k.strip() for k in value.split(",")]
        return [k.strip() for k in value if k and str(k).strip()]

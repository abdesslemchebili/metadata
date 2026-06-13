# Document Metadata Extractor

Atelier éducatif : transformer des documents non structurés en métadonnées JSON validées avec **LangChain**, **JsonOutputParser** et **Pydantic**.

---

## Objectif de l'atelier

Apprendre à :

1. Construire une **chaîne LCEL** (LangChain Expression Language) avec l'opérateur `|`
2. Guider un LLM pour produire du **JSON structuré** via `PromptTemplate` et `JsonOutputParser`
3. **Valider** les sorties du modèle avec des modèles **Pydantic** et des règles métier
4. Exposer le tout via une **interface web Flask** simple et pédagogique

> **Pourquoi des données structurées ?**  
> Le texte libre d'un LLM est difficile à indexer, filtrer ou intégrer dans une base de données. Un schéma JSON fixe (titre, auteur, date…) rend les métadonnées **prévisibles**, **validables** et **réutilisables** par d'autres programmes.

---

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────────────────────┐
│   Browser   │────▶│   app.py     │────▶│  extractor.py (chaîne LCEL)     │
│  (HTML/CSS) │◀────│   (Flask)    │◀────│  PromptTemplate | LLM | Parser  │
└─────────────┘     └──────────────┘     └─────────────────────────────────┘
                            │                          │
                            ▼                          ▼
                     uploads/                    models.py (Pydantic)
                     output/                     validation métier
```

### Structure du projet

```
project/
├── app.py              # Routes Flask, upload, téléchargement JSON
├── extractor.py        # Chaîne LangChain (LCEL)
├── models.py           # Modèle Pydantic + validateurs
├── templates/
│   └── index.html      # Interface utilisateur
├── static/
│   └── css/
│       └── style.css   # Styles modernes
├── uploads/            # Fichiers téléversés (temporaires)
├── output/             # JSON générés après extraction réussie
├── requirements.txt
├── .env.example        # Variables d'environnement
└── README.md
```

---

## Flux de données

```
1. Upload (.txt ou .pdf)
        │
        ▼
2. Lecture du texte (UTF-8 ou pypdf)
        │
        ▼
3. PromptTemplate — injecte le texte + instructions JSON
        │
        ▼
4. ChatOpenAI — le LLM analyse et répond en JSON
        │
        ▼
5. JsonOutputParser — convertit la réponse en dict Python
        │
        ▼
6. Pydantic (DocumentMetadata) — valide types et règles métier
        │
        ├── ✅ Succès → sauvegarde dans output/ + téléchargement
        └── ❌ Échec  → affichage des erreurs + JSON brut (pédagogique)
```

---

## Composants LangChain

| Composant | Rôle |
|-----------|------|
| **PromptTemplate** | Modèle de prompt avec variables `{document_text}`. Centralise les instructions d'extraction. |
| **ChatOpenAI** | Client vers un modèle compatible OpenAI (OpenAI, Ollama, LM Studio…). |
| **JsonOutputParser** | Parse la réponse LLM en dict ; injecte le schéma JSON dans le prompt. |
| **Chaîne LCEL `\|`** | `prompt \| llm \| parser` — composition déclarative, chaque étape passe sa sortie à la suivante. |

---

## Validation Pydantic

Le modèle `DocumentMetadata` (`models.py`) impose :

| Champ | Type | Règle |
|-------|------|-------|
| `title` | `str` | Non vide (après trim) |
| `author` | `str` | Non vide (après trim) |
| `publication_date` | `str` | Format `YYYY-MM-DD` |
| `keywords` | `list[str]` | Liste nettoyée (entrées vides supprimées) |
| `document_type` | `str` | Obligatoire |

**Double barrière** : le LLM peut produire du JSON mal formé ou sémantiquement incorrect. `JsonOutputParser` gère le format ; **Pydantic** garantit la qualité des données avant sauvegarde.

---

## Installation et exécution locale

### Prérequis

- Python 3.10+
- Une clé API **Groq** (recommandé), OpenAI **ou** un serveur local (Ollama)

### Étapes

```bash
# 1. Cloner ou se placer dans le dossier du projet
cd metadata

# 2. Créer un environnement virtuel (recommandé)
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Configurer les variables d'environnement
copy .env.example .env   # Windows
# cp .env.example .env   # macOS / Linux
# Puis éditez .env avec votre clé API

# 5. Lancer l'application
python app.py
```

Ouvrez **http://localhost:5000** dans votre navigateur.

### Configuration avec Groq (recommandé)

Groq expose une **API compatible OpenAI** — le projet fonctionne sans modifier le code LangChain.

1. Créez une clé sur [console.groq.com/keys](https://console.groq.com/keys)
2. Collez-la dans `.env` :

```env
GROQ_API_KEY=gsk-votre-cle-ici
OPENAI_API_BASE=https://api.groq.com/openai/v1
OPENAI_MODEL=llama-3.3-70b-versatile
```

Modèles Groq utiles :

| Modèle | Usage |
|--------|-------|
| `llama-3.3-70b-versatile` | Extraction JSON précise (défaut) |
| `llama-3.1-8b-instant` | Plus rapide, bon pour les tests |

### Configuration avec Ollama (local, sans clé API)

```env
OPENAI_API_KEY=not-needed
OPENAI_API_BASE=http://localhost:11434/v1
OPENAI_MODEL=llama3.2
```

Assurez-vous qu'Ollama tourne : `ollama serve`

---

## Utilisation

1. Téléversez un fichier **`.txt`** ou **`.pdf`**
2. Cliquez sur **« Extraire les métadonnées »**
3. Consultez le texte extrait, le JSON produit et d'éventuelles erreurs Pydantic
4. Si la validation réussit, **téléchargez** le fichier JSON depuis `output/`

Un fichier d'exemple est fourni : `samples/example_document.txt`

---

## Métadonnées extraites

```json
{
  "title": "Titre du document",
  "author": "Nom de l'auteur",
  "publication_date": "2024-03-15",
  "keywords": ["mot-clé1", "mot-clé2"],
  "document_type": "rapport"
}
```

---

## Dépannage

| Problème | Solution |
|----------|----------|
| `Erreur LangChain / LLM` | Vérifiez `GROQ_API_KEY` (ou `OPENAI_API_KEY`) et `OPENAI_API_BASE` dans `.env` |
| `401 AuthenticationError` | Clé Groq invalide — regénérez-la sur console.groq.com |
| `404 model not found` | Utilisez un modèle Groq valide (`llama-3.3-70b-versatile`, etc.) |
| PDF sans texte | Le PDF est peut-être scanné (image) ; seuls les PDF textuels sont supportés |
| Erreurs de date | Le LLM doit renvoyer `YYYY-MM-DD` ; relancez ou ajustez le prompt |
| Port 5000 occupé | Modifiez le port dans `app.py` : `app.run(port=5001)` |

---

## Licence

Projet éducatif — libre d'utilisation pour les ateliers et formations.

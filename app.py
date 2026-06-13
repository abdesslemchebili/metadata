"""
app.py — Application Flask « Document Metadata Extractor ».

Point d'entrée web : upload de documents, extraction LangChain,
validation Pydantic, sauvegarde et téléchargement JSON.
"""

import json
import os
import uuid
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from werkzeug.utils import secure_filename

from extractor import extract_metadata

# Charge les variables depuis .env (OPENAI_API_KEY, etc.)
load_dotenv()

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_FOLDER = BASE_DIR / "uploads"
OUTPUT_FOLDER = BASE_DIR / "output"
ALLOWED_EXTENSIONS = {"txt", "pdf"}

app = Flask(__name__)
# Flask exige une secret_key pour les messages flash (stockés en session).
# Fixe ici pour l'atelier — pas besoin de .env pour ça.
app.secret_key = "atelier-langchain"
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 Mo max

# Création des dossiers au démarrage
UPLOAD_FOLDER.mkdir(exist_ok=True)
OUTPUT_FOLDER.mkdir(exist_ok=True)


def allowed_file(filename: str) -> bool:
    """Vérifie que l'extension du fichier est autorisée."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def read_document(file_path: Path) -> str:
    """
    Lit le contenu textuel d'un fichier TXT ou PDF.

    TXT : lecture directe UTF-8.
    PDF : extraction via pypdf (bonus demandé dans le cahier des charges).
    """
    suffix = file_path.suffix.lower()

    if suffix == ".txt":
        return file_path.read_text(encoding="utf-8", errors="replace")

    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError(
                "Support PDF indisponible. Installez pypdf : pip install pypdf"
            ) from exc

        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages).strip()
        if not text:
            raise ValueError("Le PDF ne contient pas de texte extractible.")
        return text

    raise ValueError(f"Format non supporté : {suffix}")


def save_extraction(metadata: dict) -> str:
    """
    Sauvegarde les métadonnées validées dans output/ et retourne le nom du fichier.
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"metadata_{timestamp}_{uuid.uuid4().hex[:8]}.json"
    output_path = OUTPUT_FOLDER / filename

    payload = {
        "extracted_at": datetime.now().isoformat(),
        "metadata": metadata,
    }
    output_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return filename


@app.route("/", methods=["GET"])
def index():
    """Affiche la page principale avec le formulaire d'upload."""
    return render_template("index.html")


@app.route("/extract", methods=["POST"])
def extract():
    """
    Reçoit le fichier, lit le texte, lance la chaîne LangChain,
    valide avec Pydantic et affiche les résultats.
    """
    if "document" not in request.files:
        flash("Aucun fichier sélectionné.", "error")
        return redirect(url_for("index"))

    file = request.files["document"]

    if file.filename == "":
        flash("Aucun fichier sélectionné.", "error")
        return redirect(url_for("index"))

    if not allowed_file(file.filename):
        flash("Format non supporté. Utilisez .txt ou .pdf", "error")
        return redirect(url_for("index"))

    # Sauvegarde temporaire du fichier uploadé
    safe_name = secure_filename(file.filename)
    upload_path = UPLOAD_FOLDER / f"{uuid.uuid4().hex}_{safe_name}"
    file.save(upload_path)

    try:
        document_text = read_document(upload_path)
    except Exception as exc:
        flash(f"Erreur de lecture : {exc}", "error")
        upload_path.unlink(missing_ok=True)
        return redirect(url_for("index"))

    # Extraction LangChain + validation Pydantic
    metadata, validation_errors = extract_metadata(document_text)

    saved_filename = None
    if metadata and not validation_errors:
        saved_filename = save_extraction(metadata)

    return render_template(
        "index.html",
        document_text=document_text,
        metadata=metadata,
        validation_errors=validation_errors,
        saved_filename=saved_filename,
        raw_json=json.dumps(metadata, indent=2, ensure_ascii=False) if metadata else None,
    )


@app.route("/download/<filename>", methods=["GET"])
def download(filename: str):
    """Permet de télécharger un fichier JSON généré."""
    safe_name = secure_filename(filename)
    file_path = OUTPUT_FOLDER / safe_name

    if not file_path.exists():
        flash("Fichier introuvable.", "error")
        return redirect(url_for("index"))

    return send_file(
        file_path,
        as_attachment=True,
        download_name=safe_name,
        mimetype="application/json",
    )


if __name__ == "__main__":
    # Mode debug pour l'atelier ; désactiver en production
    app.run(debug=True, host="0.0.0.0", port=5000)

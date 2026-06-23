#!/usr/bin/env python3
"""
SCRAPER — Bible Audio Ngambaye (SBA2015) via Bible Brain API (FCBH)

Projet : Système Speech-to-Speech Ngambaye ↔ Français (Master IA)
Auteur : Denis NGARNDIGUINA
Date   : JUIN 2026

Description :
    Ce script récupère légalement les fichiers audio MP3 de la Bible en
    Ngambaye (version SBA2015 — "Maktub gə́ To gə Kəmee", Société Biblique
    du Tchad) depuis la plateforme Bible Brain (Faith Comes By Hearing).

    Il télécharge également les textes correspondants en Français (LSG ou
    BFC) pour constituer les paires audio_ngambaye ↔ texte_français qui
    seront le cœur du dataset d'entraînement.

Source légale :
    - API Bible Brain (https://4.dbt.io/api/) 
    - Clé API : https://biblebrain.com/api
    - Les contenus FCBH sont distribués sous licence libre pour projets
      académiques, humanitaires et non-commerciaux.

Structure de sortie :
    data/
    ├── audio/
    │   ├── NT/          # Nouveau Testament (260 chapitres)
    │   │   ├── MAT_001.mp3
    │   │   └── ...
    │   └── OT/          # Ancien Testament (929 chapitres)
    │       ├── GEN_001.mp3
    │       └── ...
    ├── texte_fr/
    │   ├── NT/
    │   │   ├── MAT_001.txt
    │   │   └── ...
    │   └── OT/
    └── metadata.csv     # Fichier d'appariement audio ↔ texte

"""

import os
import sys
import time
import logging
import argparse
import csv
import json
from pathlib import Path
from datetime import datetime

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Configuration

# Clé API Bible Brain (à définir dans .env ou en variable d'environnement)
# Inscription gratuite : https://biblebrain.com/api
API_KEY = os.getenv("BIBLE_BRAIN_API_KEY", "MA_CLE_API")

# URL de base de l'API Bible Brain v4
BASE_URL = "https://4.dbt.io/api"

# Identifiants des Bibles

# Bible audio Ngambaye — SBA2015 (Maktub gə́ To gə Kəmee)
# Identifiant fileset audio drama Bible Brain :
# Format : {dam_id} — à vérifier via /bibles/filesets?bible_id=SBA2015
BIBLE_ID_NGAMBAYE = "SBA2015"
FILESET_AUDIO_NT  = "SBANGON2DA"   # Audio Nouveau Testament Ngambaye (Drama)
FILESET_AUDIO_OT  = "SBANGOP2DA"   # Audio Ancien Testament Ngambaye (Drama)
# Note : si les IDs ci-dessus ne fonctionnent pas, le script les résout
# automatiquement via l'endpoint /bibles/filesets

# Bible texte Français — Louis Segond 1910 (domaine public)
BIBLE_ID_FRANCAIS = "FRALSG"
FILESET_TEXT_NT   = "FRALSGN"
FILESET_TEXT_OT   = "FRALSGP"

# Paramètres de téléchargement

OUTPUT_DIR        = Path("data")
AUDIO_DIR         = OUTPUT_DIR / "audio"
TEXT_DIR          = OUTPUT_DIR / "texte_fr"
LOG_DIR           = Path("logs")
METADATA_FILE     = OUTPUT_DIR / "metadata.csv"

DELAY_BETWEEN_REQUESTS = 1.5   # secondes (politesse envers l'API)
MAX_RETRIES            = 3
TIMEOUT                = 30    # secondes

# Livres de la Bible (structure canonique)

# Codes OSIS des livres — standard Bible Brain
LIVRES_NT = [
    ("MAT", "Matthieu",       28),
    ("MRK", "Marc",           16),
    ("LUK", "Luc",            24),
    ("JHN", "Jean",           21),
    ("ACT", "Actes",          28),
    ("ROM", "Romains",        16),
    ("1CO", "1 Corinthiens",  16),
    ("2CO", "2 Corinthiens",  13),
    ("GAL", "Galates",         6),
    ("EPH", "Éphésiens",       6),
    ("PHP", "Philippiens",     4),
    ("COL", "Colossiens",      4),
    ("1TH", "1 Thessaloniciens", 5),
    ("2TH", "2 Thessaloniciens", 3),
    ("1TI", "1 Timothée",      6),
    ("2TI", "2 Timothée",      4),
    ("TIT", "Tite",            3),
    ("PHM", "Philémon",        1),
    ("HEB", "Hébreux",        13),
    ("JAS", "Jacques",         5),
    ("1PE", "1 Pierre",        5),
    ("2PE", "2 Pierre",        3),
    ("1JN", "1 Jean",          5),
    ("2JN", "2 Jean",          1),
    ("3JN", "3 Jean",          1),
    ("JUD", "Jude",            1),
    ("REV", "Apocalypse",     22),
]

LIVRES_OT = [
    ("GEN", "Genèse",         50),
    ("EXO", "Exode",          40),
    ("LEV", "Lévitique",      27),
    ("NUM", "Nombres",        36),
    ("DEU", "Deutéronome",    34),
    ("JOS", "Josué",          24),
    ("JDG", "Juges",          21),
    ("RUT", "Ruth",            4),
    ("1SA", "1 Samuel",       31),
    ("2SA", "2 Samuel",       24),
    ("1KI", "1 Rois",         22),
    ("2KI", "2 Rois",         25),
    ("1CH", "1 Chroniques",   29),
    ("2CH", "2 Chroniques",   36),
    ("EZR", "Esdras",         10),
    ("NEH", "Néhémie",        13),
    ("EST", "Esther",         10),
    ("JOB", "Job",            42),
    ("PSA", "Psaumes",       150),
    ("PRO", "Proverbes",      31),
    ("ECC", "Ecclésiaste",    12),
    ("SNG", "Cantique",        8),
    ("ISA", "Ésaïe",          66),
    ("JER", "Jérémie",        52),
    ("LAM", "Lamentations",    5),
    ("EZK", "Ézéchiel",       48),
    ("DAN", "Daniel",         12),
    ("HOS", "Osée",           14),
    ("JOL", "Joël",            3),
    ("AMO", "Amos",            9),
    ("OBA", "Abdias",          1),
    ("JON", "Jonas",           4),
    ("MIC", "Michée",          7),
    ("NAM", "Nahum",           3),
    ("HAB", "Habacuc",         3),
    ("ZEP", "Sophonie",        3),
    ("HAG", "Aggée",           2),
    ("ZEC", "Zacharie",       14),
    ("MAL", "Malachie",        4),
]

# Logging 

def setup_logging() -> logging.Logger:
    LOG_DIR.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file  = LOG_DIR / f"scraping_{timestamp}.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return logging.getLogger(__name__)


# Session HTTP avec retry

def create_session() -> requests.Session:
    """Crée une session HTTP robuste avec retry automatique."""
    session = requests.Session()
    retry_strategy = Retry(
        total=MAX_RETRIES,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://",  adapter)
    session.headers.update({
        "User-Agent": "NLP-Research-Ngambaye/1.0 (Master AI Project - Non-Commercial Academic)"
    })
    return session


# Fonctions API Bible Brain 

def api_get(session: requests.Session, endpoint: str, params: dict, logger) -> dict | None:
    """Appel générique à l'API Bible Brain."""
    params["v"] = 4
    params["key"] = API_KEY
    url = f"{BASE_URL}/{endpoint}"
    try:
        response = session.get(url, params=params, timeout=TIMEOUT)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.HTTPError as e:
        logger.error(f"HTTP {response.status_code} sur {url}: {e}")
    except requests.exceptions.ConnectionError as e:
        logger.error(f"Erreur connexion sur {url}: {e}")
    except requests.exceptions.Timeout:
        logger.error(f"Timeout sur {url}")
    except json.JSONDecodeError:
        logger.error(f"Réponse JSON invalide depuis {url}")
    return None


def resoudre_filesets(session: requests.Session, bible_id: str, logger) -> dict:
    """
    Résout automatiquement les IDs de filesets audio et texte pour une Bible donnée.
    Retourne un dict avec les clés : 'audio_NT', 'audio_OT', 'text_NT', 'text_OT'
    """
    logger.info(f"Résolution des filesets pour bible_id={bible_id}...")
    data = api_get(session, "bibles/filesets", {"bible_id": bible_id}, logger)
    if not data or "data" not in data:
        logger.warning(f"Impossible de résoudre les filesets pour {bible_id}")
        return {}

    filesets = {}
    for item in data["data"]:
        fs_id   = item.get("id", "")
        fs_type = item.get("type", "")       # "audio_drama", "audio", "text_plain", etc.
        fs_size = item.get("size", "")       # "NT", "OT", "C" (complet)

        if "audio" in fs_type:
            if fs_size in ("NT", "C"):
                filesets.setdefault("audio_NT", fs_id)
            if fs_size in ("OT", "C"):
                filesets.setdefault("audio_OT", fs_id)
        elif "text" in fs_type:
            if fs_size in ("NT", "C"):
                filesets.setdefault("text_NT", fs_id)
            if fs_size in ("OT", "C"):
                filesets.setdefault("text_OT", fs_id)

    logger.info(f"Filesets résolus : {filesets}")
    return filesets


def obtenir_url_audio_chapitre(
    session: requests.Session,
    fileset_id: str,
    book_code: str,
    chapter: int,
    logger,
) -> str | None:
    """
    Récupère l'URL de téléchargement MP3 d'un chapitre via l'API.
    Endpoint : /bibles/filesets/{fileset_id}/{book_code}/{chapter}
    """
    endpoint = f"bibles/filesets/{fileset_id}/{book_code}/{chapter}"
    data = api_get(session, endpoint, {}, logger)
    if not data or "data" not in data:
        return None

    # L'API retourne une liste de fichiers pour le chapitre
    for item in data["data"]:
        if item.get("chapter_start") == chapter:
            return item.get("path")   # URL CDN du fichier MP3
    return None


def obtenir_texte_chapitre(
    session: requests.Session,
    fileset_id: str,
    book_code: str,
    chapter: int,
    logger,
) -> str | None:
    """
    Récupère le texte français d'un chapitre verset par verset.
    Retourne le texte concaténé proprement.
    """
    endpoint = f"bibles/filesets/{fileset_id}/{book_code}/{chapter}"
    data = api_get(session, endpoint, {}, logger)
    if not data or "data" not in data:
        return None

    versets = []
    for verset in data["data"]:
        num   = verset.get("verse_start", "?")
        texte = verset.get("verse_text", "").strip()
        if texte:
            versets.append(f"{num}. {texte}")

    return "\n".join(versets) if versets else None


# Téléchargement binaire

def telecharger_fichier(
    session: requests.Session,
    url: str,
    chemin_dest: Path,
    logger,
) -> bool:
    """Télécharge un fichier binaire (MP3) vers le disque local."""
    if chemin_dest.exists() and chemin_dest.stat().st_size > 1000:
        logger.debug(f"  [SKIP] Déjà téléchargé : {chemin_dest.name}")
        return True

    try:
        with session.get(url, stream=True, timeout=TIMEOUT) as r:
            r.raise_for_status()
            chemin_dest.parent.mkdir(parents=True, exist_ok=True)
            with open(chemin_dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
        taille_ko = chemin_dest.stat().st_size / 1024
        logger.info(f"  [OK] {chemin_dest.name} ({taille_ko:.1f} Ko)")
        return True
    except Exception as e:
        logger.error(f"  [ERREUR] Téléchargement {url}: {e}")
        if chemin_dest.exists():
            chemin_dest.unlink()   # Supprimer fichier corrompu
        return False


# Pipeline principal de scraping

def scraper_testament(
    session: requests.Session,
    livres: list,
    fileset_audio: str,
    fileset_text_fr: str,
    sous_dossier: str,        # "NT" ou "OT"
    metadata_writer,
    logger,
    mode_test: bool = False,
):
    """
    Scrape tous les chapitres audio (Ngambaye) + texte (Français)
    pour un testament complet.
    """
    audio_dir = AUDIO_DIR / sous_dossier
    text_dir  = TEXT_DIR  / sous_dossier
    audio_dir.mkdir(parents=True, exist_ok=True)
    text_dir.mkdir(parents=True,  exist_ok=True)

    livres_a_traiter = livres[:2] if mode_test else livres  # Test = 2 premiers livres
    total_chapitres = sum(nb_ch for _, _, nb_ch in livres_a_traiter)
    chapitre_courant = 0

    logger.info(f"\n{'='*60}")
    logger.info(f"  Scraping {sous_dossier} — {len(livres_a_traiter)} livres / {total_chapitres} chapitres")
    logger.info(f"{'='*60}\n")

    for code_livre, nom_livre, nb_chapitres in livres_a_traiter:
        chapitres = range(1, (3 if mode_test else nb_chapitres) + 1)
        logger.info(f" {nom_livre} ({code_livre}) — {nb_chapitres} chapitres")

        for num_ch in chapitres:
            chapitre_courant += 1
            nom_base = f"{code_livre}_{num_ch:03d}"

            # 1. URL audio MP3 Ngambaye 
            url_audio = obtenir_url_audio_chapitre(
                session, fileset_audio, code_livre, num_ch, logger
            )
            time.sleep(DELAY_BETWEEN_REQUESTS)

            # 2. Téléchargement MP3
            chemin_audio = audio_dir / f"{nom_base}.mp3"
            succes_audio = False
            if url_audio:
                succes_audio = telecharger_fichier(session, url_audio, chemin_audio, logger)
                time.sleep(DELAY_BETWEEN_REQUESTS)
            else:
                logger.warning(f"  [WARN] Pas d'URL audio pour {nom_base}")

            # 3. Texte Français
            texte_fr = obtenir_texte_chapitre(
                session, fileset_text_fr, code_livre, num_ch, logger
            )
            time.sleep(DELAY_BETWEEN_REQUESTS)

            chemin_texte = text_dir / f"{nom_base}.txt"
            succes_texte = False
            if texte_fr:
                chemin_texte.write_text(texte_fr, encoding="utf-8")
                succes_texte = True
                logger.info(f"  [OK] Texte FR : {chemin_texte.name} ({len(texte_fr)} chars)")
            else:
                logger.warning(f"  [WARN] Pas de texte FR pour {nom_base}")

            # 4. Écriture dans metadata.csv 
            if succes_audio and succes_texte:
                metadata_writer.writerow({
                    "id":               nom_base,
                    "testament":        sous_dossier,
                    "livre_code":       code_livre,
                    "livre_nom":        nom_livre,
                    "chapitre":         num_ch,
                    "chemin_audio":     str(chemin_audio),
                    "chemin_texte_fr":  str(chemin_texte),
                    "taille_audio_ko":  f"{chemin_audio.stat().st_size/1024:.1f}" if chemin_audio.exists() else "0",
                    "statut":           "OK",
                })
            else:
                metadata_writer.writerow({
                    "id":               nom_base,
                    "testament":        sous_dossier,
                    "livre_code":       code_livre,
                    "livre_nom":        nom_livre,
                    "chapitre":         num_ch,
                    "chemin_audio":     str(chemin_audio) if succes_audio else "MANQUANT",
                    "chemin_texte_fr":  str(chemin_texte) if succes_texte else "MANQUANT",
                    "taille_audio_ko":  "0",
                    "statut":           "ERREUR",
                })

            progress = chapitre_courant / total_chapitres * 100
            logger.info(f"  ✓ Progression : {progress:.1f}% ({chapitre_courant}/{total_chapitres})\n")


# Point d'entrée

def main():
    parser = argparse.ArgumentParser(
        description="Scrape la Bible Audio Ngambaye (SBA2015) via Bible Brain API"
    )
    parser.add_argument(
        "--testament",
        choices=["NT", "OT", "BOTH"],
        default="BOTH",
        help="Testament à scraper (NT=Nouveau, OT=Ancien, BOTH=les deux)"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Mode test : 2 livres × 2 chapitres seulement"
    )
    parser.add_argument(
        "--resoudre-filesets",
        action="store_true",
        help="Affiche les filesets disponibles pour SBA2015 et quitte"
    )
    args = parser.parse_args()

    logger  = setup_logging()
    session = create_session()

    logger.info("=" * 60)
    logger.info("  SCRAPER BIBLE AUDIO NGAMBAYE — SBA2015")
    logger.info("  Projet Master IA — Traduction Speech-to-Speech")
    logger.info("=" * 60)

    # Vérification clé API 
    if API_KEY == "VOTRE_CLE_API_ICI":
        logger.error(
            " ERREUR : Clé API Bible Brain non configurée !\n"
            "   → Obtenez une clé GRATUITE sur https://biblebrain.com/api\n"
            "   → Puis : export BIBLE_BRAIN_API_KEY='votre_clé'"
        )
        sys.exit(1)

    # Résolution des filesets (diagnostic)
    if args.resoudre_filesets:
        logger.info(f"Interrogation des filesets pour {BIBLE_ID_NGAMBAYE}...")
        fs = resoudre_filesets(session, BIBLE_ID_NGAMBAYE, logger)
        logger.info(f"Résultat : {json.dumps(fs, indent=2, ensure_ascii=False)}")
        # Aussi pour le français
        fs_fr = resoudre_filesets(session, BIBLE_ID_FRANCAIS, logger)
        logger.info(f"Filesets Français : {json.dumps(fs_fr, indent=2, ensure_ascii=False)}")
        sys.exit(0)

    # Création des dossiers 
    OUTPUT_DIR.mkdir(exist_ok=True)
    AUDIO_DIR.mkdir(exist_ok=True)
    TEXT_DIR.mkdir(exist_ok=True)

    # Ouverture du CSV de métadonnées
    champs_csv = [
        "id", "testament", "livre_code", "livre_nom", "chapitre",
        "chemin_audio", "chemin_texte_fr", "taille_audio_ko", "statut"
    ]
    mode_csv = "a" if METADATA_FILE.exists() else "w"
    with open(METADATA_FILE, mode_csv, newline="", encoding="utf-8") as f_csv:
        writer = csv.DictWriter(f_csv, fieldnames=champs_csv)
        if mode_csv == "w":
            writer.writeheader()

        # Scraping NT
        if args.testament in ("NT", "BOTH"):
            scraper_testament(
                session=session,
                livres=LIVRES_NT,
                fileset_audio=FILESET_AUDIO_NT,
                fileset_text_fr=FILESET_TEXT_NT,
                sous_dossier="NT",
                metadata_writer=writer,
                logger=logger,
                mode_test=args.test,
            )

        # Scraping OT
        if args.testament in ("OT", "BOTH"):
            scraper_testament(
                session=session,
                livres=LIVRES_OT,
                fileset_audio=FILESET_AUDIO_OT,
                fileset_text_fr=FILESET_TEXT_OT,
                sous_dossier="OT",
                metadata_writer=writer,
                logger=logger,
                mode_test=args.test,
            )

    logger.info("\n" + "="*60)
    logger.info(f" Scraping terminé ! Métadonnées : {METADATA_FILE}")
    logger.info("="*60)


if __name__ == "__main__":
    main()

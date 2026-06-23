#!/usr/bin/env python3
"""

PRÉTRAITEMENT ACOUSTIQUE — Normalisation des MP3 pour l'entraînement

Projet : Système Speech-to-Speech Ngambaye ↔ Français (Master IA)

Ce script est la PHASE 2 après le scraping.
Il transforme les MP3 téléchargés en fichiers WAV standardisés :
  - Mono (1 canal)
  - 16 000 Hz (16 kHz) — standard universel pour la parole
  - PCM 16 bits

C'est le format requis par Whisper, SeamlessM4T, et tous les modèles
de reconnaissance vocale modernes.

Usage :
    pip install pydub tqdm
    apt-get install ffmpeg  (ou brew install ffmpeg sur Mac)

    python pretraitement_audio.py --input data/audio --output data/audio_wav

"""

import os
import sys
import argparse
import logging
from pathlib import Path
from datetime import datetime

try:
    from pydub import AudioSegment
    from tqdm import tqdm
except ImportError:
    print(" Modules manquants. Lancez : pip install pydub tqdm")
    sys.exit(1)


LOG_DIR = Path("logs")

# Paramètres cibles (standard modèles de parole)
SAMPLE_RATE    = 16000   # 16 kHz
CHANNELS       = 1       # Mono
SAMPLE_WIDTH   = 2       # 16 bits = 2 octets


def setup_logging() -> logging.Logger:
    LOG_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(message)s",
        handlers=[
            logging.FileHandler(LOG_DIR / f"pretraitement_{ts}.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return logging.getLogger(__name__)


def convertir_mp3_en_wav(
    chemin_mp3: Path,
    chemin_wav: Path,
    logger: logging.Logger,
) -> bool:
    """
    Convertit un MP3 en WAV mono 16kHz PCM16.
    Retourne True si succès.
    """
    try:
        # Chargement du MP3
        audio = AudioSegment.from_mp3(str(chemin_mp3))

        # Normalisation 
        # 1. Conversion en mono
        audio = audio.set_channels(CHANNELS)

        # 2. Rééchantillonnage à 16 kHz
        audio = audio.set_frame_rate(SAMPLE_RATE)

        # 3. Encodage 16 bits
        audio = audio.set_sample_width(SAMPLE_WIDTH)

        # Sauvegarde 
        chemin_wav.parent.mkdir(parents=True, exist_ok=True)
        audio.export(str(chemin_wav), format="wav")

        duree_sec = len(audio) / 1000
        logger.info(f" {chemin_mp3.name} → {chemin_wav.name} ({duree_sec:.1f}s)")
        return True

    except Exception as e:
        logger.error(f" {chemin_mp3.name} : {e}")
        return False


def generer_rapport(stats: dict, logger: logging.Logger):
    """Affiche un rapport de conversion."""
    total   = stats["total"]
    succes  = stats["succes"]
    echecs  = stats["echecs"]
    duree_h = stats["duree_totale_s"] / 3600

    logger.info("\n" + "="*60)
    logger.info("  RAPPORT DE PRÉTRAITEMENT")
    logger.info("="*60)
    logger.info(f"  Fichiers traités  : {total}")
    logger.info(f"  Succès            : {succes} ({succes/total*100:.1f}%)")
    logger.info(f"  Échecs            : {echecs}")
    logger.info(f"  Durée audio totale: {duree_h:.1f} heures")
    logger.info(f"  Format sortie     : WAV mono {SAMPLE_RATE}Hz PCM{SAMPLE_WIDTH*8}")
    logger.info("="*60)

    # Estimation dataset
    if duree_h > 0:
        logger.info(f"\n  ESTIMATION DATASET :")
        logger.info(f"     ~{duree_h:.0f}h d'audio Ngambaye disponibles")
        logger.info(f"     Whisper fine-tuning recommande ≥ 10h → {' OK' if duree_h >= 10 else '⚠️  Insuffisant, compléter avec collecte terrain'}")


def main():
    parser = argparse.ArgumentParser(
        description="Prétraitement acoustique des MP3 Bible Ngambaye → WAV 16kHz mono"
    )
    parser.add_argument(
        "--input", "-i",
        type=Path,
        default=Path("data/audio"),
        help="Dossier des fichiers MP3 source (structure NT/ et OT/)"
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        default=Path("data/audio_wav"),
        help="Dossier de sortie des WAV normalisés"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Mode test : 5 fichiers seulement"
    )
    args = parser.parse_args()

    logger = setup_logging()

    logger.info("="*60)
    logger.info("  PRÉTRAITEMENT ACOUSTIQUE — NGAMBAYE SBA2015")
    logger.info(f"  Entrée : {args.input}")
    logger.info(f"  Sortie : {args.output}")
    logger.info("="*60)

    # Découverte des MP3
    mp3_files = sorted(args.input.rglob("*.mp3"))
    if not mp3_files:
        logger.error(f" Aucun fichier MP3 trouvé dans {args.input}")
        sys.exit(1)

    if args.test:
        mp3_files = mp3_files[:5]
        logger.info(f"  Mode test : {len(mp3_files)} fichiers seulement")

    logger.info(f"  {len(mp3_files)} fichiers MP3 à convertir\n")

    # Conversion
    stats = {"total": len(mp3_files), "succes": 0, "echecs": 0, "duree_totale_s": 0}

    for mp3 in tqdm(mp3_files, desc="Conversion", unit="fichier"):
        # Préserver la structure NT/ et OT/
        partie_relative = mp3.relative_to(args.input)
        wav = args.output / partie_relative.with_suffix(".wav")

        if wav.exists() and wav.stat().st_size > 1000:
            # Déjà converti
            try:
                audio = AudioSegment.from_wav(str(wav))
                stats["duree_totale_s"] += len(audio) / 1000
                stats["succes"] += 1
            except Exception:
                pass
            continue

        if convertir_mp3_en_wav(mp3, wav, logger):
            stats["succes"] += 1
            try:
                audio = AudioSegment.from_wav(str(wav))
                stats["duree_totale_s"] += len(audio) / 1000
            except Exception:
                pass
        else:
            stats["echecs"] += 1

    generer_rapport(stats, logger)


if __name__ == "__main__":
    main()

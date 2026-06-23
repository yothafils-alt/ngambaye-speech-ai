# Scraper Bible Audio Ngambaye (SBA2015)
**Projet Master IA — Traduction Speech-to-Speech Ngambaye ↔ Français**

## Vue d'ensemble

Ce module constitue la **Phase 1 — Collecte de données** du pipeline complet.
Il récupère légalement les fichiers audio de la Bible en Ngambaye (version SBA2015)
depuis la plateforme **Bible Brain** (Faith Comes By Hearing), ainsi que les textes
correspondants en Français pour constituer les paires d'entraînement.

```
Audio Ngambaye (MP3)  +  Texte Français (TXT)
         ↓
    metadata.csv  ← Fichier d'appariement pour le fine-tuning
         ↓
  Fine-tuning Whisper/SeamlessM4T
```
## Installation rapide
```bash
# 1. Dépendances Python
pip install requests pydub tqdm

# 2. FFmpeg (obligatoire pour la conversion audio)
# Ubuntu/Debian :
sudo apt-get install ffmpeg
# Mac :
brew install ffmpeg

# 3. Clé API Bible Brain (GRATUITE — 24-48h)
# → https://biblebrain.com/api
export BIBLE_BRAIN_API_KEY="ma_clé_ici"
```

---

## Utilisation — Étape par étape

### Étape 1 : Valider la clé API et découvrir les filesets
```bash
python verifier_api.py
```
Ce script affiche les identifiants exacts des fichiers audio disponibles
pour la Bible SBA2015. Copiez les IDs dans `scraper_bible_audio.py`.

### Étape 2 : Lancer le scraping

```bash
# Mode test (rapide — 2 livres × 2 chapitres)
python scraper_bible_audio.py --test

# Nouveau Testament uniquement (~260 chapitres)
python scraper_bible_audio.py --testament NT

# Bible complète (~1189 chapitres — prévoir plusieurs heures)
python scraper_bible_audio.py --testament BOTH
```
### Étape 3 : Prétraitement acoustique (WAV 16kHz mono)
```bash
python pretraitement_audio.py --input data/audio --output data/audio_wav
```
---

## Structure de sortie

```
data/
├── audio/               # MP3 bruts téléchargés
│   ├── NT/
│   │   ├── MAT_001.mp3  # Matthieu chapitre 1
│   │   └── ...
│   └── OT/
│       ├── GEN_001.mp3
│       └── ...
├── audio_wav/           # WAV normalisés (après prétraitement)
│   ├── NT/
│   └── OT/
├── texte_fr/            # Textes français (LSG) verset par verset
│   ├── NT/
│   └── OT/
└── metadata.csv         # ← FICHIER CLÉ pour le fine-tuning

logs/
└── scraping_YYYYMMDD.log
```

### Format metadata.csv

| Colonne          | Description                          |
|------------------|--------------------------------------|
| `id`             | Identifiant unique (ex: `MAT_001`)   |
| `testament`      | NT ou OT                             |
| `livre_code`     | Code OSIS (ex: MAT, GEN)             |
| `livre_nom`      | Nom complet du livre                 |
| `chapitre`       | Numéro de chapitre                   |
| `chemin_audio`   | Chemin vers le fichier MP3/WAV       |
| `chemin_texte_fr`| Chemin vers le texte français        |
| `taille_audio_ko`| Taille du fichier audio en Ko        |
| `statut`         | OK ou ERREUR                         |

---

## Source légale

Les données proviennent de **Faith Comes By Hearing (FCBH)** via leur
API publique **Bible Brain**. La version SBA2015 du Ngambaye a été
produite par la **Société Biblique du Tchad**.

L'utilisation de ces données pour un projet académique non-commercial
est explicitement autorisée par la politique de FCBH.
Mentionnez cette source dans les remerciements de votre mémoire.

> "Maktub gə́ To gə Kəmee" — Société Biblique du Tchad, 2015
> Faith Comes By Hearing, Bible Brain API (https://biblebrain.com)

---

## Estimation du volume de données

| Corpus              | Chapitres | Durée estimée | Versets |
|---------------------|-----------|---------------|---------|
| NT (Ngambaye SBA)   | 260       | ~30-40h       | ~7 958  |
| OT (Ngambaye SBA)   | 929       | ~90-120h      | ~23 214 |
| **TOTAL Bible**     | **1 189** | **~120-160h** | **~31 172** |

>  Whisper fine-tuning : recommande 10-100h → bien couvert par le NT seul
>  Fine-tuning robuste : la Bible complète dépasse largement le minimum

---

## Pipeline complet du projet

```
Phase 1 : Collecte       → scraper_bible_audio.py  (ce module)
Phase 2 : Prétraitement  → pretraitement_audio.py
Phase 3 : Alignement     → Montreal Forced Aligner (MFA) ou Silero VAD
Phase 4 : Fine-tuning    → Whisper + LoRA (Hugging Face)
Phase 5 : Optimisation   → Quantification INT8 (NNCF)
Phase 6 : Déploiement    → Flutter + ONNX Runtime Mobile
```

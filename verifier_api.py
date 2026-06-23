#!/usr/bin/env python3
"""
SCRIPT DE VALIDATION — Bible Brain API pour Ngambaye

Ce script est à lancer EN PREMIER pour :
  1. Valider que notre clé API fonctionne
  2. Découvrir les filesets audio disponibles pour SBA2015
  3. Afficher un exemple d'URL audio pour le 1er chapitre de Matthieu
  4. Générer le fichier de configuration pour le scraper principal

Usage :
    export BIBLE_BRAIN_API_KEY="notre_clé_ici"
    python verifier_api.py

"""

import os
import json
import sys
import requests

API_KEY  = os.getenv("BIBLE_BRAIN_API_KEY", "MA_CLE_API")
BASE_URL = "https://4.dbt.io/api"

def appel_api(endpoint: str, params: dict = {}) -> dict | None:
    params["v"]   = 4
    params["key"] = API_KEY
    url = f"{BASE_URL}/{endpoint}"
    print(f"  → GET {url}")
    try:
        r = requests.get(url, params=params, timeout=15)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"  ERREUR : {e}")
        return None


def main():
    print("=" * 65)
    print("  VALIDATION API BIBLE BRAIN — Projet Ngambaye IA")
    print("=" * 65)

    if API_KEY == "MA_CLE_API":
        print("""
 Clé API non configurée !

ÉTAPES POUR OBTENIR VOTRE CLÉ GRATUITE :

1. Allez sur : https://biblebrain.com/api
2. Cliquez "Request API Key" (c'est gratuit pour projets académiques)
3. Remplissez le formulaire (mentionnez votre projet de Master NLP)
4. Vous recevrez la clé par email sous 24-48h

Une fois la clé reçue, configurez-la :
   Linux/Mac : export BIBLE_BRAIN_API_KEY="votre_clé_ici"
   Windows   : set BIBLE_BRAIN_API_KEY=votre_clé_ici
""")
        sys.exit(1)

    # Test 1 : Clé API valide 
    print("\n[1/4] Test de la clé API...")
    data = appel_api("bibles", {"language_code": "sba"})
    if not data:
        print(" Clé invalide ou problème réseau.")
        sys.exit(1)
    print(f" Clé API valide ! Bibles trouvées pour 'sba' : {len(data.get('data', []))}")
    for b in data.get("data", []):
        print(f"     • {b.get('id')} — {b.get('name')} — {b.get('date')}")

    #  Test 2 : Filesets SBA2015 
    print("\n[2/4] Récupération des filesets SBA2015...")
    data_fs = appel_api("bibles/filesets", {"bible_id": "SBA2015"})
    if not data_fs:
        print(" Impossible de récupérer les filesets.")
        sys.exit(1)

    filesets = data_fs.get("data", [])
    print(f" {len(filesets)} fileset(s) trouvé(s) :\n")
    config_auto = {}
    for fs in filesets:
        fs_id   = fs.get("id", "—")
        fs_type = fs.get("type", "—")
        fs_size = fs.get("size", "—")
        fs_name = fs.get("name", "—")
        print(f"     ID: {fs_id:25s} | Type: {fs_type:20s} | Taille: {fs_size:5s} | Nom: {fs_name}")
        if "audio" in fs_type:
            if fs_size in ("NT", "C"):
                config_auto["FILESET_AUDIO_NT"] = fs_id
            if fs_size in ("OT", "C"):
                config_auto["FILESET_AUDIO_OT"] = fs_id

    #  Test 3 : URL d'un chapitre audio 
    print("\n[3/4] Test d'une URL audio (Matthieu 1)...")
    audio_nt = config_auto.get("FILESET_AUDIO_NT")
    if audio_nt:
        data_ch = appel_api(f"bibles/filesets/{audio_nt}/MAT/1")
        if data_ch and data_ch.get("data"):
            item = data_ch["data"][0]
            url  = item.get("path", "")
            dur  = item.get("duration", "?")
            print(f" URL trouvée !")
            print(f"     Durée    : {dur}s")
            print(f"     URL MP3  : {url[:80]}...")
        else:
            print(" Pas d'audio pour MAT 1 (vérifiez le fileset)")
    else:
        print(" Aucun fileset audio NT trouvé pour SBA2015")

    # ── Test 4 : Texte français (LSG) 
    print("\n[4/4] Test texte Français (LSG — Matthieu 1)...")
    data_fr = appel_api("bibles/filesets/FRALSGN/MAT/1")
    if data_fr and data_fr.get("data"):
        verset1 = data_fr["data"][0]
        print(f" Texte FR OK — Verset 1 : {verset1.get('verse_text', '')[:80]}...")
    else:
        print(" Texte LSG non disponible — essayons BFC...")
        data_fr2 = appel_api("bibles/filesets/FRABFCN/MAT/1")
        if data_fr2 and data_fr2.get("data"):
            verset1 = data_fr2["data"][0]
            print(f" Texte BFC OK — Verset 1 : {verset1.get('verse_text', '')[:80]}...")
            config_auto["FILESET_TEXT_NT"] = "FRABFCN"

    # Génération de la config 
    print("\n" + "="*65)
    print("  CONFIGURATION DÉTECTÉE AUTOMATIQUEMENT")
    print("="*65)
    print("\nCopier-coller ces valeurs dans scraper_bible_audio.py :\n")
    for k, v in config_auto.items():
        print(f'  {k:25s} = "{v}"')

    print("""

  PROCHAINE ÉTAPE : Lancer le scraping

  # Mode test (rapide — 2 livres × 2 chapitres)
  python scraper_bible_audio.py --test

  # Nouveau Testament uniquement
  python scraper_bible_audio.py --testament NT

  # Bible complète (recommandé — ~1189 chapitres)
  python scraper_bible_audio.py --testament BOTH

""")


if __name__ == "__main__":
    main()

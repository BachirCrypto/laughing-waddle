# Motion flyer : Journée Internationale de la Positivité 2026

Animation motion design de l'affiche « organisateur + orateurs positifs » (flyer n°3),
inspirée du style de la vidéo de référence : caméra virtuelle en gros plans, texte qui
s'écrit lettre par lettre, flashs lumineux, particules dorées, révélation finale de l'affiche complète.

## Vidéos finales (`rendu/`)

| Fichier | Format | Usage |
|---|---|---|
| `JIP2026_motion_flyer_4x5.mp4` | 1080×1312 (format de l'affiche), 30 i/s, 30 s, avec sound design | Facebook, Instagram (fil), WhatsApp |
| `JIP2026_motion_flyer_4x5_sans_son.mp4` | identique, sans audio | pour ajouter votre musique (CapCut, etc.) |
| `JIP2026_motion_flyer_story_9x16.mp4` | 1080×1920, avec sound design | Statut WhatsApp, Story, TikTok, Reels |

## Déroulé (≈ 30 s)

| Temps | Scène |
|---|---|
| 0 – 3 s | Ouverture au noir, le logo se forme au centre (icône qui tourne, lettres qui se posent une à une), reflet lumineux, puis le logo glisse à sa place |
| 3 – 6 s | Cadre du thème qui se dessine, pastille « THÈME OFFICIEL 2026 », titre écrit lettre par lettre, sous-titre tapé avec curseur |
| 6 – 10 s | Flash, l'organisateur apparaît (montée + mise au point + halo), la pièce dorée tombe en tournant, le badge « COACH POSITIF » se déroule |
| 10 – 12 s | « LES ORATEURS POSITIFS » + « Ils parleront de la puissance… » écrits |
| 12 – 15 s | Les 5 cadres du haut arrivent un à un de différentes directions et se collent à leur place (impact, onde, nom + thème écrits) |
| 15 – 19 s | Le panneau du bas s'ouvre, les 7 orateurs arrivent un à un et se collent côte à côte |
| 19 – 23 s | Bande d'infos : DIMANCHE 06.12.2026 · AZALAÏ HÔTEL SALLE DIMAKO · INSCRIPTIONS 64 14 00 63 |
| 23 – 30 s | Grand flash, l'affiche complète apparaît, recul lent de caméra, reflets ; dernière image = l'affiche d'origine |

L'ordre des orateurs suit l'affiche : rangée du haut de gauche à droite (Alabibou Hamidou,
Jonas Nonguierma, Coach Sylvie Ilboudo, Tapsoba Patrice Yacouba, Ousseni Kontogomdé), puis rangée
du bas (Tiraogo Billbaaba, Sylvain Windelassida Compaoré, Roger Bila Kabore, Soulama le Burkinabè,
Coach Omar Nana, Coach Bagayan A. Rachid, Neya Cedric).

## Comment c'est fait

1. `scripts/extract.py` découpe l'affiche (JPEG aplati) en calques : fond nettoyé (zones vides
   reconstruites), organisateur détouré (modèle de segmentation + courbe de découpe mesurée),
   chaque cadre d'orateur, chaque élément graphique, et **chaque texte découpé lettre par lettre**
   avec son anticrénelage. Remis ensemble, les calques redonnent l'affiche d'origine.
2. `scripts/masks.py` prépare les masques des reflets lumineux et le fond élargi pour la caméra.
3. `projet/index.html` contient l'animation (GSAP) : caméra virtuelle, vols 3D des cadres,
   écriture des textes, flashs, particules.
4. `projet/render.js` rend la vidéo image par image (Chromium + Playwright) avec 4 sous-images par
   image pour un vrai flou de mouvement, encodage H.264 via ffmpeg.
5. `scripts/sfx.py` synthétise le sound design (whooshs, impacts, clics d'écriture, scintillements,
   montées/flashs) calé sur les événements de l'animation. Aucun son ni musique sous droits.

### Re-générer

```bash
pip install opencv-python-headless rembg onnxruntime scipy pillow numpy
python3 scripts/extract.py && python3 scripts/masks.py projet/assets
cd projet && ./render_all.sh          # rendu par segments de 5 s (reprend où il s'est arrêté), écrit aussi sfx.json
python3 ../scripts/sfx.py sfx.json ../rendu/sfx.wav
ffmpeg -i ../rendu/video_sans_son.mp4 -i ../rendu/sfx.wav -c:v copy -c:a aac -b:a 192k -shortest ../rendu/video.mp4
```

Les horaires des scènes se modifient dans la section `TIMELINE` de `projet/index.html`.

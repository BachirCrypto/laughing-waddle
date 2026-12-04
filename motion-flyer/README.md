# Motion flyer : Journée Internationale de la Positivité 2026

Animation motion design de l'affiche « organisateur + orateurs positifs » (flyer n°3).
Version 3 : l'organisateur (détouré depuis le visuel du dîner gala) ne se décolle plus : il se colle
sur l'affiche, puis la caméra zoome sur son visage. Logo écrit à la plume, présentation en grand de
chaque orateur avant qu'il retourne se coller sur l'affiche (inchangé).

## Vidéos finales (`rendu/`)

| Fichier | Format | Usage |
|---|---|---|
| `JIP2026_motion_flyer_4x5.mp4` | 1080×1312 (format de l'affiche), 30 i/s, ≈ 65,5 s, avec sound design | Facebook, Instagram (fil), WhatsApp |
| `JIP2026_motion_flyer_4x5_sans_son.mp4` | identique, sans audio | pour ajouter votre musique (CapCut, etc.) |
| `JIP2026_motion_flyer_story_9x16.mp4` | 1080×1920, avec sound design | Statut WhatsApp, Story, TikTok, Reels |

## Déroulé (≈ 65,5 s)

| Temps | Scène |
|---|---|
| 0 – 3,8 s | **Logo** en gros plan : l'anneau orange se trace, la carte du monde en points apparaît par balayage, l'Afrique puis le personnage se dessinent ; le texte **s'écrit lettre par lettre** (une plume lumineuse trace le contour de chaque lettre, puis l'encre la remplit), POSITIVITÉ en doré, reflet, puis le logo se place |
| 3,8 – 7,8 s | Cadre du thème qui se dessine, pastille « THÈME OFFICIEL 2026 », titre lettre par lettre, sous-titre tapé |
| 7,8 – 11,5 s | **Organisateur** (détouré du visuel gala, plus net, calé exactement sur son portrait de l'affiche) : au flash, il **se colle sur l'affiche** (impact, onde de choc, particules, rayons). La caméra **zoome ensuite sur son visage** : avancée lente pendant qu'un reflet de lumière passe sur lui, puis zoom rapide sur son sourire, avant de reculer vers le badge. Il ne se décolle plus |
| 11,5 – 13,5 s | La pièce dorée tombe, le badge « COACH POSITIF » se déroule |
| 13,5 – 15,4 s | « LES ORATEURS POSITIFS » + « Ils parleront de la puissance… » |
| 15,4 – 16,6 s | Les 12 cadres se posent sur l'affiche, en attente (assombris) |
| 16,6 – 56,7 s | **Pour chacun des 12 orateurs** (≈ 3,3 s) : le cadre se décolle, vient en grand au centre en se retournant et **reste 2,5 s en grand à l'écran** pour présenter l'orateur : photo animée (relief 2,5D, reflet), **nom** frappé lettre par lettre, fonction, « Il parlera de… », thème, citation. Puis il repart, se retourne et **se colle à sa place** (flash, anneau) ; son nom et son thème s'écrivent sur l'affiche |
| 57,2 – 61 s | Bande d'infos : DIMANCHE 06.12.2026 · AZALAÏ HÔTEL SALLE DIMAKO · INSCRIPTIONS 64 14 00 63 |
| 61 – 65,5 s | Grand flash, l'affiche complète apparaît, recul lent de caméra, reflets ; dernière image = l'affiche d'origine |

Ordre des orateurs (celui de l'affiche) : rangée du haut de gauche à droite (Alabibou Hamidou,
Jonas Nonguierma, Coach Sylvie Ilboudo, Tapsoba Patrice Yacouba, Ousseni Kontogomdé), puis rangée
du bas (Tiraogo Billbaaba, Sylvain Windelassida Compaoré, Roger Bila Kabore, Soulama le Burkinabè,
Coach Omar Nana, Coach Bagayan A. Rachid, Neya Cedric).
Les fonctions, thèmes et citations des grandes cartes viennent de l'affiche « liste des orateurs ».

## Comment c'est fait

1. `scripts/extract.py` découpe l'affiche (JPEG aplati) en calques : fond nettoyé, organisateur,
   chaque cadre d'orateur, chaque élément graphique, et chaque texte découpé lettre par lettre.
2. `scripts/masks.py` prépare les masques des reflets lumineux et le fond élargi pour la caméra.
3. `scripts/register.py` cale le visuel gala sur l'affiche (points SIFT) ; les matrices utilisées
   sont dans `sources/gala_to_flyer.npy` et `sources/gala_logo_to_flyer.npy`.
4. `scripts/org_hero.py` détoure l'organisateur dans le visuel gala (plus net) et le place exactement
   sur l'affiche : calage SIFT, puis flux optique dense (le portrait de l'affiche est légèrement
   retouché, visage un peu plus large), puis étalonnage des couleurs et de la lumière sur celles de
   l'affiche. Il ne couvre que la tête et le col, pour les gros plans. Le script prépare aussi le calque
   d'affichage de l'organisateur.
5. `scripts/logo_vec.py` vectorise le logo depuis le visuel gala (2× plus grand) : chaque lettre devient
   un tracé SVG, ce qui permet de l'écrire à la plume en restant net en gros plan.
6. `scripts/speakers.py` détoure les 12 photos de l'affiche « liste des orateurs » (meilleure
   résolution) : fond et personne séparés pour l'effet de relief.
7. `projet/index.html` contient l'animation (GSAP, police Outfit incluse) ; `projet/render.js` la rend
   image par image (Chromium + Playwright) avec 4 sous-images par image pour un vrai flou de mouvement.
8. `scripts/sfx.py` synthétise le sound design (plume, décollage, collage, whooshs, impacts, nappe
   musicale discrète) calé sur les événements de l'animation. Aucun son ni musique sous droits.

### Re-générer

```bash
pip install opencv-python-headless rembg onnxruntime scipy pillow numpy
python3 scripts/extract.py && python3 scripts/masks.py projet/assets
python3 scripts/org_hero.py && python3 scripts/logo_vec.py && python3 scripts/speakers.py
cd projet && ./render_all.sh          # rendu par segments de 5 s en parallèle (reprend où il s'est arrêté), écrit aussi sfx.json
python3 ../scripts/sfx.py sfx.json ../rendu/sfx.wav
ffmpeg -i ../rendu/video_sans_son.mp4 -i ../rendu/sfx.wav -c:v copy -c:a aac -b:a 192k -shortest ../rendu/video.mp4
```

Les horaires des scènes se modifient dans la section `TIMELINE` de `projet/index.html` ; les textes
des grandes cartes d'orateurs dans l'objet `SPK`.

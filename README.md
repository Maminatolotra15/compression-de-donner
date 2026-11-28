# Mini Desktop — Compression Optimale + Décompression (test-c)

## Lancement
```bash
cd "test-c"
python3 mini_desktop.py
```

## Onglets
📄 Texte | 🖼️ Image | 🎵 Audio | 🎬 Vidéo

## Fonctions
- **COMPRIMER (optimal)** : essaie toutes les techniques, sélectionne les
  meilleures et les **combine en cascade** pour ≥ 70 % de réduction.
- **DÉCOMPRESSER (.bin)** : restaure le fichier depuis un `.bin`.
- **Glisser-déposer** : déposez un fichier depuis l'explorateur.

## Extensions texte prises en charge
`.txt .html .htm .json .xml .md .csv .log .py .js .css .ini .cfg .yml .yaml .sql .tex`

## Contraintes
- Techniques avec perte acceptées seulement si **PSNR ≥ 35 dB** et **SSIM ≥ 0.95**
- Objectif **≥ 70 % de réduction**
- Sortie **toujours en `.bin`** (`fichier_bin/`)
- Fichiers restaurés dans `fichier_restaure/`

## Techniques
| Type | Techniques |
|---|---|
| Générales | zlib, bzip2, xz, brotli, LZ4, 7-zip |
| Image (perte) | AVIF, JPEG-XL, PNG-8, DjVu |
| Audio (perte) | opus, WMA, AC-3, DTS, AMR |
| Vidéo (perte) | H265, VP9, VP8, AVIF/AV1 |
| Combinaison | meilleures techniques + brotli/xz/zlib |

## Affichage
Le programme affiche :
- les **techniques utilisées** (chaîne de compression),
- le **classement** des meilleures combinaisons,
- les **métriques** MSE / PSNR / SSIM,
- le taux de compression et la réduction,
- le temps écoulé et le chemin du `.bin`.

## Garde-fou gros fichiers
- Au-delà de 30 Mo : techniques rapides uniquement (brotli quality=4, LZ4, zlib),
  pas de combinaison, pas de 7-zip/xz. Évite le crash sur les gros WAV (71 Mo testé).
- Vidéo : test sur 2 s en 480p, presets ultrafast/realtime, timeout 20 s par codec,
  arrêt anticipé dès 2 techniques valides. Vidéo 1080p 79 Mo traitée en ~19 s.

## Test vidéo réel (Lensa, 79 Mo, 1080p)
- H265+brotli : 0,09 % de la taille originale, PSNR 40,7 dB, SSIM 0,9977
- Décompression restaurée en .webm ✓

## Résultats mesurés
| Type | Technique | Réduction | Qualité |
|---|---|---|---|
| Texte .html | brotli | 98,3 % | lossless |
| Image | JPEG-XL | 98,6 % | PSNR 49 dB, SSIM 0,993 |
| Audio | opus+brotli | 94,5 % | PSNR 55 dB, SSIM 0,999 |
| Vidéo | AVIF+brotli | 85,9 % | PSNR 42 dB, SSIM 0,999 |
| Gros WAV 71 Mo | brotli | 8,1 % | lossless (rapide, pas de crash) |

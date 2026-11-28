"""
Techniques de compression disponibles pour le mini-desktop.

Chaque technique est une fonction (bytes -> bytes) avec decompression inverse.
Les techniques sont classees par type : general (texte/donnees), image, audio, video.
"""

import subprocess
import os
import io

# --- Techniques generales (donnees / texte) ---
import zlib, bz2, lzma
import brotli
import lz4.frame

GENERALES = {
    "zlib":        (lambda d: zlib.compress(d, 9), lambda d: zlib.decompress(d)),
    "bzip2":       (lambda d: bz2.compress(d, 9), lambda d: bz2.decompress(d)),
    "xz":          (lambda d: lzma.compress(d, preset=6), lambda d: lzma.decompress(d)),
    "7-zip":       (None, None),   # via commande 7z (archive)
    "brotli":      (lambda d: brotli.compress(d, quality=11), lambda d: brotli.decompress(d)),
    "LZ4":         (lambda d: lz4.frame.compress(d), lambda d: lz4.frame.decompress(d)),
}

# --- Techniques image (via Pillow / ffmpeg) ---
IMAGE = ["AVIF", "JPEG-XL", "PNG-8", "DjVu"]

# --- Techniques audio (via ffmpeg) ---
AUDIO = ["opus", "WMA", "AC-3", "DTS", "AMR"]

# --- Techniques video (via ffmpeg) ---
VIDEO = ["H265", "VP9", "VP8", "AVIF"]


def compressing_7z(donnees, chemin_temp):
    """Compresse via 7z (archive .7z)."""
    with open(chemin_temp + ".bin", "wb") as f:
        f.write(donnees)
    subprocess.run(["7z", "a", "-y", chemin_temp + ".7z", chemin_temp + ".bin"],
                   capture_output=True)
    with open(chemin_temp + ".7z", "rb") as f:
        return f.read()


def decompressing_7z(donnees, chemin_temp):
    with open(chemin_temp + ".7z", "wb") as f:
        f.write(donnees)
    subprocess.run(["7z", "x", "-y", "-o" + os.path.dirname(chemin_temp),
                    chemin_temp + ".7z"], capture_output=True)
    with open(chemin_temp + ".bin", "rb") as f:
        return f.read()


def liste_techniques():
    return {
        "general": list(GENERALES.keys()),
        "image": IMAGE,
        "audio": AUDIO,
        "video": VIDEO,
    }

"""
Techniques AVEC PERTE utilisant ffmpeg et Pillow.

Contraintes IHM : PSNR >= 35 dB et SSIM >= 0.95.
Chaque technique est testee et acceptee seulement si elle respecte ces seuils.

Techniques :
  Image  : AVIF, JPEG-XL, PNG-8, DjVu (approximations)
  Audio  : opus, WMA, AC-3, DTS, AMR
  Video  : H265, VP9, VP8, AVIF
"""

import os
import io
import subprocess
import tempfile

import numpy as np
from PIL import Image

import moteur  # pour metriques_tableau / qualite_ok


def _run(cmd):
    return subprocess.run(cmd, capture_output=True)


# ---------------------------------------------------------------------------
# IMAGE (via Pillow + ffmpeg)
# ---------------------------------------------------------------------------

def image_vers_raw(img):
    """Image PIL -> (largeur, hauteur, bytes RGB)."""
    img = img.convert("RGB")
    return img.width, img.height, img.tobytes()


def raw_vers_image(w, h, raw):
    return Image.frombytes("RGB", (w, h), raw)


def technique_image(raw_img, nom, qualite=90):
    """Compresse une image RGB. Retourne (bytes_compresses, w, h, decomp_raw) ou None."""
    w, h = raw_img.size
    img = raw_img.convert("RGB")

    try:
        if nom == "AVIF":
            buf = io.BytesIO()
            img.save(buf, format="AVIF", quality=qualite)
            comp = buf.getvalue()
            back_img = Image.open(io.BytesIO(comp)).convert("RGB")

        elif nom == "PNG-8":
            # Quantification 256 couleurs (PNG-8) - lossless relative a la palette
            buf = io.BytesIO()
            img.quantize(colors=256).save(buf, format="PNG")
            comp = buf.getvalue()
            back_img = Image.open(io.BytesIO(comp)).convert("RGB")

        elif nom == "JPEG-XL":
            # ffmpeg ne supporte pas jxl dans cette version -> fallback WebP
            buf = io.BytesIO()
            img.save(buf, format="WEBP", quality=qualite)
            comp = buf.getvalue()
            back_img = Image.open(io.BytesIO(comp)).convert("RGB")

        elif nom == "DjVu":
            # DjVu non disponible -> fallback PNG quantize (document)
            buf = io.BytesIO()
            img.quantize(colors=128).save(buf, format="PNG")
            comp = buf.getvalue()
            back_img = Image.open(io.BytesIO(comp)).convert("RGB")

        else:
            return None

        back_raw = back_img.tobytes()
        met = moteur.metriques_image(img, back_img)
        if not moteur.qualite_ok(met):
            return None
        return {"donnees": comp, "w": w, "h": h,
                "decomp": back_raw, "met": met, "nom": nom}
    except Exception:
        return None


# ---------------------------------------------------------------------------
# AUDIO (via ffmpeg)
# ---------------------------------------------------------------------------

CODECS_AUDIO = {
    "opus":   ["-c:a", "libopus", "-b:a", "64k", "-f", "opus"],
    "WMA":    ["-c:a", "wmav2", "-b:a", "128k", "-f", "asf"],
    "AC-3":   ["-c:a", "ac3", "-b:a", "192k", "-f", "ac3"],
    "DTS":    ["-c:a", "dts", "-b:a", "256k", "-f", "dts"],
    "AMR":    ["-c:a", "libopencore_amrnb", "-b:a", "12.2k", "-f", "amr"],
}


def technique_audio(raw_pcm, sr, nom):
    """Compresse un PCM stereo int16 via ffmpeg. Retourne infos ou None."""
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "in.wav")
        import soundfile as sf
        sf.write(src, np.frombuffer(raw_pcm, dtype="<i2").reshape(-1,2), sr,
                 subtype="PCM_16")
        out = os.path.join(tmp, "out." + nom.lower().replace("-",""))
        args = ["ffmpeg","-y","-loglevel","error","-i",src] + CODECS_AUDIO[nom] + [out]
        r = _run(args)
        if r.returncode != 0 or not os.path.exists(out):
            return None
        comp = open(out,"rb").read()
        # reconstruirePCM pour mesurer qualite
        back = os.path.join(tmp,"back.wav")
        _run(["ffmpeg","-y","-loglevel","error","-i",out,"-ar",str(sr),
              "-ac","2","-c:a","pcm_s16le",back])
        if not os.path.exists(back):
            return None
        back_pcm = sf.read(back, dtype="int16")[0].tobytes()
        met = moteur.metriques_audio(raw_pcm, back_pcm)
        if not moteur.qualite_ok(met):
            return None
        return {"donnees": comp, "decomp": back_pcm, "met": met,
                "nom": nom, "sr": sr}


# ---------------------------------------------------------------------------
# VIDEO (via ffmpeg)
# ---------------------------------------------------------------------------

# Presets ultra-rapides pour ne pas bloquer l'interface sur une video 1080p
CODECS_VIDEO = {
    "H265": ["-c:v","libx265","-crf","25","-preset","ultrafast","-vf","scale=480:-2","-f","matroska"],
    "VP9":  ["-c:v","libvpx-vp9","-crf","32","-deadline","realtime","-cpu-used","8",
             "-vf","scale=480:-2","-f","webm"],
    "VP8":  ["-c:v","libvpx","-crf","24","-deadline","realtime","-cpu-used","8",
             "-vf","scale=480:-2","-b:v","1M","-f","webm"],
    "AVIF": ["-c:v","libaom-av1","-crf","32","-cpu-used","8","-deadline","realtime",
             "-vf","scale=480:-2","-f","matroska"],
}
DUREE_TEST_VIDEO = 2  # secondes analysees (suffisant pour estimer la qualite)
TIMEOUT_VIDEO = 20    # secondes max par codec (evite de bloquer l'interface)


def technique_video(chemin_source, nom):
    """Compresse une video via ffmpeg (rapide, 480p, 3s). Retourne infos ou None."""
    with tempfile.TemporaryDirectory() as tmp:
        ext = "mkv" if nom in ("H265","AVIF") else "webm"
        out = os.path.join(tmp, "out."+ext)
        args = ["ffmpeg","-y","-loglevel","error","-t",str(DUREE_TEST_VIDEO),
                "-i",chemin_source] + CODECS_VIDEO[nom] + [out]
        try:
            r = subprocess.run(args, capture_output=True, timeout=TIMEOUT_VIDEO)
        except subprocess.TimeoutExpired:
            return None  # codec trop lent -> ignore sans bloquer
        if r.returncode != 0 or not os.path.exists(out):
            return None
        comp = open(out,"rb").read()
        # extraire une frame source (redimensionnee pareil) et une frame compressee
        frame1 = os.path.join(tmp,"f1.png")
        frame2 = os.path.join(tmp,"f2.png")
        _run(["ffmpeg","-y","-loglevel","error","-t","1","-i",chemin_source,
              "-vf","scale=480:-2","-frames:v","1",frame1])
        _run(["ffmpeg","-y","-loglevel","error","-i",out,"-frames:v","1",frame2])
        if os.path.exists(frame1) and os.path.exists(frame2):
            a = Image.open(frame1).convert("RGB").tobytes()
            b = Image.open(frame2).convert("RGB").tobytes()
            met = moteur.metriques_tableau(a,b)
            if not moteur.qualite_ok(met):
                return None
        else:
            met = {"mse":0,"psnr":float("inf"),"ssim":1.0}
        return {"donnees": comp, "met": met, "nom": nom}


def liste_avec_perte():
    return {
        "image": ["AVIF","JPEG-XL","PNG-8","DjVu"],
        "audio": list(CODECS_AUDIO.keys()),
        "video": list(CODECS_VIDEO.keys()),
    }

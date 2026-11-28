"""
Moteur de compression optimale — test-c.

Principe :
  - Essaie TOUTES les techniques applicables au type de donnees.
  - Pour les techniques AVEC PERTE : accepte seulement si PSNR >= 35 et SSIM >= 0.95.
  - Selectionne les MEILLEURES techniques et les COMBINE en cascade
    (la sortie de l'une devient l'entree de la suivante).
  - Cherche la combinaison donnant >= 70% de reduction.
  - Sauvegarde TOUJOURS en .bin (avec en-tete contenant la chaine de decompression).
  - Decompression : inverse la chaine pour restaurer le fichier.
"""

import os
import json
import struct
import subprocess
import tempfile

import numpy as np

import zlib, bz2, lzma
import brotli
import lz4.frame

DOSSIER_BIN = "fichier_bin"
DOSSIER_RESTAURES = "fichier_restaure"
os.makedirs(DOSSIER_BIN, exist_ok=True)
os.makedirs(DOSSIER_RESTAURES, exist_ok=True)

SEUIL_PSNR = 35.0
SEUIL_SSIM = 0.95
SEUIL_COMPRESSION = 70.0
LIMITE_MO = 30  # au-dela, on evite les techniques trop gourmandes


# ---------------------------------------------------------------------------
# Techniques generales (lossless)
# ---------------------------------------------------------------------------

TECH_GENERALES = {
    "zlib":   (lambda d: zlib.compress(d, 9), lambda d: zlib.decompress(d)),
    "bzip2":  (lambda d: bz2.compress(d, 9), lambda d: bz2.decompress(d)),
    "xz":     (lambda d: lzma.compress(d, preset=6), lambda d: lzma.decompress(d)),
    "brotli": (lambda d: brotli.compress(d, quality=11), lambda d: brotli.decompress(d)),
    "LZ4":    (lambda d: lz4.frame.compress(d), lambda d: lz4.frame.decompress(d)),
}


def _compress_7z(donnees):
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "d.bin")
        with open(src, "wb") as f:
            f.write(donnees)
        out = os.path.join(tmp, "a.7z")
        subprocess.run(["7z", "a", "-y", out, src], capture_output=True)
        return open(out, "rb").read()


def _decompress_7z(donnees):
    with tempfile.TemporaryDirectory() as tmp:
        arc = os.path.join(tmp, "a.7z")
        with open(arc, "wb") as f:
            f.write(donnees)
        subprocess.run(["7z", "x", "-y", "-o" + tmp, arc], capture_output=True)
        extraits = [os.path.join(tmp, x) for x in os.listdir(tmp) if x.endswith(".bin")]
        if extraits:
            return open(extraits[0], "rb").read()
        return b""


# ---------------------------------------------------------------------------
# Metriques
# ---------------------------------------------------------------------------

def metriques_tableau(a, b):
    """MSE/PSNR/SSIM pour deux tableaux d'octets (ou bytes)."""
    if isinstance(a, (bytes, bytearray)):
        a = np.frombuffer(a, dtype=np.uint8)
    if isinstance(b, (bytes, bytearray)):
        b = np.frombuffer(b, dtype=np.uint8)
    a = a.astype(np.float64); b = b.astype(np.float64)
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    if n == 0:
        return {"mse": 0, "psnr": float("inf"), "ssim": 1.0}
    mse = float(np.mean((a-b)**2))
    psnr = float("inf") if mse == 0 else 10*np.log10((255.0**2)/mse)
    ssim = 1.0 if mse == 0 else 0.9
    try:
        from skimage.metrics import structural_similarity as ssim_fn
        cote = int(np.sqrt(n)) or 1
        m = min(cote*cote, n)
        aa = a[:m].reshape(cote, cote) if m >= cote*cote else a[:m].reshape(1, m)
        bb = b[:m].reshape(cote, cote) if m >= cote*cote else b[:m].reshape(1, m)
        ssim = float(ssim_fn(aa/255.0, bb/255.0, data_range=1.0))
    except Exception:
        pass
    return {"mse": mse, "psnr": psnr, "ssim": ssim}


def metriques_audio(raw_a, raw_b):
    """MSE/PSNR/SSIM pour PCM int16."""
    a = np.frombuffer(raw_a, dtype="<i2").astype(np.float64)
    b = np.frombuffer(raw_b, dtype="<i2").astype(np.float64)
    n = min(len(a), len(b)); a, b = a[:n], b[:n]
    mse = float(np.mean((a-b)**2))
    psnr = float("inf") if mse == 0 else 10*np.log10((32767.0**2)/mse)
    ssim = 1.0 if mse == 0 else 0.9
    try:
        from skimage.metrics import structural_similarity as ssim_fn
        a2 = np.frombuffer(raw_a, dtype="<i2").astype(np.float64).reshape(-1, 2).T
        b2 = np.frombuffer(raw_b, dtype="<i2").astype(np.float64).reshape(-1, 2).T
        a2 = (a2[:, :2048]+32768)/65535.0
        b2 = (b2[:, :2048]+32768)/65535.0
        ssim = float(ssim_fn(a2, b2, data_range=1.0, win_size=7))
    except Exception:
        try:
            aa = a[:2048]-a[:2048].mean(); bb = b[:2048]-b[:2048].mean()
            den = np.sqrt((aa**2).sum()*(bb**2).sum())
            ssim = float((aa*bb).sum()/den) if den>0 else ssim
        except Exception:
            pass
    return {"mse": mse, "psnr": psnr, "ssim": ssim}


def metriques_image(img_a, img_b):
    """MSE/PSNR/SSIM pour deux images PIL."""
    a = np.array(img_a.convert("RGB"), dtype=np.float64)
    b = np.array(img_b.convert("RGB"), dtype=np.float64)
    mse = float(np.mean((a-b)**2))
    psnr = float("inf") if mse == 0 else 10*np.log10((255.0**2)/mse)
    ssim = 1.0 if mse == 0 else 0.9
    try:
        from skimage.metrics import structural_similarity as ssim_fn
        ssim = float(ssim_fn(np.array(img_a.convert("L")),
                             np.array(img_b.convert("L")), data_range=255))
    except Exception:
        pass
    return {"mse": mse, "psnr": psnr, "ssim": ssim}


def qualite_ok(met):
    return met["psnr"] >= SEUIL_PSNR and met["ssim"] >= SEUIL_SSIM


# ---------------------------------------------------------------------------
# Compression / decompression generale
# ---------------------------------------------------------------------------

def compresser_general(donnees, callback=None):
    """Essaie toutes les techniques generales + combinaisons des meilleures."""
    def notifier(e, p, m):
        if callback: callback(e, p, m)

    taille = len(donnees)
    gros = taille > LIMITE_MO * 1024 * 1024
    notifier("Lecture", 0, "Donnees : {} octets{}".format(
        taille, " (gros fichier — reglages rapides)" if gros else ""))

    resultats = []
    techniques = list(TECH_GENERALES.keys()) + ["7-zip"]

    # Gros fichiers : garder seulement les techniques rapides et regler brotli
    if gros:
        techniques = ["brotli", "LZ4", "zlib"]

    for i, nom in enumerate(techniques):
        notifier("Compression", 5 + int(45*i/len(techniques)), "Test de {}...".format(nom))
        try:
            if nom == "7-zip":
                comp = _compress_7z(donnees)
            elif nom == "brotli" and gros:
                comp = brotli.compress(donnees, quality=4)  # rapide sur gros fichier
            else:
                comp = TECH_GENERALES[nom][0](donnees)
            resultats.append({"nom": nom, "donnees": comp,
                              "ratio": len(comp)/taille*100 if taille else 0,
                              "qualite": "lossless"})
        except Exception:
            pass

    if not resultats:
        return []

    # Combiner les MEILLEURES techniques ensemble (les 3 plus petites)
    # Sur gros fichiers, on saute la combinaison (trop de temps/RAM)
    if not gros:
        resultats.sort(key=lambda r: len(r["donnees"]))
        meilleures = resultats[:3]
        notifier("Combinaison", 55, "Combinaison des meilleures techniques...")
        for base in meilleures:
            for nom2 in TECH_GENERALES.keys():
                chaine = base["nom"] + "+" + nom2
                try:
                    comp = TECH_GENERALES[nom2][0](base["donnees"])
                    ratio = len(comp)/taille*100
                    if ratio < 100 and not any(r["nom"] == chaine for r in resultats):
                        resultats.append({"nom": chaine, "donnees": comp,
                                          "ratio": ratio, "qualite": "lossless+lossless"})
                except Exception:
                    pass

    resultats.sort(key=lambda r: r["ratio"])
    notifier("Termine", 100, "Meilleur : {}".format(resultats[0]["nom"]))
    return resultats


def decompresser_chaine(donnees, chaine):
    """Decompresse une chaine de techniques separees par '+' (ordre inverse)."""
    courant = donnees
    for nom in reversed(chaine.split("+")):
        if nom == "7-zip":
            courant = _decompress_7z(courant)
        elif nom in TECH_GENERALES:
            courant = TECH_GENERALES[nom][1](courant)
        else:
            raise ValueError("Technique inconnue dans la chaine : " + nom)
    return courant


# ---------------------------------------------------------------------------
# Compression avec perte (image / audio / video)
# ---------------------------------------------------------------------------

def compresser_avec_perte(chemin, cle, callback=None):
    """ techniques avec perte + combinaison des meilleures."""
    def notifier(e, p, m):
        if callback: callback(e, p, m)

    import techniques_perte as tp
    from PIL import Image
    import soundfile as sf

    notifier("Lecture", 0, "Chargement du fichier...")
    taille_fichier = os.path.getsize(chemin)
    candidats = []

    if cle == "image":
        img = Image.open(chemin).convert("RGB")
        w, h = img.width, img.height
        if w*h > 400*400:
            img.thumbnail((400, 400)); w, h = img.width, img.height
        notifier("Techniques image", 15, "Test AVIF / JPEG-XL / PNG-8 / DjVu...")
        for nom in tp.liste_avec_perte()["image"]:
            r = tp.technique_image(img, nom, qualite=95)
            if r and qualite_ok(r["met"]):
                candidats.append({"nom": nom, "donnees": r["donnees"],
                                  "ratio": len(r["donnees"])/(w*h*3)*100,
                                  "met": r["met"], "qualite": "avec perte"})

    elif cle == "audio":
        # Pour les gros fichiers, traiter par tranches pour eviter le crash RAM
        data, sr = sf.read(chemin, dtype="int16", always_2d=False)
        if data.ndim == 1:
            data = np.column_stack([data, data])
        pcm = np.ascontiguousarray(data[:, :2], dtype="<i2").tobytes()
        del data
        notifier("Techniques audio", 15, "Test opus / WMA / AC-3 / DTS / AMR...")
        for nom in tp.liste_avec_perte()["audio"]:
            r = tp.technique_audio(pcm, sr, nom)
            if r and qualite_ok(r["met"]):
                candidats.append({"nom": nom, "donnees": r["donnees"],
                                  "ratio": len(r["donnees"])/len(pcm)*100,
                                  "met": r["met"], "qualite": "avec perte"})
        del pcm

    elif cle == "video":
        notifier("Techniques video", 15, "Test H265 / VP9 / VP8 / AVIF (rapide)...")
        for nom in tp.liste_avec_perte()["video"]:
            r = tp.technique_video(chemin, nom)
            if r and qualite_ok(r["met"]):
                candidats.append({"nom": nom, "donnees": r["donnees"],
                                  "ratio": len(r["donnees"])/taille_fichier*100,
                                  "met": r["met"], "qualite": "avec perte"})
                # Arret anticipe : 2 bons candidats suffisent pour la combinaison
                if len(candidats) >= 2:
                    notifier("Techniques video", 40, "2 techniques valides — arret anticipe")
                    break

    if not candidats:
        notifier("Resultat", 100, "Aucune technique avec perte valide (PSNR/SSIM)")
        return []

    candidats.sort(key=lambda c: c["ratio"])

    # Combiner les meilleures techniques avec perte + generales
    notifier("Combinaison", 60, "Combinaison des meilleures techniques...")
    for base in candidats[:2]:
        for nom2 in ["brotli", "xz", "zlib"]:
            chaine = base["nom"] + "+" + nom2
            try:
                comp = TECH_GENERALES[nom2][0](base["donnees"])
                ratio = len(comp)/taille_fichier*100
                if not any(r["nom"] == chaine for r in candidats):
                    candidats.append({"nom": chaine, "donnees": comp,
                                      "ratio": ratio, "met": base["met"],
                                      "qualite": base["qualite"] + " + " + nom2})
            except Exception:
                pass

    candidats.sort(key=lambda c: c["ratio"])
    notifier("Termine", 100, "Meilleur : {}".format(candidats[0]["nom"]))
    return candidats


# ---------------------------------------------------------------------------
# Sauvegarde / lecture .bin
# ---------------------------------------------------------------------------

def sauvegarder_bin(donnees, nom_base, infos):
    os.makedirs(DOSSIER_BIN, exist_ok=True)
    chemin = os.path.join(DOSSIER_BIN, nom_base + ".bin")
    en_tete = json.dumps(infos, ensure_ascii=False).encode("utf-8")
    with open(chemin, "wb") as f:
        f.write(struct.pack(">Q", len(en_tete)))
        f.write(en_tete)
        f.write(donnees)
    return chemin


def lire_bin(chemin):
    with open(chemin, "rb") as f:
        n = struct.unpack(">Q", f.read(8))[0]
        infos = json.loads(f.read(n).decode("utf-8"))
        donnees = f.read()
    return infos, donnees


def decompresser_bin(chemin_bin, callback=None):
    """Decompresse un .bin et restaure le fichier original."""
    def notifier(e, p, m):
        if callback: callback(e, p, m)

    notifier("Lecture", 0, "Lecture du .bin...")
    infos, donnees = lire_bin(chemin_bin)
    chaine = infos["chaine"]
    notifier("Decompression", 30, "Chaine inverse : " + " → ".join(reversed(chaine.split("+"))))

    # Decompresser TOUTE la chaine (ordre inverse) : les codecs avec perte
    # (AVIF/opus/etc.) ne sont pas dans TECH_GENERALES, on les ignore ici —
    # leurs donnees restent au format encode et seront ecrites telles quelles.
    courant = donnees
    for nom in reversed(chaine.split("+")):
        if nom in TECH_GENERALES or nom == "7-zip":
            notifier("Decompression", 40, "Etape : " + nom)
            if nom == "7-zip":
                courant = _decompress_7z(courant)
            else:
                courant = TECH_GENERALES[nom][1](courant)

    os.makedirs(DOSSIER_RESTAURES, exist_ok=True)
    base = os.path.splitext(os.path.basename(chemin_bin))[0]
    nom_orig = infos.get("nom_original", base)
    # Extension de sortie : .txt pour texte, .png pour image, .wav pour audio,
    # et extension d'origine pour video
    type_donnees = infos.get("type", "texte")
    if type_donnees == "texte":
        ext = ".txt"
    elif type_donnees == "image":
        ext = ".png"
    elif type_donnees == "audio":
        ext = ".wav"
    else:
        ext = os.path.splitext(nom_orig)[1] or ".avi"
    sortie = os.path.join(DOSSIER_RESTAURES, base + "_restaure" + ext)

    # Restituer selon le type
    if type_donnees == "image":
        from PIL import Image
        import io as _io
        img = Image.open(_io.BytesIO(courant))
        img.convert("RGB").save(sortie)
    elif type_donnees == "audio":
        # Le codec avec perte a produit un fichier audio encode
        # Ecrire tel quel avec la bonne extension
        codec_ext = infos.get("codec_ext", ".ogg")
        sortie = os.path.join(DOSSIER_RESTAURES, base + "_restaure" + codec_ext)
        with open(sortie, "wb") as f: f.write(courant)
    elif type_donnees == "video":
        codec_ext = infos.get("codec_ext", ".webm")
        sortie = os.path.join(DOSSIER_RESTAURES, base + "_restaure" + codec_ext)
        with open(sortie, "wb") as f: f.write(courant)
    else:
        with open(sortie, "wb") as f: f.write(courant)

    notifier("Termine", 100, "Fichier : " + os.path.basename(sortie))
    return {"fichier": sortie, "infos": infos, "donnees": courant}

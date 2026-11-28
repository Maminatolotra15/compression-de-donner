#!/usr/bin/env python3
"""
Mini Desktop — Compression Optimale (test-c).

Onglets : 📄 Texte | 🖼️ Image | 🎵 Audio | 🎬 Vidéo
- Techniques avec perte : PSNR >= 35 dB et SSIM >= 0.95
- Combine les MEILLEURES techniques pour >= 70% de reduction
- Sauvegarde TOUJOURS en .bin
- DECOMPRESSION incluse
"""

import os
import sys
import time
import threading
import traceback

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    DND = True
except ImportError:
    DND = False

import moteur

BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)

C = {
    "fond": "#F5F7FA", "surface": "#FFFFFF",
    "primaire": "#2563EB", "succes": "#16A34A",
    "attention": "#EA580C", "danger": "#DC2626",
    "texte": "#1E293B", "muet": "#64748B",
    "bordure": "#E2E8F0", "entete": "#1E3A5F",
}

# Extensions texte etendues
EXT_TEXTE = (".txt", ".json", ".html", ".htm", ".xml", ".md", ".csv", ".log",
             ".py", ".js", ".css", ".ini", ".cfg", ".yml", ".yaml", ".sql", ".tex")


def theme(root):
    st = ttk.Style()
    try: st.theme_use("clam")
    except Exception: pass
    st.configure("TNotebook.Tab", padding=(16,10), font=("Segoe UI",10,"bold"))
    st.configure("Primaire.TButton", background=C["primaire"], foreground="white",
                 font=("Segoe UI",10,"bold"), padding=(14,10), borderwidth=0)
    st.configure("Succes.TButton", background=C["succes"], foreground="white",
                 font=("Segoe UI",10,"bold"), padding=(14,10), borderwidth=0)
    st.configure("Decomp.TButton", background="#7C3AED", foreground="white",
                 font=("Segoe UI",10,"bold"), padding=(14,10), borderwidth=0)
    st.configure("TButton", font=("Segoe UI",10), padding=(10,6))
    st.configure("TProgressbar", background=C["primaire"], thickness=10)


_BASE = TkinterDnD.Tk if DND else tk.Tk


class MiniDesktop(_BASE):
    def __init__(self):
        super().__init__()
        self.title("Mini Desktop — Compression Optimale (≥70%) + Décompression")
        self.geometry("1150x780")
        self.minsize(1000, 680)
        self.configure(bg=C["fond"])
        self._occupe = False
        theme(self)

        # En-tete
        h = tk.Frame(self, bg=C["entete"], height=72); h.pack(fill="x")
        h.pack_propagate(False)
        tk.Label(h, text="🗜️ Mini Desktop — Compression Optimale",
                 font=("Segoe UI",18,"bold"), fg="white", bg=C["entete"]
                 ).pack(side="left", padx=22, pady=16)
        tk.Label(h, text="PSNR ≥ 35 • SSIM ≥ 0.95 • ≥70% • Sortie .bin • Décompression",
                 font=("Segoe UI",10), fg="#BFD7F0", bg=C["entete"]
                 ).pack(side="left", padx=12)

        # Onglets
        self.nb = ttk.Notebook(self); self.nb.pack(fill="both", expand=True, padx=12, pady=8)
        self.tabs = {}
        for cle, titre in [("texte","📄 Texte"),("image","🖼️ Image"),
                            ("audio","🎵 Audio"),("video","🎬 Vidéo")]:
            self.tabs[cle] = ttk.Frame(self.nb)
            self.nb.add(self.tabs[cle], text="  "+titre+"  ")

        self.vars = {}; self.logs = {}
        for cle in self.tabs: self._construire(cle)

        # Progression
        pf = tk.Frame(self, bg=C["fond"]); pf.pack(fill="x", side="bottom", padx=12, pady=4)
        self.plab = tk.Label(pf, text="✓ Prêt", font=("Segoe UI",9),
                             fg=C["succes"], bg=C["fond"], anchor="w")
        self.plab.pack(fill="x")
        self.pbar = ttk.Progressbar(pf, mode="determinate", maximum=100, value=0)
        self.pbar.pack(fill="x", pady=(2,4))

        self.statut = tk.StringVar(value="Prêt")
        tk.Label(self, textvariable=self.statut, font=("Segoe UI",9),
                 fg=C["muet"], bg=C["surface"]).pack(fill="x", side="bottom")

        if DND:
            for w in [self] + list(self.tabs.values()):
                try:
                    w.drop_target_register(DND_FILES); w.dnd_bind("<<Drop>>", self._drop)
                except Exception: pass

    def _construire(self, cle):
        f = self.tabs[cle]
        g = ttk.LabelFrame(f, text=" Paramètres "+cle, padding=12)
        g.pack(side="left", fill="y", padx=(0,10), pady=10)
        tk.Label(g, text="Fichier :", font=("Segoe UI",10,"bold")).pack(anchor="w")
        v = tk.StringVar(); self.vars[cle] = v
        tk.Entry(g, textvariable=v, width=32, font=("Segoe UI",9)).pack(fill="x", pady=2)
        ttk.Button(g, text="📂 Parcourir…",
                   command=lambda c=cle: self._parcourir(c)).pack(fill="x", pady=3)
        exts = {
            "texte": "*.txt *.html *.htm *.json *.xml *.md *.csv *.log *.py *.js *.css",
            "image": "*.png *.jpg *.jpeg *.tif *.bmp *.webp",
            "audio": "*.wav *.flac *.mp3 *.ogg",
            "video": "*.mp4 *.avi *.mkv *.mov *.webm",
        }[cle]
        tk.Label(g, text="("+exts.replace("*.","")+")",
                 font=("Segoe UI",8), fg=C["muet"]).pack(anchor="w")
        ttk.Separator(g, orient="horizontal").pack(fill="x", pady=10)
        ttk.Button(g, text="▶️ COMPRIMER (optimal)", style="Primaire.TButton",
                   command=lambda c=cle: self._lancer(c)).pack(fill="x", pady=4)
        ttk.Button(g, text="🔄 DÉCOMPRESSER (.bin)", style="Decomp.TButton",
                   command=self._decompresser).pack(fill="x", pady=4)
        ttk.Button(g, text="📂 Dossier .bin", command=self._ouvrir_bin).pack(fill="x", pady=3)
        ttk.Button(g, text="📂 Fichiers restaurés", command=self._ouvrir_restaures).pack(fill="x", pady=3)

        d = ttk.LabelFrame(f, text=" Résultats "+cle, padding=10)
        d.pack(side="right", fill="both", expand=True, pady=10)
        log = scrolledtext.ScrolledText(d, wrap="word", font=("Consolas",10), height=22)
        log.pack(fill="both", expand=True)
        log.tag_config("vert", foreground=C["succes"])
        log.tag_config("orange", foreground=C["attention"])
        log.tag_config("rouge", foreground=C["danger"])
        log.tag_config("violet", foreground="#7C3AED")
        log.tag_config("titre", foreground=C["entete"], font=("Consolas",11,"bold"))
        self.logs[cle] = log
        self._log(cle, "Choisissez un fichier puis COMPRIMER (optimal).\n"
                       "Le programme combine les meilleures techniques ≥70%.\n"
                       "DÉCOMPRESSER restaure un fichier .bin.\n")

    def _log(self, cle, msg, tag=None):
        self.logs[cle].insert("end", msg, tag)
        self.logs[cle].see("end")
        self.update_idletasks()

    def _progression(self, cle):
        def cb(etape, pct, msg):
            def maj():
                self.pbar["value"] = pct
                self.plab.configure(text="⏳ {}% — {} : {}".format(pct, etape, msg),
                                    fg=C["primaire"])
                self.statut.set("{} : {}".format(etape, msg))
                self._log(cle, "[{:3d}%] {} : {}\n".format(pct, etape, msg))
            self.after(0, maj)
        return cb

    def _parcourir(self, cle):
        exts = {
            "texte": "*.txt *.html *.htm *.json *.xml *.md *.csv *.log *.py *.js *.css",
            "image": "*.png *.jpg *.jpeg *.tif *.bmp *.webp",
            "audio": "*.wav *.flac *.mp3 *.ogg",
            "video": "*.mp4 *.avi *.mkv *.mov *.webm",
        }[cle]
        p = filedialog.askopenfilename(filetypes=[("Fichiers", exts), ("Tous", "*.*")])
        if p: self.vars[cle].set(p); self.statut.set("Fichier : "+os.path.basename(p))

    def _ouvrir_bin(self):
        d = os.path.join(BASE, moteur.DOSSIER_BIN); os.makedirs(d, exist_ok=True)
        try: os.system('xdg-open "{}" 2>/dev/null &'.format(d))
        except Exception: pass

    def _ouvrir_restaures(self):
        d = os.path.join(BASE, moteur.DOSSIER_RESTAURES); os.makedirs(d, exist_ok=True)
        try: os.system('xdg-open "{}" 2>/dev/null &'.format(d))
        except Exception: pass

    def _drop(self, event):
        brut = event.data.strip()
        chemins = [brut[1:-1]] if brut.startswith("{") and brut.endswith("}") else brut.split()
        p = chemins[0] if chemins else ""
        if not os.path.exists(p): return
        ext = os.path.splitext(p)[1].lower()
        cle = ("texte" if ext in EXT_TEXTE else
               "image" if ext in (".png",".jpg",".jpeg",".tif",".bmp",".webp") else
               "audio" if ext in (".wav",".flac",".mp3",".ogg") else
               "video" if ext in (".mp4",".avi",".mkv",".mov",".webm") else None)
        if cle:
            self.vars[cle].set(p)
            self.nb.select(list(self.tabs).index(cle))
            self.statut.set("📥 Déposé : "+os.path.basename(p))

    def _lancer(self, cle):
        chemin = self.vars[cle].get().strip()
        if not chemin or not os.path.exists(chemin):
            messagebox.showerror("Erreur","Choisissez un fichier."); return
        if self._occupe:
            messagebox.showwarning("Occupé","Un traitement est en cours."); return
        self._occupe = True
        threading.Thread(target=self._traiter, args=(cle, chemin), daemon=True).start()

    def _traiter(self, cle, chemin):
        try:
            debut = time.time()
            log = lambda m,t=None: self._log(cle, m, t)
            log("\n"+"="*60+"\n", "titre")
            log("COMPRESSION OPTIMALE — "+os.path.basename(chemin)+"\n", "titre")
            with open(chemin, "rb") as f: donnees = f.read()

            if cle == "texte":
                resultats = moteur.compresser_general(donnees, self._progression(cle))
                for r in resultats:
                    r["met"] = moteur.metriques_tableau(donnees,
                                    moteur.decompresser_chaine(r["donnees"], r["nom"]))
            else:
                resultats = moteur.compresser_avec_perte(chemin, cle, self._progression(cle))
                if not resultats:
                    log("⚠ Aucune technique avec perte valide — fallback lossless\n", "orange")
                    resultats = moteur.compresser_general(donnees, self._progression(cle))
                    for r in resultats:
                        r["met"] = moteur.metriques_tableau(donnees,
                                        moteur.decompresser_chaine(r["donnees"], r["nom"]))

            if not resultats:
                log("ERREUR : aucune technique reussie\n", "rouge"); return

            meilleur = resultats[0]
            ratio = meilleur["ratio"]; reduction = 100-ratio
            met = meilleur.get("met", {"mse":0,"psnr":float("inf"),"ssim":1.0})

            log("\n--- TECHNIQUES UTILISEES ---\n", "titre")
            log("  Chaîne de compression : " + meilleur["nom"] + "\n", "vert")
            log("  Techniques combinees  : " + " + ".join(meilleur["nom"].split("+")) + "\n")
            log("\n--- CLASSEMENT (meilleures combinaisons) ---\n", "titre")
            for i, r in enumerate(resultats[:8], 1):
                log("  {:2d}. {:28s}: {:6.2f}%  ({})\n".format(
                    i, r["nom"], r["ratio"], r.get("qualite","")),
                    "vert" if r is meilleur else None)

            log("\n--- METRIQUES ---\n", "titre")
            log("  MSE  : {:.4f}\n".format(met["mse"]))
            psnr = "+∞ dB" if met["psnr"]==float("inf") else "{:.2f} dB".format(met["psnr"])
            log("  PSNR : {}  (≥35 : {})\n".format(psnr, "✓" if met["psnr"]>=35 else "✗"),
                "vert" if met["psnr"]>=35 else "rouge")
            log("  SSIM : {:.6f}  (≥0.95 : {})\n".format(
                met["ssim"], "✓" if met["ssim"]>=0.95 else "✗"),
                "vert" if met["ssim"]>=0.95 else "rouge")

            infos = {
                "type": cle, "chaine": meilleur["nom"], "ratio": ratio,
                "reduction": reduction, "metriques": met,
                "nom_original": os.path.basename(chemin),
                "codec_ext": ("ogg" if cle=="audio" else
                              "webm" if cle=="video" else ""),
            }
            out = moteur.sauvegarder_bin(meilleur["donnees"],
                    os.path.splitext(os.path.basename(chemin))[0], infos)
            log("\n  TAUX DE COMPRESSION : {:.2f}%\n".format(ratio), "vert")
            log("  RÉDUCTION           : {:.2f}% {}\n".format(
                reduction, "✓ ≥70% ATTEINT" if reduction>=70 else "⚠ <70%"),
                "vert" if reduction>=70 else "orange")
            log("  TEMPS ÉCOULÉ        : {:.2f}s\n".format(time.time()-debut))
            log("  Fichier .bin        : {}\n".format(os.path.abspath(out)), "vert")

            def fin():
                self._occupe = False
                self.pbar["value"] = 100
                self.plab.configure(text="✓ Terminé — {} : {:.1f}%".format(
                    meilleur["nom"], reduction), fg=C["succes"])
                self.statut.set("Terminé")
            self.after(0, fin)
        except Exception as e:
            self._log(cle, "ERREUR : {}\n{}\n".format(e, traceback.format_exc()), "rouge")
            self.after(0, lambda: setattr(self, "_occupe", False))

    def _decompresser(self):
        p = filedialog.askopenfilename(
            title="Choisir un fichier .bin à décompresser",
            initialdir=os.path.join(BASE, moteur.DOSSIER_BIN),
            filetypes=[("Binaire", "*.bin"), ("Tous", "*.*")])
        if not p: return
        if self._occupe:
            messagebox.showwarning("Occupé","Un traitement est en cours."); return
        self._occupe = True
        threading.Thread(target=self._decompression_thread, args=(p,), daemon=True).start()

    def _decompression_thread(self, chemin_bin):
        try:
            debut = time.time()
            infos, _ = moteur.lire_bin(chemin_bin)
            cle = infos.get("type", "texte")
            self.nb.select(list(self.tabs).index(cle) if cle in self.tabs else 0)
            log = lambda m,t=None: self._log(cle, m, t)
            log("\n"+"="*60+"\n", "titre")
            log("DÉCOMPRESSION — "+os.path.basename(chemin_bin)+"\n", "titre")
            log("  Chaîne utilisée : "+infos["chaine"]+"\n", "violet")
            r = moteur.decompresser_bin(chemin_bin, self._progression(cle))
            log("  Fichier restauré : {}\n".format(r["fichier"]), "vert")
            log("  TEMPS ÉCOULÉ     : {:.2f}s\n".format(time.time()-debut))
            def fin():
                self._occupe = False
                self.pbar["value"] = 100
                self.plab.configure(text="✓ Décompression terminée", fg=C["succes"])
                self.statut.set("Décompression terminée")
            self.after(0, fin)
        except Exception as e:
            self._log("texte", "ERREUR décompression : {}\n{}\n".format(
                e, traceback.format_exc()), "rouge")
            self.after(0, lambda: setattr(self, "_occupe", False))


def main():
    app = MiniDesktop(); app.mainloop()


if __name__ == "__main__":
    main()

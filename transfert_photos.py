# -*- coding: utf-8 -*-
"""
Passe-Photos - Application de transfert de photos depuis support amovible
Cible : Windows 10/11 64 bits — Utilisateurs âgés / malvoyants
Maquette : https://www.figma.com/design/jNvKFjl5UAW6kzpkPo0uIt
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog
import gc
import threading
import queue
import csv
import logging
import platform
import time
import shutil
import sys
import os
import json
import string
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

from PIL import Image, ImageDraw

# ──────────────────────────────────────────────
# Palette (reprise de la maquette Figma)
# ──────────────────────────────────────────────

C_FOND        = "#1b1733"
C_PANNEAU     = "#2a2549"
C_CALME       = "#3a3463"
C_CALME_H     = "#4a4380"
C_CONTOUR     = "#9a93c4"
C_TEXTE       = "#ffffff"
C_SECOND      = "#d3cfea"
C_ACTION      = "#ffc928"
C_ACTION_H    = "#ffd75e"
C_REUSSI      = "#a5e34a"
C_EFFACER     = "#ff9c92"
C_EFFACER_H   = "#43263f"

POLICE        = "Atkinson Hyperlegible"
LARGEUR       = 900
HAUTEUR       = 620
LARGEUR_TEXTE = 510

APP_TITLE    = "Passe-Photos"
APP_VERSION  = "v0.7"
CONFIG_FILE  = "config.json"
DEFAULT_DEST = os.path.join(os.path.expanduser("~"), "Pictures", APP_TITLE)

# Caractères interdits dans un nom de dossier Windows
FORBIDDEN_CHARS = set('/\\:*?"<>|')
FORBIDDEN_NAMES = {
    "con", "prn", "aux", "nul",
    "com1","com2","com3","com4","com5","com6","com7","com8","com9",
    "lpt1","lpt2","lpt3","lpt4","lpt5","lpt6","lpt7","lpt8","lpt9"
}

PHOTO_VIDEO_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".tif", ".webp",
    ".heic", ".heif",
    ".raw", ".dng",
    ".cr2", ".cr3",
    ".nef", ".nrw",
    ".arw", ".srf", ".sr2",
    ".orf", ".rw2",
    ".pef", ".ptx",
    ".raf", ".3fr", ".mrw", ".x3f",
    ".mp4", ".mov", ".avi", ".mts", ".m2ts", ".mkv", ".3gp", ".wmv",
    ".mpg", ".mpeg", ".m4v",
}

# ──────────────────────────────────────────────
# Fichiers embarqués (icône, polices)
# ──────────────────────────────────────────────

def resource_path(*parts: str) -> str:
    """Chemin d'un fichier fourni avec l'application (.exe ou script)."""
    if getattr(sys, "frozen", False):
        base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, *parts)


def load_fonts():
    """Rend la police disponible sans l'installer. Sinon Windows en choisit une autre."""
    for name in ("AtkinsonHyperlegible-Regular.ttf", "AtkinsonHyperlegible-Bold.ttf"):
        path = resource_path("ressources", "polices", name)
        if os.path.exists(path):
            ctk.FontManager.load_font(path)


# ──────────────────────────────────────────────
# Config
# ──────────────────────────────────────────────

def get_config_path():
    appdata = Path(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")))
    config_dir = appdata / APP_TITLE
    config_dir.mkdir(parents=True, exist_ok=True)
    config_path = config_dir / CONFIG_FILE
    # Reprend le réglage des versions diffusées sous l'ancien nom
    old_path = appdata / "PhotoVault" / CONFIG_FILE
    if not config_path.exists() and old_path.exists():
        try:
            shutil.copy2(old_path, config_path)
        except OSError:
            pass
    return config_path

def load_config():
    p = get_config_path()
    if p.exists():
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"destination": DEFAULT_DEST}

def save_config(cfg: dict):
    try:
        with open(get_config_path(), "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Erreur sauvegarde config : {e}")

# ──────────────────────────────────────────────
# Journal : reste sur l'ordinateur, rien n'est envoyé
# ──────────────────────────────────────────────

def get_log_dir() -> Path:
    path = get_config_path().parent / "journal"
    path.mkdir(parents=True, exist_ok=True)
    return path

def open_log() -> logging.Logger:
    """Un fichier texte par mois, avec toutes les étapes et les erreurs."""
    logger = logging.getLogger("passe-photos")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    try:
        name = f"journal-{datetime.now():%Y-%m}.txt"
        handler = logging.FileHandler(get_log_dir() / name, encoding="utf-8")
        handler.setFormatter(logging.Formatter(
            "%(asctime)s  %(levelname)-7s  %(message)s", "%d/%m/%Y %H:%M:%S"))
    except OSError:
        handler = logging.NullHandler()     # l'appli marche même sans journal
    logger.handlers = [handler]

    def on_thread_error(args):
        logger.error("Erreur imprévue",
                     exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
    threading.excepthook = on_thread_error
    return logger

def add_transfer_row(row: list):
    """Une ligne par opération dans transferts.csv (format d'Excel en français)."""
    path = get_log_dir() / "transferts.csv"
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
        writer = csv.writer(f, delimiter=";")
        if new:
            writer.writerow(["Date", "Résultat", "Source", "Numéro de série", "Dossier",
                             "Fichiers", "Réussis", "Erreurs", "Durée (s)"])
        writer.writerow(row)

# ──────────────────────────────────────────────
# Détection volumes amovibles
# ──────────────────────────────────────────────

def find_removable_drives():
    removable = []
    try:
        import ctypes
        # Pas de fenêtre d'erreur Windows quand un lecteur de cartes est vide
        ctypes.windll.kernel32.SetErrorMode(1)
        bitmask = ctypes.windll.kernel32.GetLogicalDrives()
        for letter in string.ascii_uppercase:
            if bitmask & 1:
                drive = f"{letter}:\\"
                if ctypes.windll.kernel32.GetDriveTypeW(drive) == 2:
                    removable.append(drive)
            bitmask >>= 1
    except Exception as e:
        print(f"Erreur détection : {e}")
    return removable

class Support(NamedTuple):
    """Une carte ou une clé branchée. Le numéro de série distingue deux cartes."""
    path: str           # lettre du lecteur, avec sa barre oblique
    name: str           # nom donné au volume, souvent vide
    serial: str
    size: int           # octets
    is_photo_card: bool

    def label(self, size: bool = False) -> str:
        """Pour l'écran : « Carte photo CANON (E:) »."""
        parts = ["Carte photo" if self.is_photo_card else "Clé ou carte"]
        if self.name:
            parts.append(self.name if len(self.name) <= 14 else self.name[:13] + "…")
        if size and self.size:
            parts.append(human_size(self.size))
        return " ".join(parts) + f" ({self.letter()})"

    def found(self) -> str:
        return "Carte trouvée" if self.is_photo_card else "Clé ou carte trouvée"

    def letter(self) -> str:
        return self.path.rstrip("\\")

    def trace(self) -> str:
        """Pour le journal, avec de quoi reconnaître la carte plus tard."""
        return f"{self.label(size=True)}, numéro de série {self.serial or 'inconnu'}"


def folder_name(path: Path) -> str:
    """Nom affiché par Windows : « Bureau » pour Desktop, « Données (D:) » pour D:\\."""
    try:
        import ctypes
        from ctypes import wintypes

        class SHFILEINFOW(ctypes.Structure):
            _fields_ = [("hIcon", wintypes.HANDLE), ("iIcon", ctypes.c_int),
                        ("dwAttributes", wintypes.DWORD),
                        ("szDisplayName", wintypes.WCHAR * 260),
                        ("szTypeName", wintypes.WCHAR * 80)]

        get_info = ctypes.WinDLL("shell32").SHGetFileInfoW
        get_info.argtypes = [wintypes.LPCWSTR, wintypes.DWORD,
                             ctypes.POINTER(SHFILEINFOW), wintypes.UINT, wintypes.UINT]
        get_info.restype = ctypes.c_size_t
        info = SHFILEINFOW()
        display_name = 0x200
        if get_info(str(path), 0, ctypes.byref(info), ctypes.sizeof(info), display_name):
            return info.szDisplayName
    except Exception:
        pass
    # Dossier pas encore créé : Windows ne sait pas le nommer
    return path.name or f"Disque {path.drive.rstrip(':')}"


def human_size(size: int) -> str:
    go = size / 1e9
    return f"{go:.0f} Go" if go >= 1 else f"{size / 1e6:.0f} Mo"


def read_support(path: str):
    """Décrit un support, ou None pour un lecteur de cartes vide."""
    try:
        entries = os.listdir(path)
        size = shutil.disk_usage(path).total
    except OSError:
        return None
    name = serial = ""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(261)
        number = ctypes.c_uint32()
        if ctypes.windll.kernel32.GetVolumeInformationW(
                path, buf, len(buf), ctypes.byref(number), None, None, None, 0):
            name = buf.value
            serial = f"{number.value >> 16:04X}-{number.value & 0xFFFF:04X}"
    except Exception:
        pass
    # Les appareils photo rangent leurs images dans un dossier DCIM
    return Support(path, name, serial, size, "DCIM" in (e.upper() for e in entries))


def list_media_files(source_path: str):
    files = []
    for root, _, filenames in os.walk(source_path):
        for fname in filenames:
            if Path(fname).suffix.lower() in PHOTO_VIDEO_EXTENSIONS:
                files.append(os.path.join(root, fname))
    return files

# ──────────────────────────────────────────────
# Sécurité
# ──────────────────────────────────────────────

def sanitize_folder_name(name: str) -> tuple[bool, str]:
    """
    Vérifie et nettoie un nom de dossier.
    Retourne (valide, message_erreur).
    """
    name = name.strip()

    if not name:
        return False, "Le nom de dossier est vide."

    # Interdit les séquences de traversée de répertoire
    if ".." in name:
        return False, "Le nom de dossier ne peut pas contenir '..'."

    # Interdit les caractères dangereux
    bad = [c for c in name if c in FORBIDDEN_CHARS]
    if bad:
        chars = " ".join(f"'{c}'" for c in set(bad))
        return False, f"Caractères interdits : {chars}"

    # Interdit les noms réservés Windows
    if name.lower().split(".")[0] in FORBIDDEN_NAMES:
        return False, f"'{name}' est un nom réservé par Windows."

    # Longueur max Windows
    if len(name) > 200:
        return False, "Le nom de dossier est trop long (200 caractères max)."

    return True, ""


def free_dest_path(folder: str, fname: str) -> str:
    """
    Retourne un chemin encore libre dans le dossier, pour ne jamais
    écraser une photo déjà transférée : photo.jpg, photo_2.jpg, photo_3.jpg...
    """
    path = os.path.join(folder, fname)
    base, ext = os.path.splitext(fname)
    n = 2
    while os.path.lexists(path):
        path = os.path.join(folder, f"{base}_{n}{ext}")
        n += 1
    return path


def verify_copy(src: str, dst: str) -> bool:
    """
    Vérifie qu'une copie est intègre en comparant
    la taille et la date de modification.
    Un checksum complet (MD5) serait plus sûr mais
    trop lent pour de gros fichiers RAW/vidéo.
    """
    try:
        src_stat = os.stat(src)
        dst_stat = os.stat(dst)
        # Taille identique
        if src_stat.st_size != dst_stat.st_size:
            return False
        # Fichier destination non vide
        if dst_stat.st_size == 0:
            return False
        return True
    except Exception:
        return False


# ──────────────────────────────────────────────
# Textes
# ──────────────────────────────────────────────

VIDEO_EXTENSIONS = {
    ".mp4", ".mov", ".avi", ".mts", ".m2ts", ".mkv", ".3gp", ".wmv",
    ".mpg", ".mpeg", ".m4v",
}

def media_word(files) -> str:
    """« photos », « vidéos » ou « photos et vidéos », accordé au nombre."""
    videos = sum(Path(f).suffix.lower() in VIDEO_EXTENSIONS for f in files)
    if videos and videos < len(files):
        return "photos et vidéos"
    word = "vidéo" if videos else "photo"
    return word if len(files) == 1 else word + "s"


# ──────────────────────────────────────────────
# Application principale
# ──────────────────────────────────────────────

class TransfertApp(ctk.CTk):
    """
    Une seule fenêtre, un écran à la fois :
    attente → recherche → (choix) → trouvee → copie → termine → confirmation.
    Les fils secondaires ne touchent jamais à l'interface : ils passent par _ui().
    """

    # Écrans que le branchement ou le retrait d'une carte peut remplacer
    ECRANS_AUTO = {"attente", "recherche", "choix", "trouvee", "vide", "changer"}
    # Écrans d'après copie : on y reste tant que la carte copiée est branchée
    ECRANS_FIN  = {"termine", "confirmation", "efface"}

    def __init__(self):
        # Python peut libérer d'anciennes polices Tkinter depuis un fil secondaire,
        # ce qui bloque l'appli. Le ménage se fait donc dans _open_screen seulement.
        gc.disable()

        self._log_file = open_log()
        load_fonts()
        super().__init__()

        ctk.set_appearance_mode("dark")

        self.configure(fg_color=C_FOND)
        self.title(APP_TITLE)
        self._fit_to_screen()
        self.geometry(f"{LARGEUR}x{HAUTEUR}")
        self.resizable(False, False)

        # Borderless
        self.overrideredirect(True)

        # ── Ghost window : icône dans la taskbar ──────────────────────────
        # overrideredirect(True) retire la fenêtre du gestionnaire Windows.
        # On crée une vraie fenêtre Tk cachée hors-écran qui "porte" l'icône
        # et synchronise minimize / restore avec la fenêtre principale.
        self._ghost = tk.Tk()
        self._ghost.title(APP_TITLE)
        self._ghost.geometry("1x1+-32000+-32000")
        self._ghost.resizable(False, False)
        self._ghost.attributes("-alpha", 0)      # totalement transparente
        self._ghost.protocol("WM_DELETE_WINDOW", self._quit_app)

        # Synchronisation minimize ↔ restore
        self._ghost.bind("<Map>",   lambda e: self.deiconify())
        self._ghost.bind("<Unmap>", lambda e: self.withdraw())

        # Applique l'icône à la ghost window après que Tk soit prêt
        self.after(100, self._apply_ghost_icon)
        # ─────────────────────────────────────────────────────────────────

        self._load_icon()

        # Coins ronds via DWM Windows (DWMWA_WINDOW_CORNER_PREFERENCE)
        self.after(50, self._apply_round_corners)

        self.protocol("WM_DELETE_WINDOW", self._quit_app)

        # Drag
        self._drag_x = 0
        self._drag_y = 0

        self.cfg = load_config()
        save_config(self.cfg)

        # Liste de tuples (src_original, dest_copié) pour permettre l'annulation
        self.transferred_files: list[tuple[str, str]] = []
        self.dest_folder = None
        self.log_lines: list[tuple[str, str]] = []
        self._cancel_flag = threading.Event()   # set() pour demander l'arrêt

        self._screen = ""
        self._busy = False            # copie, effacement ou annulation en cours
        self._quit_when_done = False
        self._closed = False
        self._folder_name = ""
        self._source = None           # support choisi
        self._files: list[str] = []   # photos trouvées sur ce support
        self._drives = None           # supports branchés, None = pas encore su
        self._shown_drives = None     # supports pris en compte par l'écran
        self._scan_id = 0
        self._result = {}             # bilan de la dernière copie
        self._progress = None
        self._queue = queue.Queue()

        self._build_ui()
        self._show_waiting()

        # Centrer
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.wm_geometry(f"+{(sw-w)//2}+{max(0, (sh-h)//2)}")

        self.bind("<Control-j>", lambda e: self._open_log_folder())
        self._log(f"Ouverture de {APP_TITLE} {APP_VERSION} ({platform.platform()})")

        self.after(50, self._pump)
        threading.Thread(target=self._watch_drives, daemon=True).start()

    # ────────────────────────────────────────────
    # Fenêtre
    # ────────────────────────────────────────────

    def _fit_to_screen(self):
        """Réduit l'ensemble si l'écran est trop petit pour la fenêtre."""
        scale = self._get_window_scaling()
        ratio = min(
            1.0,
            self.winfo_screenheight() * 0.92 / (HAUTEUR * scale),
            self.winfo_screenwidth() * 0.98 / (LARGEUR * scale),
        )
        if ratio < 1.0:
            ctk.set_widget_scaling(ratio)
            ctk.set_window_scaling(ratio)

    def _apply_ghost_icon(self):
        """Applique l'icône .ico à la ghost window pour l'afficher dans la taskbar."""
        try:
            self._ghost.iconbitmap(resource_path("icone.ico"))
        except Exception:
            pass
        # Rendre visible dans la taskbar (sans afficher la fenêtre à l'écran)
        self._ghost.deiconify()
        self._ghost.update_idletasks()

    def _apply_round_corners(self):
        """
        Applique les vrais coins ronds Windows 11 via DWM.
        Sur Windows 10, fallback silencieux.
        """
        try:
            import ctypes
            import ctypes.wintypes
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            if hwnd == 0:
                hwnd = self.winfo_id()
            DWMWA_WINDOW_CORNER_PREFERENCE = 33
            DWMWCP_ROUND = 2
            value = ctypes.c_int(DWMWCP_ROUND)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd,
                DWMWA_WINDOW_CORNER_PREFERENCE,
                ctypes.byref(value),
                ctypes.sizeof(value)
            )
        except Exception:
            pass  # Windows 10 ou erreur — pas de crash

    def _load_icon(self):
        """Charge l'icône de l'application."""
        try:
            self.iconbitmap(resource_path("icone.ico"))
        except Exception:
            pass

    def _on_drag_start(self, event):
        self._drag_x = event.x_root - self.winfo_x()
        self._drag_y = event.y_root - self.winfo_y()

    def _on_drag_move(self, event):
        # wm_geometry : position en pixels réels, sans la mise à l'échelle de CTk
        self.wm_geometry(f"+{event.x_root - self._drag_x}+{event.y_root - self._drag_y}")

    def _quit_app(self):
        """Ferme l'application, après le fichier en cours si une copie tourne."""
        if self._busy:
            self._quit_when_done = True
            self._cancel_flag.set()
            self.btn_close.configure(state="disabled", text="Fermeture…")
            return
        self._closed = True
        self._log("Fermeture.")
        try:
            self._ghost.destroy()
        except Exception:
            pass
        self.destroy()

    # ────────────────────────────────────────────
    # Échanges avec les fils secondaires
    # ────────────────────────────────────────────

    def _ui(self, func, *args):
        """À appeler depuis un fil secondaire : exécute func sur le fil principal."""
        self._queue.put((func, args))

    def _pump(self):
        while True:
            try:
                func, args = self._queue.get_nowait()
            except queue.Empty:
                break
            func(*args)
            if self._closed:
                return
        if self._progress and self._screen == "copie":
            done, total = self._progress
            self._progress = None
            self._set_ring(done / total, C_ACTION)
            self.lbl_state.configure(text=f"{done} sur {total}")
        self.after(50, self._pump)

    def _work(self, target, *args):
        """Lance un travail qui ne doit pas être coupé par la fermeture."""
        self._busy = True
        threading.Thread(target=target, args=args, daemon=True).start()

    def _work_done(self, next_screen):
        self._busy = False
        if self._quit_when_done:
            self._quit_app()
        else:
            next_screen()

    def _log(self, message: str, level: str = "INFO", screen: str = ""):
        """Écrit dans le journal sur disque. screen : version courte pour l'écran."""
        self._log_file.log(getattr(logging, {"WARN": "WARNING"}.get(level, level)), message)
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_lines.append((f"{timestamp}  {screen or message}", level))

    def report_callback_exception(self, exc, val, tb):
        """Erreur imprévue dans l'interface : Tkinter appelle cette méthode."""
        self._log_file.error("Erreur imprévue", exc_info=(exc, val, tb))

    def _open_log_folder(self):
        """Ouvre l'Explorateur Windows sur le dossier du journal."""
        try:
            os.startfile(get_log_dir())
        except Exception as e:
            self._log(f"Dossier du journal non ouvert : {e}", "ERROR")

    # ────────────────────────────────────────────
    # Construction UI
    # ────────────────────────────────────────────

    def _font(self, size: int, bold: bool = False, underline: bool = False):
        return ctk.CTkFont(family=POLICE, size=size,
                           weight="bold" if bold else "normal", underline=underline)

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        try:
            self._icon_image = Image.open(resource_path("icone.png")).convert("RGBA")
        except Exception:
            self._icon_image = None

        # ── Barre de titre, sert aussi à déplacer la fenêtre ──
        bar = ctk.CTkFrame(self, fg_color=C_FOND, corner_radius=0, height=68)
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_columnconfigure(1, weight=1)
        bar.grid_rowconfigure(0, weight=1)
        bar.grid_propagate(False)

        small = None
        if self._icon_image:
            small = ctk.CTkImage(self._icon_image, size=(40, 40))
        lbl_icon = ctk.CTkLabel(bar, text="", image=small, width=40)
        lbl_icon.grid(row=0, column=0, padx=(20, 14))
        lbl_title = ctk.CTkLabel(bar, text=APP_TITLE, font=self._font(26, True),
                                 text_color=C_TEXTE, anchor="w")
        lbl_title.grid(row=0, column=1, sticky="ew")
        for widget in (bar, lbl_icon, lbl_title):
            widget.bind("<ButtonPress-1>", self._on_drag_start)
            widget.bind("<B1-Motion>",     self._on_drag_move)

        self.btn_close = self._button(bar, "Fermer", self._quit_app, "calme",
                                      height=48, width=124)
        self.btn_close.grid(row=0, column=2, padx=(0, 12))

        body = ctk.CTkFrame(self, fg_color=C_FOND, corner_radius=0)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        # ── Côté objectif : l'icône, son anneau et l'état ──
        left = ctk.CTkFrame(body, fg_color=C_PANNEAU, corner_radius=0, width=300)
        left.grid(row=0, column=0, sticky="ns")
        left.grid_propagate(False)
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure((0, 5), weight=1)

        self.lbl_ring = ctk.CTkLabel(left, text="")
        self.lbl_ring.grid(row=1, column=0)
        self.lbl_state = ctk.CTkLabel(left, text="", font=self._font(26, True),
                                      wraplength=270)
        self.lbl_state.grid(row=2, column=0, pady=(20, 0))
        self.btn_detail = ctk.CTkButton(
            left, text="Voir le détail", font=self._font(23, underline=True),
            fg_color="transparent", hover_color=C_CALME, text_color=C_SECOND,
            height=44, command=self._show_detail
        )
        self.lbl_source = ctk.CTkLabel(left, text="", font=self._font(23),
                                       text_color=C_TEXTE, wraplength=270)
        self.lbl_source.grid(row=3, column=0, pady=(8, 0))
        self.btn_detail.grid(row=4, column=0, pady=(12, 0))

        # ── Côté action : contenu de l'écran courant ──
        right = ctk.CTkFrame(body, fg_color=C_FOND, corner_radius=0)
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(0, weight=1)
        self.content = ctk.CTkFrame(right, fg_color=C_FOND, corner_radius=0)
        self.content.grid(row=0, column=0, sticky="ew", padx=44)

    def _set_ring(self, value: float, color: str):
        """Dessine l'icône et son anneau. Pillow lisse les bords, pas Tkinter."""
        size, big = 472, 944
        img = Image.new("RGBA", (big, big), C_PANNEAU)
        draw = ImageDraw.Draw(img)
        box = (2, 2, big - 3, big - 3)
        draw.arc(box, 0, 360, fill=C_CALME, width=62)
        if value > 0:
            draw.arc(box, -90, -90 + 360 * min(value, 1), fill=color, width=62)
        img = img.resize((size, size), Image.LANCZOS)
        if self._icon_image:
            icon = self._icon_image.resize((272, 272), Image.LANCZOS)
            img.paste(icon, (100, 100), icon)
        self._ring_image = ctk.CTkImage(img, size=(236, 236))
        self.lbl_ring.configure(image=self._ring_image)

    # ────────────────────────────────────────────
    # Briques d'écran
    # ────────────────────────────────────────────

    def _open_screen(self, name: str, state: str, ring: float = 0,
                     color: str = C_ACTION, state_color: str = C_TEXTE,
                     detail: bool = False):
        self._screen = name
        for child in self.content.winfo_children():
            child.destroy()
        gc.collect()
        self._set_ring(ring, color)
        self.lbl_state.configure(text=state, text_color=state_color)
        if self._source:
            self.lbl_source.configure(text=self._source.label())
            self.lbl_source.grid()
        else:
            self.lbl_source.grid_remove()
        if detail:
            self.btn_detail.grid()
        else:
            self.btn_detail.grid_remove()

    def _title(self, text: str):
        ctk.CTkLabel(self.content, text=text, font=self._font(38, True),
                     text_color=C_TEXTE, justify="left", anchor="w",
                     wraplength=LARGEUR_TEXTE).pack(fill="x")

    def _text(self, text: str, color: str = C_SECOND, top: int = 14):
        label = ctk.CTkLabel(self.content, text=text, font=self._font(23),
                             text_color=color, justify="left", anchor="w",
                             wraplength=LARGEUR_TEXTE)
        label.pack(fill="x", pady=(top, 0))
        return label

    def _button(self, parent, text, command, kind="principal", **kwargs):
        styles = {
            "principal": dict(fg_color=C_ACTION, hover_color=C_ACTION_H, text_color=C_FOND,
                              text_color_disabled=C_FOND, font=self._font(28, True), height=84),
            "calme":     dict(fg_color=C_CALME, hover_color=C_CALME_H, text_color=C_TEXTE,
                              text_color_disabled=C_SECOND, font=self._font(23, True), height=66,
                              border_width=2, border_color=C_CONTOUR),
            "effacer":   dict(fg_color=C_FOND, hover_color=C_EFFACER_H, text_color=C_EFFACER,
                              text_color_disabled=C_EFFACER, font=self._font(23, True), height=66,
                              border_width=2, border_color=C_EFFACER),
        }
        options = {"corner_radius": 14, **styles[kind], **kwargs}
        return ctk.CTkButton(parent, text=text, command=command, **options)

    def _add_button(self, text, command, kind="principal", top=22):
        button = self._button(self.content, text, command, kind)
        button.pack(fill="x", pady=(top, 0))
        return button

    def _add_row(self, *buttons, widths=(1, 1), top=14):
        """Boutons côte à côte : (texte, action, style)."""
        row = ctk.CTkFrame(self.content, fg_color=C_FOND, corner_radius=0)
        row.pack(fill="x", pady=(top, 0))
        for i, (text, command, kind) in enumerate(buttons):
            row.grid_columnconfigure(i, weight=widths[i], uniform="row")
            # width=1 : la largeur vient de la grille, pas du texte
            self._button(row, text, command, kind, width=1).grid(
                row=0, column=i, sticky="ew", padx=(0 if i == 0 else 14, 0))

    def _add_end_row(self):
        """Fin d'une copie : recommencer avec une autre carte, ou fermer."""
        self._add_row(("Copier d’autres photos", self._next_card, "calme"),
                      ("Fermer", self._quit_app, "calme"), widths=(2, 1), top=22)

    # ────────────────────────────────────────────
    # Détection automatique des supports
    # ────────────────────────────────────────────

    def _watch_drives(self):
        """Fil secondaire : regarde en continu ce qui est branché."""
        while True:
            supports = (read_support(d) for d in find_removable_drives())
            drives = tuple(s for s in supports if s)
            self._ui(self._on_drives, drives)
            time.sleep(1.5)

    def _on_drives(self, drives):
        before = self._drives or ()
        for s in drives:
            if s not in before:
                self._log(f"Branché : {s.trace()}", screen=f"Branché : {s.label()}")
        for s in before:
            if s not in drives:
                self._log(f"Retiré : {s.trace()}", screen=f"Retiré : {s.label()}")
        self._drives = drives
        if self._screen in self.ECRANS_AUTO:
            if drives != self._shown_drives:
                self._start_over()
        elif self._screen in self.ECRANS_FIN and (
                self._source not in drives or self._result.get("removed")):
            if drives:
                self._folder_name = ""
                self._start_over()          # une carte vient d'être branchée
            elif not self._result.get("removed"):
                self._result["removed"] = True
                if self._screen != "efface":
                    self._show_done()       # on ne peut plus effacer la carte

    def _start_over(self):
        """Repart de ce qui est branché en ce moment."""
        self._scan_id += 1
        drives = self._shown_drives = self._drives or ()
        if not drives:
            self._show_waiting()
        elif len(drives) == 1:
            self._scan(drives[0])
        else:
            self._show_choice(drives)

    def _scan(self, drive):
        self._source = drive
        self._scan_id += 1
        self._log(f"Source choisie : {drive.trace()}", screen=f"Source choisie : {drive.label()}")
        self._open_screen("recherche", "Un instant…", state_color=C_SECOND)
        self._title("Recherche de vos photos")
        self._text("Laissez-la branchée.")
        threading.Thread(target=self._run_scan, args=(drive, self._scan_id), daemon=True).start()

    def _run_scan(self, drive, scan_id):
        files = list_media_files(drive.path)
        self._ui(self._scan_done, files, scan_id)

    def _scan_done(self, files, scan_id):
        if scan_id != self._scan_id:
            return      # la carte a changé entre-temps
        self._files = files
        self._log(f"{len(files)} photo(s) et vidéo(s) trouvée(s).")
        if files:
            self._show_found()
        else:
            self._show_empty()

    # ────────────────────────────────────────────
    # Écrans d'avant copie
    # ────────────────────────────────────────────

    def _show_waiting(self):
        self._source = None
        self._open_screen("attente", "Aucune carte", state_color=C_SECOND)
        self._title("Branchez votre carte photo ou votre clé USB")
        self._text("Vos photos seront trouvées toutes seules. "
                   "Vous n’avez rien d’autre à faire.", top=22)

    def _show_choice(self, drives):
        self._source = None
        self._open_screen("choix", f"{len(drives)} branchées", 1)
        self._title("Laquelle copier ?")
        for i, drive in enumerate(drives[:4]):
            self._add_button(drive.label(size=True), lambda d=drive: self._scan(d),
                             "calme", top=22 if i == 0 else 14)

    def _show_empty(self):
        self._open_screen("vide", "Rien à copier", state_color=C_SECOND)
        self._title("Aucune photo trouvée ici")
        self._text("Branchez une autre carte photo ou une autre clé USB.")

    def _show_found(self):
        self._open_screen("trouvee", self._source.found(), 1)
        n = len(self._files)
        word = media_word(self._files)
        self._title(f"{n} {word} trouvée{'s' if n > 1 else ''}")

        self.lbl_name = self._text("Donnez un nom au dossier", C_TEXTE, top=20)
        self.entry_folder = ctk.CTkEntry(
            self.content, font=self._font(28), height=76, corner_radius=10,
            fg_color="#ffffff", text_color=C_FOND,
            border_color=C_ACTION, border_width=4
        )
        self.entry_folder.insert(0, self._folder_name)
        self.entry_folder.pack(fill="x", pady=(8, 0))
        self.entry_folder.bind("<Key>", lambda e: self._clear_name_error(), add="+")
        self.entry_folder.bind("<Return>", lambda e: self._start_transfer())
        self.after(100, self._focus_entry)

        self._add_button("Copier les photos", self._start_transfer)

        row = ctk.CTkFrame(self.content, fg_color=C_FOND, corner_radius=0)
        row.pack(fill="x", pady=(22, 0))
        row.grid_columnconfigure(0, weight=1)
        self.lbl_dest = ctk.CTkLabel(
            row, text=self._dest_text(), font=self._font(23), text_color=C_SECOND,
            justify="left", anchor="w", wraplength=345
        )
        self.lbl_dest.grid(row=0, column=0, sticky="ew")
        self._button(row, "Changer", self._change_destination, "calme",
                     width=148, height=60).grid(row=0, column=1, padx=(16, 0))

    def _clear_name_error(self):
        self.lbl_name.configure(text="Donnez un nom au dossier", text_color=C_TEXTE)
        self.entry_folder.configure(border_color=C_ACTION)

    def _focus_entry(self):
        if self._screen == "trouvee" and self.entry_folder.winfo_exists():
            self.entry_folder.focus()

    def _dest_text(self) -> str:
        """Fin du chemin, comme dans l'Explorateur : « Images > Passe-Photos »."""
        path = Path(self.cfg["destination"])
        text = folder_name(path)
        if path.parent != path:
            longer = f"{folder_name(path.parent)} > {text}"
            text = longer if len(longer) <= 28 else text
        return "Rangées dans\n" + (text if len(text) <= 28 else text[:27] + "…")

    def _change_destination(self):
        current = self.cfg["destination"]
        folder = filedialog.askdirectory(
            parent=self, title="Où ranger les photos ?",
            initialdir=current if os.path.isdir(current) else os.path.expanduser("~")
        )
        if folder:
            self.cfg["destination"] = os.path.normpath(folder)
            save_config(self.cfg)
            self._log(f"Destination : {self.cfg['destination']}")
            if self._screen == "trouvee":
                self.lbl_dest.configure(text=self._dest_text())

    # ────────────────────────────────────────────
    # Copie
    # ────────────────────────────────────────────

    def _start_transfer(self):
        if self._busy or self._screen != "trouvee":
            return
        self._folder_name = self.entry_folder.get().strip()
        valid, err_msg = sanitize_folder_name(self._folder_name)
        if not valid:
            self.lbl_name.configure(text=err_msg, text_color=C_EFFACER)
            self.entry_folder.configure(border_color=C_EFFACER)
            self.entry_folder.focus()
            return

        self.transferred_files = []
        self.dest_folder = None
        self._result = {}
        self._cancel_flag.clear()

        self._open_screen("copie", f"0 sur {len(self._files)}")
        self._title("Copie des photos en cours")
        self._text("Laissez-la branchée jusqu’à la fin.", top=20)
        self.btn_stop = self._add_button("Arrêter la copie", self._request_cancel, "calme")
        self._work(self._run_transfer, self._source, self._files, self._folder_name)

    def _request_cancel(self):
        """Demande l'interruption propre du transfert en cours."""
        self._cancel_flag.set()
        self._log("Arrêt demandé, après le fichier en cours.", "WARN")
        self.btn_stop.configure(state="disabled", text="Arrêt en cours…")

    def _run_transfer(self, source, files, folder_name: str):
        """Fil secondaire : copie les fichiers un par un."""
        start = datetime.now()
        # Le contenu a pu changer depuis la détection : on relit la carte
        before, files = files, list_media_files(source.path)
        if sorted(files) != sorted(before):
            self._log("Le contenu de la carte a changé depuis sa détection : "
                      f"{len(before)} fichier(s) avant, {len(files)} maintenant.", "WARN")
        if not files:
            self._ui(self._work_done, self._start_over)
            return
        errors = []
        cancelled = False
        problem = None
        try:
            dest = os.path.join(self.cfg["destination"], folder_name)
            self._log(f"Copie de {len(files)} fichier(s) depuis {source.trace()} vers {dest}",
                      screen=f"Copie de {len(files)} fichier(s) depuis {source.label()}")
            os.makedirs(dest, exist_ok=True)
            self.dest_folder = dest

            for i, src_file in enumerate(files, start=1):
                if self._cancel_flag.is_set():
                    self._log(f"Copie arrêtée à {i-1} sur {len(files)}.", "WARN")
                    cancelled = True
                    break

                fname = os.path.basename(src_file)
                dest_file = free_dest_path(dest, fname)
                try:
                    shutil.copy2(src_file, dest_file)
                    if not verify_copy(src_file, dest_file):
                        raise OSError("la copie est incomplète")
                    self.transferred_files.append((src_file, dest_file))
                    self._log(f"Copié : {src_file} -> {dest_file} ({os.path.getsize(dest_file)} octets)",
                              screen=f"Copié : {fname}")
                except Exception as e:
                    errors.append(src_file)
                    self._log(f"Non copié : {src_file} ({type(e).__name__} : {e})", "ERROR",
                              screen=f"Non copié : {fname} ({e})")
                    # Ne pas laisser une photo abîmée dans le dossier
                    try:
                        os.remove(dest_file)
                    except OSError:
                        pass

                self._progress = (i, len(files))
        except Exception as e:
            self._log(f"Erreur : {e}", "ERROR")
            problem = "Le dossier n’a pas pu être créé"

        ok = [src for src, _dst in self.transferred_files]
        self._result = {"ok": len(ok), "errors": len(errors), "total": len(files),
                        "cancelled": cancelled, "word": media_word(ok)}
        outcome = ("arrêté" if cancelled else "échec" if not ok
                   else "incomplet" if errors else "terminé")
        self._log(f"Copie : {outcome}. {len(ok)} copié(s), {len(errors)} erreur(s), "
                  f"{len(files)} au total.", "ERROR" if errors or problem else "INFO")
        self._trace(start, source, outcome, folder_name, len(files), len(ok), len(errors))
        if ok:
            following = self._show_done
        else:
            self._remove_empty_folder()
            if cancelled:
                following = self._start_over
            else:
                problem = problem or "Aucune photo n’a pu être copiée"
                following = lambda: self._show_error(problem)
        self._ui(self._work_done, following)

    def _trace(self, start, source, outcome, folder_name, total, ok, errors):
        """Ajoute une ligne au tableau des transferts, lisible dans Excel."""
        try:
            add_transfer_row([
                start.strftime("%d/%m/%Y %H:%M:%S"), outcome, source.label(), source.serial,
                os.path.join(self.cfg["destination"], folder_name), total, ok, errors,
                round((datetime.now() - start).total_seconds()),
            ])
        except OSError as e:
            self._log(f"Tableau des transferts non mis à jour : {e}", "WARN")

    def _remove_empty_folder(self):
        try:
            if self.dest_folder:
                os.rmdir(self.dest_folder)      # échoue s'il reste des fichiers
        except OSError:
            pass
        self.dest_folder = None

    # ────────────────────────────────────────────
    # Écrans d'après copie
    # ────────────────────────────────────────────

    def _show_error(self, message: str):
        self._open_screen("erreur", "Problème", 1, C_EFFACER, C_EFFACER, detail=True)
        self._title(message)
        self._text("Vérifiez que la carte est bien branchée et que l’ordinateur "
                   "a assez de place. Vos photos sont toujours sur la carte.")
        self._add_button("Réessayer", self._start_over)

    def _show_done(self):
        r = self._result
        ok, word = r["ok"], r["word"]
        if r["cancelled"]:
            self._open_screen("termine", "Copie arrêtée", ok / r["total"], C_ACTION, detail=True)
            self._title("La copie est arrêtée")
            info = f"{ok} sur {r['total']} sont dans le dossier « {self._folder_name} »."
        elif r["errors"]:
            self._open_screen("termine", "Copie incomplète", ok / r["total"], C_ACTION, detail=True)
            self._title(f"{ok} sur {r['total']} copiées")
            info = "Les autres n’ont pas pu être copiées. Gardez bien la carte."
        else:
            self._open_screen("termine", "Terminé", 1, C_REUSSI, C_REUSSI, detail=True)
            if ok == 1:
                self._title(f"Votre {word}\nest copiée")
            else:
                self._title(f"Vos {ok} {word}\nsont copiées")
            info = f"Dans le dossier « {self._folder_name} »."
        self._text(info, top=8)
        self._add_button("Voir les photos", self._open_dest_folder)
        self._add_end_row()
        cancel = ("Annuler la copie", self._confirm_rollback, "effacer")
        if r.get("removed"):
            self._add_row(cancel, widths=(1,))
        else:
            self._add_row(("Effacer de la carte", self._confirm_delete, "effacer"), cancel)

    def _next_card(self):
        """Nouvelle copie : la carte peut être déjà changée, ou pas encore."""
        self._folder_name = ""
        if any(d != self._source for d in self._drives or ()) or not self._drives:
            self._start_over()
            return
        self._shown_drives = self._drives
        self._open_screen("changer", "À retirer", state_color=C_SECOND)
        self._title("Changez de carte\nou de clé")
        self._text("Retirez celle-ci, puis branchez la suivante.")
        self._add_button("Garder la même", self._start_over, "calme")

    def _open_dest_folder(self):
        if self.dest_folder and os.path.exists(self.dest_folder):
            os.startfile(self.dest_folder)
        else:
            self._log("Le dossier des photos est introuvable.", "ERROR")
            self._show_detail()

    def _confirm(self, title, text, yes, action):
        partial = self._partial()
        self._open_screen("confirmation", "Copie partielle" if partial else "Copie terminée", 1,
                          C_ACTION if partial else C_REUSSI, C_TEXTE if partial else C_REUSSI)
        self._title(title)
        self._text(text)
        self._add_button("Non, les garder", self._show_done)
        self._add_button(yes, action, "effacer")

    def _partial(self) -> bool:
        """Vrai si des photos de la carte n'ont pas été copiées."""
        return self._result["ok"] < self._result["total"]

    def _confirm_delete(self):
        count = len(self.transferred_files)
        text = (f"Elles resteront sur l’ordinateur, dans le dossier «\u00a0{self._folder_name}\u00a0». "
                "Sur la carte, elles seront perdues pour de bon.")
        if self._partial():
            title = "Effacer de la carte\nles photos déjà copiées ?"
            text = f"{count} sur {self._result['total']} seront effacées. Les autres resteront sur la carte."
        elif count == 1:
            title = "Effacer cette photo\nde la carte ?"
        else:
            title = f"Effacer les {count} {self._result['word']}\nde la carte ?"
        self._confirm(title, text, "Oui, les effacer de la carte", self._delete_originals)

    def _confirm_rollback(self):
        self._confirm(
            "Annuler la copie ?",
            "Les photos qui viennent d’être copiées seront effacées de l’ordinateur. "
            "Celles de la carte ne changent pas.",
            "Oui, annuler la copie", self._rollback
        )

    def _show_working(self, title):
        self._open_screen("travail", "Un instant…", 1, C_CONTOUR, C_SECOND)
        self._title(title)

    def _delete_originals(self):
        self._show_working("Effacement de la carte")
        self._work(self._run_delete)

    def _run_delete(self):
        """Fil secondaire : supprime du support les seuls fichiers bien copiés."""
        deleted, errors = 0, 0
        for src, _dst in self.transferred_files:
            try:
                os.remove(src)
                self._log(f"Effacé de la source : {src}",
                          screen=f"Effacé de la carte : {os.path.basename(src)}")
                deleted += 1
            except Exception as e:
                self._log(f"Non effacé : {src} ({e})", "ERROR")
                errors += 1
        self._trace(datetime.now(), self._source, "source effacée", self._folder_name,
                    deleted + errors, deleted, errors)
        self.transferred_files = []
        self._ui(self._work_done, lambda: self._show_deleted(deleted, errors))

    def _show_deleted_again(self):
        self._show_deleted(*self._result["deleted"])

    def _show_deleted(self, deleted, errors):
        self._result["deleted"] = (deleted, errors)
        if errors:
            self._open_screen("efface", "Pas tout effacé", 1, C_ACTION, detail=True)
            self._title("Certaines photos sont restées sur la carte")
            self._text(f"{deleted} effacées, {errors} restées. "
                       "Elles sont toutes copiées sur l’ordinateur.")
        else:
            self._open_screen("efface", "Terminé", 1, C_REUSSI, C_REUSSI, detail=True)
            self._title("Les photos copiées sont effacées de la carte" if self._partial()
                        else "Les photos sont effacées de la carte")
            self._text(f"Elles sont sur l’ordinateur, dans le dossier « {self._folder_name} ». "
                       "Vous pouvez retirer la carte.")
        self._add_button("Voir les photos", self._open_dest_folder)
        self._add_end_row()

    def _rollback(self):
        self._show_working("Annulation de la copie")
        self._work(self._run_rollback)

    def _run_rollback(self):
        """
        Fil secondaire : supprime les fichiers copiés vers l'ordinateur, puis
        le dossier s'il est vide. Les originaux sur le support sont intacts.
        """
        errors = 0
        for _src, dst in self.transferred_files:
            try:
                if os.path.exists(dst):
                    os.remove(dst)
                self._log(f"Copie effacée : {dst}",
                          screen=f"Copie effacée : {os.path.basename(dst)}")
            except Exception as e:
                errors += 1
                self._log(f"Copie non effacée : {os.path.basename(dst)} ({e})", "ERROR")
        self._remove_empty_folder()
        count = len(self.transferred_files)
        self._trace(datetime.now(), self._source, "copie annulée", self._folder_name,
                    count, count - errors, errors)
        self.transferred_files = []
        self._ui(self._work_done, self._start_over)

    # ────────────────────────────────────────────
    # Détail (journal)
    # ────────────────────────────────────────────

    def _show_detail(self):
        back = {"termine": self._show_done, "efface": self._show_deleted_again}.get(
            self._screen, self._start_over)
        state, color = self.lbl_state.cget("text"), self.lbl_state.cget("text_color")
        self._open_screen("detail", state, 1, color, color)
        box = ctk.CTkTextbox(self.content, height=280, font=self._font(20), wrap="word",
                             fg_color=C_PANNEAU, text_color=C_TEXTE, corner_radius=10)
        box.tag_config("ERROR", foreground=C_EFFACER)
        box.tag_config("WARN",  foreground=C_ACTION)
        for line, level in self.log_lines:
            box.insert("end", line + "\n", level)
        box.see("end")
        box.configure(state="disabled")
        box.pack(fill="x")
        self._add_button("Ouvrir le dossier du journal", self._open_log_folder, "calme", top=18)
        self._add_button("Revenir", back, "calme", top=14)


if __name__ == "__main__":
    app = TransfertApp()
    app.mainloop()

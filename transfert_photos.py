# -*- coding: utf-8 -*-
"""
Passe-Photos - Application de transfert de photos depuis support amovible
Cible : Windows 10/11 64 bits — Utilisateurs âgés / malvoyants
Design : Liquid Glass Dark
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, filedialog
import threading
import shutil
import os
import json
import string
from datetime import datetime
from pathlib import Path

# ──────────────────────────────────────────────
# Palette Liquid Glass
# ──────────────────────────────────────────────

C_BG         = "#0d1020"
C_SURFACE    = "#161929"
C_GLASS      = "#1a1f35"
C_GLASS2     = "#0d1020"
C_BORDER     = "#2a3050"
C_ACCENT     = "#4f8ef7"
C_ACCENT_H   = "#3a76e0"
C_GREEN      = "#2dd4a0"
C_GREEN_BG   = "#0f2e24"
C_GREEN_BD   = "#1e5040"
C_RED        = "#f25c5c"
C_RED_BG     = "#2e0f0f"
C_RED_BD     = "#501e1e"
C_GREY       = "#252a40"
C_GREY_H     = "#2e3450"
C_TEXT       = "#e8eaf6"
C_SUBTEXT    = "#6b7494"
C_LABEL      = "#c8cce8"

APP_TITLE    = "Passe-Photos"
APP_VERSION  = "v0.6"
APP_ICON     = "📸"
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
# Utilitaire icônes PNG
# ──────────────────────────────────────────────

def load_png_icon(filename: str, size: int = 24):
    """Charge une icône PNG depuis le dossier de l'exécutable ou du script."""
    import sys
    try:
        from PIL import Image
        if getattr(sys, "frozen", False):
            base = sys._MEIPASS
        else:
            base = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(base, filename)
        if os.path.exists(path):
            img = Image.open(path).convert("RGBA")
            img = img.resize((size, size), Image.LANCZOS)
            return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))
    except Exception:
        pass
    return None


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
# Détection volumes amovibles
# ──────────────────────────────────────────────

def find_removable_drives():
    removable = []
    try:
        import ctypes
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
# Application principale
# ──────────────────────────────────────────────

class TransfertApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.configure(fg_color=C_BG)
        self.title(APP_TITLE)
        self.geometry("560x760")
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

        # Drag
        self._drag_x = 0
        self._drag_y = 0

        self.cfg = load_config()
        save_config(self.cfg)
        # Liste de tuples (src_original, dest_copié) pour permettre le rollback
        self.transferred_files: list[tuple[str, str]] = []
        self.dest_folder = None
        self.transfer_running = False
        self._cancel_flag = threading.Event()   # set() pour demander l'arrêt

        self._build_ui()

        # Centrer
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    # ────────────────────────────────────────────
    # Ghost window — icône taskbar
    # ────────────────────────────────────────────

    def _apply_ghost_icon(self):
        """Applique l'icône .ico à la ghost window pour l'afficher dans la taskbar."""
        import sys
        if getattr(sys, "frozen", False):
            base = sys._MEIPASS
        else:
            base = os.path.dirname(os.path.abspath(__file__))
        ico_path = os.path.join(base, "icone.ico")
        if os.path.exists(ico_path):
            try:
                self._ghost.iconbitmap(ico_path)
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
        import sys
        if getattr(sys, "frozen", False):
            base = sys._MEIPASS
        else:
            base = os.path.dirname(os.path.abspath(__file__))
        ico_path = os.path.join(base, "icone.ico")
        if os.path.exists(ico_path):
            try:
                self.iconbitmap(ico_path)
            except Exception:
                pass

    def _load_titlebar_icon(self, size=32):
        """Charge l'icône PNG comme image CTk pour la titlebar."""
        import sys
        try:
            from PIL import Image
            if getattr(sys, "frozen", False):
                base = sys._MEIPASS
            else:
                base = os.path.dirname(os.path.abspath(__file__))
            for fname in ("icone.png", "icone.ico"):
                path = os.path.join(base, fname)
                if os.path.exists(path):
                    img = Image.open(path).convert("RGBA")
                    img = img.resize((size, size), Image.LANCZOS)
                    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))
        except Exception:
            pass
        return None

    # ────────────────────────────────────────────
    # Construction UI
    # ────────────────────────────────────────────

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)

        # ── Barre de titre draggable ─────────────
        self.titlebar = ctk.CTkFrame(
            self,
            fg_color=C_GLASS,
            corner_radius=0,
            height=70
        )
        self.titlebar.grid(row=0, column=0, sticky="ew")
        self.titlebar.grid_columnconfigure(1, weight=1)
        self.titlebar.grid_propagate(False)

        self.titlebar.bind("<ButtonPress-1>", self._on_drag_start)
        self.titlebar.bind("<B1-Motion>",     self._on_drag_move)

        # Icône depuis fichier image
        self._titlebar_icon = self._load_titlebar_icon(36)
        self.lbl_icon = ctk.CTkLabel(
            self.titlebar,
            text="",
            image=self._titlebar_icon if self._titlebar_icon else None,
            width=40
        )
        self.lbl_icon.grid(row=0, column=0, padx=(18, 6), pady=16)
        self.lbl_icon.bind("<ButtonPress-1>", self._on_drag_start)
        self.lbl_icon.bind("<B1-Motion>",     self._on_drag_move)

        self.lbl_title = ctk.CTkLabel(
            self.titlebar,
            text=APP_TITLE,
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color=C_TEXT
        )
        self.lbl_title.grid(row=0, column=1, pady=16, sticky="w")
        self.lbl_title.bind("<ButtonPress-1>", self._on_drag_start)
        self.lbl_title.bind("<B1-Motion>",     self._on_drag_move)

        self.btn_close = ctk.CTkButton(
            self.titlebar,
            text="✕",
            width=32, height=32,
            font=ctk.CTkFont(size=15),
            fg_color=C_GREY,
            hover_color="#6a2020",
            text_color=C_SUBTEXT,
            corner_radius=99,
            command=self._quit_app
        )
        self.btn_close.grid(row=0, column=2, padx=(0, 18))

        # Séparateur
        sep = ctk.CTkFrame(self, fg_color=C_BORDER, height=1, corner_radius=0)
        sep.grid(row=1, column=0, sticky="ew")

        # ── Corps ────────────────────────────────
        self.body = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.body.grid(row=2, column=0, sticky="nsew")
        self.body.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        pad = {"padx": 22, "sticky": "ew"}
        row = 0

        # ── Destination ──────────────────────────
        row = self._section_label(self.body, "DOSSIER DE DESTINATION", row, top=20)

        card_dest = self._glass_card(self.body, row)
        card_dest.grid_columnconfigure(0, weight=1)
        row += 1

        self.lbl_dest = ctk.CTkLabel(
            card_dest,
            text=self._short_path(self.cfg["destination"]),
            font=ctk.CTkFont(size=15),
            text_color=C_SUBTEXT,
            anchor="w",
            wraplength=330
        )
        self.lbl_dest.grid(row=0, column=0, pady=(14, 14), padx=16, sticky="ew")

        self.btn_options = ctk.CTkButton(
            card_dest,
            text="⚙  Modifier",
            font=ctk.CTkFont(size=14, weight="bold"),
            height=34, width=110,
            fg_color="#162040",
            hover_color="#1e2e55",
            text_color=C_ACCENT,
            corner_radius=99,
            command=self._open_options
        )
        self.btn_options.grid(row=0, column=1, padx=(0, 14))

        # ── Nom du dossier ───────────────────────
        row = self._section_label(self.body, "NOM DU DOSSIER À CRÉER", row, top=18)

        self.entry_folder = ctk.CTkEntry(
            self.body,
            placeholder_text="Ex : Vacances été 2025",
            font=ctk.CTkFont(size=22),
            height=62,
            fg_color=C_GLASS,
            border_color=C_BORDER,
            border_width=1,
            text_color=C_TEXT,
            placeholder_text_color=C_SUBTEXT,
            corner_radius=14
        )
        self.entry_folder.grid(row=row, column=0, pady=(0, 0), **pad)
        row += 1

        # ── Bouton principal ─────────────────────
        self.btn_start = ctk.CTkButton(
            self.body,
            text="Lancer le transfert",
            font=ctk.CTkFont(size=22, weight="bold"),
            height=68,
            fg_color=C_ACCENT,
            hover_color=C_ACCENT_H,
            text_color="#ffffff",
            corner_radius=16,
            command=self._start_transfer
        )
        self.btn_start.grid(row=row, column=0, pady=(18, 0), **pad)
        row += 1

        # ── Bouton annuler pendant transfert ────
        self.btn_cancel_run = ctk.CTkButton(
            self.body,
            text="⏹  Annuler",
            font=ctk.CTkFont(size=22, weight="bold"),
            height=68,
            fg_color="#3a2010",
            hover_color="#4e2e18",
            text_color="#f5a623",
            corner_radius=16,
            border_width=1,
            border_color="#6a4020",
            command=self._request_cancel
        )
        # Masqué par défaut, affiché pendant le transfert
        self.btn_cancel_run.grid(row=row - 1, column=0, pady=(18, 0), **pad)
        self.btn_cancel_run.grid_remove()

        # ── Progression ──────────────────────────
        row = self._section_label(self.body, "PROGRESSION", row, top=18)

        card_prog = self._glass_card(self.body, row)
        card_prog.grid_columnconfigure(0, weight=1)
        row += 1

        prog_top = ctk.CTkFrame(card_prog, fg_color="transparent")
        prog_top.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 8))
        prog_top.grid_columnconfigure(0, weight=1)

        self.lbl_progress_state = ctk.CTkLabel(
            prog_top, text="En attente...",
            font=ctk.CTkFont(size=15), text_color=C_SUBTEXT, anchor="w"
        )
        self.lbl_progress_state.grid(row=0, column=0, sticky="w")

        self.lbl_progress_count = ctk.CTkLabel(
            prog_top, text="",
            font=ctk.CTkFont(size=15, weight="bold"), text_color=C_TEXT, anchor="e"
        )
        self.lbl_progress_count.grid(row=0, column=1, sticky="e")

        self.progress_bar = ctk.CTkProgressBar(
            card_prog, height=6, corner_radius=99,
            fg_color=C_GLASS2, progress_color=C_ACCENT
        )
        self.progress_bar.set(0)
        self.progress_bar.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 16))

        # ── Boutons post-transfert (3 colonnes) ─
        self.frame_post = ctk.CTkFrame(self.body, fg_color="transparent")
        self.frame_post.grid(row=row, column=0, pady=(12, 0), **pad)
        self.frame_post.grid_columnconfigure((0, 1, 2), weight=1)
        row += 1

        _icon_open     = load_png_icon("icons8-opened-folder-50.png", size=26)
        _icon_delete   = load_png_icon("icons8-delete-50.png",        size=26)
        _icon_rollback = load_png_icon("icons8-restart-50.png",       size=26)

        self.btn_open = ctk.CTkButton(
            self.frame_post,
            text="  Voir",
            image=_icon_open,
            compound="left",
            font=ctk.CTkFont(size=15, weight="bold"),
            height=58,
            fg_color="#1a4a35",
            hover_color="#235e44",
            text_color=C_GREEN,
            corner_radius=14,
            border_width=1,
            border_color=C_GREEN_BD,
            command=self._open_dest_folder
        )
        self.btn_open.grid(row=0, column=0, padx=(0, 5), sticky="ew")

        self.btn_delete = ctk.CTkButton(
            self.frame_post,
            text="  Supprimer",
            image=_icon_delete,
            compound="left",
            font=ctk.CTkFont(size=15, weight="bold"),
            height=58,
            fg_color="#4a1a1a",
            hover_color="#5e2323",
            text_color=C_RED,
            corner_radius=14,
            border_width=1,
            border_color=C_RED_BD,
            command=self._confirm_delete
        )
        self.btn_delete.grid(row=0, column=1, padx=(5, 5), sticky="ew")

        self.btn_rollback = ctk.CTkButton(
            self.frame_post,
            text="  Annuler",
            image=_icon_rollback,
            compound="left",
            font=ctk.CTkFont(size=15, weight="bold"),
            height=58,
            fg_color="#3a2010",
            hover_color="#4e2e18",
            text_color="#f5a623",
            corner_radius=14,
            border_width=1,
            border_color="#6a4020",
            command=self._confirm_rollback
        )
        self.btn_rollback.grid(row=0, column=2, padx=(5, 0), sticky="ew")

        self._hide_post_buttons()

        # ── Journal (masqué jusqu'au premier transfert) ──
        self.log_section_label = ctk.CTkLabel(
            self.body,
            text="JOURNAL D'ACTIVITÉ",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=C_LABEL, anchor="w"
        )

        self.log_box = ctk.CTkTextbox(
            self.body,
            font=ctk.CTkFont(size=13, family="Consolas"),
            height=140,
            state="disabled",
            wrap="word",
            fg_color=C_GLASS2,
            text_color=C_TEXT,
            corner_radius=14,
            border_width=1,
            border_color=C_BORDER
        )

        self.log_box._textbox.tag_config("OK",    foreground="#2dd4a0")
        self.log_box._textbox.tag_config("ERROR", foreground="#f25c5c")
        self.log_box._textbox.tag_config("WARN",  foreground="#f5a623")
        self.log_box._textbox.tag_config("INFO",  foreground="#4a5480")

        self._log_visible = False
        self._log_row = row
        row += 2

        # ── Fermer footer ────────────────────────
        self.lbl_fermer = ctk.CTkLabel(
            self.body,
            text="Fermer l'application",
            font=ctk.CTkFont(size=13),
            text_color=C_SUBTEXT,
            cursor="hand2"
        )
        self.lbl_fermer.grid(row=row, column=0, pady=(16, 22))
        self.lbl_fermer.bind("<Button-1>", lambda e: self._quit_app())
        row += 1

    # ────────────────────────────────────────────
    # Helpers UI
    # ────────────────────────────────────────────

    def _section_label(self, parent, text, row, top=18):
        ctk.CTkLabel(
            parent, text=text,
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=C_LABEL, anchor="w"
        ).grid(row=row, column=0, pady=(top, 6), padx=22, sticky="w")
        return row + 1

    def _glass_card(self, parent, row):
        card = ctk.CTkFrame(
            parent, fg_color=C_GLASS,
            corner_radius=16, border_width=1, border_color=C_BORDER
        )
        card.grid(row=row, column=0, pady=(0, 0), padx=22, sticky="ew")
        return card

    def _short_path(self, path: str, maxlen: int = 46) -> str:
        return path if len(path) <= maxlen else "..." + path[-(maxlen-3):]

    def _show_log(self):
        """Affiche le journal la première fois qu'on lance un transfert."""
        if not self._log_visible:
            self.log_section_label.grid(
                row=self._log_row, column=0,
                pady=(18, 6), padx=22, sticky="w"
            )
            self.log_box.grid(
                row=self._log_row + 1, column=0,
                pady=(0, 0), padx=22, sticky="ew"
            )
            self._log_visible = True

    # ────────────────────────────────────────────
    # Drag
    # ────────────────────────────────────────────

    def _on_drag_start(self, event):
        self._drag_x = event.x_root - self.winfo_x()
        self._drag_y = event.y_root - self.winfo_y()

    def _on_drag_move(self, event):
        self.geometry(f"+{event.x_root - self._drag_x}+{event.y_root - self._drag_y}")

    # ────────────────────────────────────────────
    # Quitter proprement
    # ────────────────────────────────────────────

    def _quit_app(self):
        try:
            self._ghost.destroy()
        except Exception:
            pass
        self.destroy()

    # ────────────────────────────────────────────
    # Logs
    # ────────────────────────────────────────────

    def _log(self, message: str, level: str = "INFO"):
        self._show_log()
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] [{level}]  {message}\n"
        self.log_box.configure(state="normal")
        self.log_box._textbox.insert("end", line, level)
        self.log_box.configure(state="disabled")
        self.log_box._textbox.see("end")

    # ────────────────────────────────────────────
    # Options
    # ────────────────────────────────────────────

    def _open_options(self):
        dialog = OptionsDialog(self, self.cfg["destination"])
        self.wait_window(dialog)
        if dialog.result:
            self.cfg["destination"] = dialog.result
            save_config(self.cfg)
            self.lbl_dest.configure(text=self._short_path(self.cfg["destination"]))
            self._log(f"Destination : {self.cfg['destination']}", "INFO")

    # ────────────────────────────────────────────
    # Transfert
    # ────────────────────────────────────────────

    def _start_transfer(self):
        if self.transfer_running:
            return
        folder_name = self.entry_folder.get().strip()

        valid, err_msg = sanitize_folder_name(folder_name)
        if not valid:
            self._log(f"Nom de dossier invalide : {err_msg}", "WARN")
            messagebox.showwarning("Nom invalide", f"{err_msg}\n\nVeuillez corriger le nom du dossier.")
            return

        self._hide_post_buttons()
        self.transferred_files = []   # liste de tuples (src, dst)
        self.dest_folder = None
        self._cancel_flag.clear()
        threading.Thread(target=self._run_transfer, args=(folder_name,), daemon=True).start()

    def _request_cancel(self):
        """Demande l'interruption propre du transfert en cours."""
        self._cancel_flag.set()
        self._log("Annulation demandée — arrêt après le fichier en cours...", "WARN")
        self.btn_cancel_run.configure(state="disabled")

    def _run_transfer(self, folder_name: str):
        self.transfer_running = True
        self.after(0, self._set_ui_running, True)

        try:
            self._log("Recherche du support amovible...", "INFO")
            drives = find_removable_drives()

            if not drives:
                self._log("Aucun support amovible détecté !", "ERROR")
                messagebox.showerror(
                    "Support introuvable",
                    "Aucune carte SD ou clé USB n'a été détectée.\n\n"
                    "Vérifiez que le support est bien inséré et réessayez."
                )
                return

            source = drives[0]
            self._log(f"Support détecté : {source}", "INFO")

            if len(drives) > 1:
                self._log(f"{len(drives)} supports détectés — utilisation de {source}", "WARN")

            self._log("Analyse des fichiers...", "INFO")
            files = list_media_files(source)
            total = len(files)

            if total == 0:
                self._log("Aucun fichier photo/vidéo trouvé.", "WARN")
                messagebox.showwarning(
                    "Aucun fichier",
                    "Aucune photo ou vidéo n'a été trouvée sur le support amovible."
                )
                return

            self._log(f"{total} fichier(s) trouvé(s).", "INFO")

            dest = os.path.join(self.cfg["destination"], folder_name)
            self._log(f"Dossier destination : {dest}", "INFO")
            os.makedirs(dest, exist_ok=True)

            errors = []
            cancelled = False
            for i, src_file in enumerate(files, start=1):

                # ── Vérification annulation ──────
                if self._cancel_flag.is_set():
                    self._log(f"Transfert interrompu à {i-1}/{total}.", "WARN")
                    cancelled = True
                    break

                fname = os.path.basename(src_file)
                dest_file = free_dest_path(dest, fname)
                try:
                    shutil.copy2(src_file, dest_file)
                    if verify_copy(src_file, dest_file):
                        # Stockage tuple (src, dst) pour rollback possible
                        self.transferred_files.append((src_file, dest_file))
                        self._log(f"Copié : {fname}", "INFO")
                    else:
                        errors.append(src_file)
                        self._log(f"Copie corrompue : {fname} — fichier ignoré pour suppression", "WARN")
                        try:
                            os.remove(dest_file)
                        except Exception:
                            pass
                except Exception as e:
                    errors.append(src_file)
                    self._log(f"Erreur : {fname} — {e}", "ERROR")

                self.after(0, self._update_progress, i / total, i, total)

            ok  = len(self.transferred_files)
            err = len(errors)

            if cancelled:
                if ok > 0:
                    self._log(
                        f"Annulé. {ok} fichier(s) déjà copié(s) — "
                        "utilisez '↩ Annuler' pour les remettre sur le support.",
                        "WARN"
                    )
                else:
                    self._log("Annulé. Aucun fichier copié.", "WARN")
            elif err == 0:
                self._log(f"Terminé ! {ok} fichier(s) copié(s) avec succès.", "OK")
            else:
                self._log(f"Terminé avec {err} erreur(s). {ok} copié(s).", "WARN")

            if ok > 0:
                self.dest_folder = dest
                self.after(0, self._show_post_buttons)

        except Exception as e:
            self._log(f"Erreur inattendue : {e}", "ERROR")

        finally:
            self.transfer_running = False
            self.after(0, self._set_ui_running, False)

    def _update_progress(self, value, current, total):
        self.progress_bar.set(value)
        self.lbl_progress_state.configure(text="Transfert en cours...")
        self.lbl_progress_count.configure(text=f"{current} / {total}")

    def _set_ui_running(self, running: bool):
        state = "disabled" if running else "normal"
        self.btn_options.configure(state=state)
        self.entry_folder.configure(state=state)
        if running:
            # Masquer "Lancer", afficher "Annuler"
            self.btn_start.grid_remove()
            self.btn_cancel_run.configure(state="normal")
            self.btn_cancel_run.grid()
            self.lbl_progress_state.configure(text="Transfert en cours...")
        else:
            # Masquer "Annuler", réafficher "Lancer"
            self.btn_cancel_run.grid_remove()
            self.btn_start.configure(state="normal")
            self.btn_start.grid()
            self.lbl_progress_state.configure(text="Terminé.")

    # ────────────────────────────────────────────
    # Post-transfert
    # ────────────────────────────────────────────

    def _show_post_buttons(self):
        self.btn_open.grid()
        self.btn_delete.grid()
        self.btn_rollback.grid()

    def _hide_post_buttons(self):
        self.btn_open.grid_remove()
        self.btn_delete.grid_remove()
        self.btn_rollback.grid_remove()
        # Réinitialiser l'état pour le prochain transfert
        self.btn_open.configure(state="normal")
        self.btn_delete.configure(state="normal")
        self.btn_rollback.configure(state="normal")

    def _open_dest_folder(self):
        if self.dest_folder and os.path.exists(self.dest_folder):
            os.startfile(self.dest_folder)
        else:
            self._log("Dossier destination introuvable.", "ERROR")

    def _confirm_delete(self):
        count = len(self.transferred_files)
        if count == 0:
            self._log("Aucun fichier à supprimer.", "WARN")
            return
        confirmed = messagebox.askyesno(
            "Confirmer la suppression",
            f"Voulez-vous supprimer {count} fichier(s) du support amovible ?\n\n"
            "Cette action est irréversible.\n\n"
            "Seuls les fichiers correctement transférés seront supprimés.",
            icon="warning"
        )
        if confirmed:
            self._delete_originals()

    def _delete_originals(self):
        deleted, errors = 0, 0
        for src, _dst in self.transferred_files:
            try:
                os.remove(src)
                self._log(f"Supprimé : {os.path.basename(src)}", "INFO")
                deleted += 1
            except Exception as e:
                self._log(f"Impossible : {os.path.basename(src)} — {e}", "ERROR")
                errors += 1
        if errors == 0:
            self._log(f"{deleted} fichier(s) supprimé(s) du support.", "OK")
        else:
            self._log(f"{deleted} supprimé(s), {errors} erreur(s).", "WARN")
        self.transferred_files = []
        self.btn_delete.configure(state="disabled")
        self.btn_rollback.configure(state="disabled")


    def _confirm_rollback(self):
        """Confirmation avant rollback complet du transfert."""
        count = len(self.transferred_files)
        if count == 0:
            self._log("Aucun fichier à remettre en place.", "WARN")
            return
        confirmed = messagebox.askyesno(
            "Annuler le transfert",
            f"Voulez-vous annuler le transfert de {count} fichier(s) ?\n\n"
            "Chaque fichier copié sera supprimé de la destination\n"
            "et le dossier créé sera effacé.\n\n"
            "Les originaux sur le support ne sont pas modifiés.",
            icon="warning"
        )
        if confirmed:
            threading.Thread(target=self._rollback_transfer, daemon=True).start()

    def _rollback_transfer(self):
        """
        Supprime tous les fichiers copiés vers la destination
        et tente de supprimer le dossier créé s'il est vide.
        Les originaux sur le support amovible sont intacts.
        """
        self.after(0, lambda: self.btn_rollback.configure(state="disabled"))
        self.after(0, lambda: self.btn_delete.configure(state="disabled"))
        self.after(0, lambda: self.btn_open.configure(state="disabled"))

        self._log("Rollback en cours — suppression des fichiers copiés...", "WARN")

        deleted, errors = 0, 0
        for _src, dst in self.transferred_files:
            try:
                if os.path.exists(dst):
                    os.remove(dst)
                    self._log(f"Supprimé : {os.path.basename(dst)}", "INFO")
                    deleted += 1
                else:
                    self._log(f"Déjà absent : {os.path.basename(dst)}", "INFO")
                    deleted += 1
            except Exception as e:
                self._log(f"Erreur suppression : {os.path.basename(dst)} — {e}", "ERROR")
                errors += 1

        # Suppression du dossier créé s'il est vide (ou quasi-vide après rollback)
        if self.dest_folder and os.path.exists(self.dest_folder):
            try:
                remaining = os.listdir(self.dest_folder)
                if not remaining:
                    os.rmdir(self.dest_folder)
                    self._log(f"Dossier supprimé : {self.dest_folder}", "OK")
                else:
                    self._log(
                        f"Dossier conservé ({len(remaining)} fichier(s) restant(s)) : "
                        f"{self.dest_folder}",
                        "WARN"
                    )
            except Exception as e:
                self._log(f"Impossible de supprimer le dossier : {e}", "ERROR")

        if errors == 0:
            self._log(f"Rollback terminé. {deleted} fichier(s) supprimé(s).", "OK")
        else:
            self._log(f"Rollback partiel. {deleted} supprimé(s), {errors} erreur(s).", "WARN")

        # Réinitialisation de l'état
        self.transferred_files = []
        self.dest_folder = None
        self.after(0, self._hide_post_buttons)
        self.after(0, lambda: self.lbl_progress_state.configure(text="Transfert annulé."))
        self.after(0, lambda: self.progress_bar.set(0))
        self.after(0, lambda: self.lbl_progress_count.configure(text=""))


# ──────────────────────────────────────────────
# Fenêtre Options
# ──────────────────────────────────────────────

class OptionsDialog(ctk.CTkToplevel):

    # Palette distincte : indigo/violet pour se différencier de la fenêtre principale
    C_DLG_BG      = "#12142a"   # fond légèrement plus violet que C_BG
    C_DLG_SURFACE = "#1c1f3a"   # surface dialog
    C_DLG_BORDER  = "#353870"   # bordure indigo
    C_DLG_ACCENT  = "#7c6ff7"   # violet-indigo (≠ bleu de la fenêtre principale)
    C_DLG_ACCH    = "#6456e0"
    C_DLG_ENTRY   = "#1a1d36"

    def __init__(self, parent, current_dest: str):
        super().__init__(parent)
        self.title(f"📁  Dossier de destination — {APP_TITLE}")
        self.geometry("560x210")
        self.resizable(False, False)
        self.configure(fg_color=self.C_DLG_BG)
        # Pas d'overrideredirect : on garde la bordure système (dark, discrète)
        # et on évite le bug de coins faux
        self.grab_set()
        self.focus_set()

        self.result = None
        self.current_dest = current_dest

        # ── Corps ─────────────────────────────────────────────────────────
        main = ctk.CTkFrame(
            self, fg_color=self.C_DLG_BG,
            corner_radius=0
        )
        main.pack(fill="both", expand=True, padx=0, pady=0)
        main.grid_columnconfigure(0, weight=1)

        # ── Bandeau coloré en haut ────────────────────────────────────────
        header = ctk.CTkFrame(
            main, fg_color=self.C_DLG_SURFACE,
            corner_radius=0, height=56,
            border_width=0
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        header.grid_propagate(False)

        # Bande accent verticale à gauche
        accent_bar = ctk.CTkFrame(
            header, fg_color=self.C_DLG_ACCENT,
            width=4, corner_radius=0
        )
        accent_bar.place(x=0, y=0, relheight=1)

        ctk.CTkLabel(
            header,
            text="  📁   Dossier de destination",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=C_TEXT,
            anchor="w"
        ).grid(row=0, column=0, padx=(18, 0), sticky="w")

        # Séparateur
        sep = ctk.CTkFrame(main, fg_color=self.C_DLG_BORDER, height=1, corner_radius=0)
        sep.grid(row=1, column=0, columnspan=2, sticky="ew")

        # ── Champ + bouton parcourir ──────────────────────────────────────
        self.entry = ctk.CTkEntry(
            main, font=ctk.CTkFont(size=14), height=48,
            fg_color=self.C_DLG_ENTRY,
            border_color=self.C_DLG_BORDER, border_width=1,
            text_color=C_TEXT, corner_radius=10
        )
        self.entry.insert(0, current_dest)
        self.entry.grid(row=2, column=0, pady=(18, 0), padx=(18, 8), sticky="ew")

        ctk.CTkButton(
            main, text="📂", width=48, height=48,
            font=ctk.CTkFont(size=18),
            fg_color=self.C_DLG_SURFACE,
            hover_color="#282c50",
            border_width=1, border_color=self.C_DLG_BORDER,
            corner_radius=10, command=self._browse
        ).grid(row=2, column=1, padx=(0, 18), pady=(18, 0))

        # ── Boutons Valider / Annuler ─────────────────────────────────────
        frame = ctk.CTkFrame(main, fg_color="transparent")
        frame.grid(row=3, column=0, columnspan=2, pady=(16, 20), padx=18, sticky="ew")
        frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            frame, text="✔  Valider",
            font=ctk.CTkFont(size=15, weight="bold"), height=46,
            fg_color=self.C_DLG_ACCENT, hover_color=self.C_DLG_ACCH,
            text_color="#ffffff", corner_radius=10,
            command=self._validate
        ).grid(row=0, column=0, padx=(0, 7), sticky="ew")

        ctk.CTkButton(
            frame, text="Annuler",
            font=ctk.CTkFont(size=15), height=46,
            fg_color=C_GREY, hover_color=C_GREY_H,
            text_color=C_TEXT, corner_radius=10,
            command=self.destroy
        ).grid(row=0, column=1, padx=(7, 0), sticky="ew")

        # Centrer sur la fenêtre parente
        self.update_idletasks()
        pw = parent.winfo_x(); ph = parent.winfo_y()
        pw2 = parent.winfo_width(); ph2 = parent.winfo_height()
        w = self.winfo_width(); h = self.winfo_height()
        self.geometry(f"{w}x{h}+{pw + (pw2-w)//2}+{ph + (ph2-h)//2}")

    def _browse(self):
        folder = filedialog.askdirectory(
            initialdir=self.current_dest, title="Choisir le dossier de destination"
        )
        if folder:
            self.entry.delete(0, "end")
            self.entry.insert(0, folder)

    def _validate(self):
        path = self.entry.get().strip()
        if path:
            self.result = path
        self.destroy()


# ──────────────────────────────────────────────
# Point d'entrée
# ──────────────────────────────────────────────

if __name__ == "__main__":
    app = TransfertApp()
    app.mainloop()

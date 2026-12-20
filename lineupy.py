import ctypes
import math
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import tkinter as tk
from collections import OrderedDict
from tkinter import filedialog, messagebox, ttk
import uuid
import zipfile
from PIL import Image, ImageGrab, ImageTk

# Włączenie obsługi High-DPI na Windows (ostry obraz i poprawne wymiary na 2 monitorach: poziomym i pionowym)
if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

BASE_DIR = os.path.join(APP_DIR, "lineups_data")
CONFIG_FILE = os.path.join(APP_DIR, "config_lineups.txt")

os.makedirs(BASE_DIR, exist_ok=True)

# Kolorystyka VALORANT
BG_DARK = "#0f141c"
BG_PANEL = "#151b24"
BG_HEADER = "#19202a"
BG_CARD = "#202733"
BG_CARD_HOVER = "#2a3342"
BG_INPUT = "#232b38"
ACCENT_RED = "#ff4655"
ACCENT_RED_HOVER = "#d93845"
ACCENT_CYAN = "#00e5c3"
ACCENT_GOLD = "#f5c451"
TEXT_LIGHT = "#ece8e1"
TEXT_MUTED = "#8b97a8"
BORDER_SUBTLE = "#2c3646"
DANGER_BG = "#2b171c"

DOMYSLNI_AGENCI = [
    "Astra", "Breach", "Brimstone", "Chamber", "Clove", "Cypher", "Deadlock",
    "Fade", "Gekko", "Harbor", "Iso", "Jett", "KAY/O", "Killjoy", "Neon",
    "Omen", "Phoenix", "Raze", "Reyna", "Sage", "Skye", "Sova", "Tejo",
    "Veto", "Viper", "Vyse", "Waylay", "Yoru"
]
DOMYSLNE_MAPY = [
    "Abyss", "Ascent", "Bind", "Breeze", "Corrode", "Fracture",
    "Haven", "Icebox", "Lotus", "Pearl", "Split", "Sunset"
]

SITES_LIST = ["A", "B", "C", "Mid"]
SIDES_LIST = ["Attack", "Defense", "Obie"]
TYPES_LIST = ["Molly", "Oneway", "Smoke", "Post-plant", "Recon", "Wall", "Flash", "Granat", "Inne"]
THROWS_LIST = ["Stojąc", "Jumpthrow", "Runthrow", "Kucając"]
STEP_TITLES = [
    "1. POZYCJA (GDZIE STANĄĆ)",
    "2. CELOWNIK (GDZIE CELOWAĆ)",
    "3. EFEKT (GDZIE LĄDUJE)",
    "4. OKŁADKA KAFELKA"
]


def clean_agent_name(name: str) -> str:
    """Usuwa gwiazdkę ulubionego agenta do bezpiecznego porównywania nazw."""
    return name.replace("★", "").strip()


def posortuj_agentow_z_gwiazdkami(lista_agentow):
    seen = {}
    for raw in lista_agentow:
        raw = raw.strip()
        if not raw:
            continue
        is_fav = raw.startswith("★")
        base = clean_agent_name(raw)
        if not base:
            continue
        seen[base] = seen.get(base, False) or is_fav

    ulubieni = sorted([f"★ {base}" for base, fav in seen.items() if fav], key=lambda s: clean_agent_name(s).lower())
    zwykli = sorted([base for base, fav in seen.items() if not fav], key=lambda s: s.lower())
    return ulubieni + zwykli


def wczytaj_konfiguracje():
    if not os.path.exists(CONFIG_FILE):
        posortowani_domyslni = sorted(DOMYSLNI_AGENCI)
        posortowane_domyslne = sorted(DOMYSLNE_MAPY)
        zapisz_konfiguracje(posortowani_domyslni, posortowane_domyslne)
        return posortowani_domyslni, posortowane_domyslne

    agenci, mapy = [], []
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            for linia in f:
                if linia.startswith("AGENCI:"):
                    agenci = [x.strip() for x in linia.replace("AGENCI:", "", 1).split(",") if x.strip()]
                elif linia.startswith("MAPY:"):
                    mapy = [x.strip() for x in linia.replace("MAPY:", "", 1).split(",") if x.strip()]
    except Exception:
        agenci = list(DOMYSLNI_AGENCI)
        mapy = list(DOMYSLNE_MAPY)

    if not agenci:
        agenci = list(DOMYSLNI_AGENCI)
    if not mapy:
        mapy = list(DOMYSLNE_MAPY)

    mapy = sorted(set(mapy), key=lambda s: s.lower())
    agenci = posortuj_agentow_z_gwiazdkami(agenci)
    return agenci, mapy


def zapisz_konfiguracje(agenci, mapy):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        f.write("AGENCI:" + ",".join(agenci) + "\n")
        f.write("MAPY:" + ",".join(mapy) + "\n")


def wykryj_tagi_z_opisu(opis: str):
    """Inteligentnie wykrywa Site (A/B/C/Mid) oraz Typ z opisu dla starszych lineupów."""
    if not opis:
        return "", ""
    low = opis.lower()

    inferred_site = ""
    if re.search(r"\bmid\b", low):
        inferred_site = "Mid"
    else:
        # Szukamy osobnej litery A, B lub C (np. "Molly A Main", "Post Plant B", "C Oneway")
        m = re.search(r"(?:^|\s)([abc])(?:\s|$)", low)
        if m:
            inferred_site = m.group(1).upper()

    inferred_type = ""
    if "oneway" in low or "one way" in low or "one-way" in low:
        inferred_type = "Oneway"
    elif "post plant" in low or "post-plant" in low or "postplant" in low:
        inferred_type = "Post-plant"
    elif "molly" in low or "moly" in low or "molotov" in low or "snake" in low:
        inferred_type = "Molly"
    elif "smoke" in low or "dym" in low or "orb" in low:
        inferred_type = "Smoke"
    elif "recon" in low or "dart" in low or "strzała" in low or "strzala" in low or "eye" in low:
        inferred_type = "Recon"
    elif "wall" in low or "ściana" in low or "sciana" in low:
        inferred_type = "Wall"
    elif "flash" in low:
        inferred_type = "Flash"

    return inferred_site, inferred_type


def wczytaj_info_lineupu(folder_path: str) -> dict:
    info_path = os.path.join(folder_path, "info.txt")
    data = {
        "id": os.path.basename(folder_path),
        "folder": folder_path,
        "agent": "Nieznany",
        "mapa": "Nieznana",
        "opis": "",
        "site": "",
        "strona": "",
        "typ": "",
        "rzut": "",
        "ulubiony": False,
        "notatki": "",
    }
    if os.path.exists(info_path):
        try:
            with open(info_path, "r", encoding="utf-8") as f:
                for raw_line in f:
                    line = raw_line.strip()
                    if ":" not in line:
                        continue
                    key, val = line.split(":", 1)
                    key_l = key.strip().lower()
                    val = val.strip()
                    if key_l == "agent":
                        data["agent"] = val
                    elif key_l == "mapa":
                        data["mapa"] = val
                    elif key_l == "opis":
                        data["opis"] = val
                    elif key_l == "site":
                        data["site"] = val
                    elif key_l == "strona":
                        data["strona"] = val
                    elif key_l == "typ":
                        data["typ"] = val
                    elif key_l == "rzut":
                        data["rzut"] = val
                    elif key_l == "ulubiony":
                        data["ulubiony"] = val.lower() in ("tak", "true", "1", "yes")
                    elif key_l == "notatki":
                        data["notatki"] = val.replace("\\n", "\n")
        except Exception:
            pass

    auto_site, auto_type = wykryj_tagi_z_opisu(data["opis"])
    data["effective_site"] = data["site"] or auto_site
    data["effective_typ"] = data["typ"] or auto_type
    return data


def zapisz_info_lineupu(folder_path: str, data: dict):
    info_path = os.path.join(folder_path, "info.txt")
    opis_clean = (data.get("opis") or "").strip().replace("\r", " ").replace("\n", " ")
    notatki_clean = (data.get("notatki") or "").strip().replace("\r", "").replace("\n", "\\n")
    with open(info_path, "w", encoding="utf-8") as f:
        f.write(f"Agent: {data.get('agent', '').strip()}\n")
        f.write(f"Mapa: {data.get('mapa', '').strip()}\n")
        f.write(f"Opis: {opis_clean}\n")
        if data.get("site"):
            f.write(f"Site: {data['site']}\n")
        if data.get("strona"):
            f.write(f"Strona: {data['strona']}\n")
        if data.get("typ"):
            f.write(f"Typ: {data['typ']}\n")
        if data.get("rzut"):
            f.write(f"Rzut: {data['rzut']}\n")
        if data.get("ulubiony"):
            f.write("Ulubiony: Tak\n")
        if notatki_clean:
            f.write(f"Notatki: {notatki_clean}\n")


class ImageCacheManager:
    """Bezpieczny dla Windows cache obrazów (zamyka uchwyty plików i ogranicza zużycie RAM)."""

    def __init__(self, max_raw=24, max_thumbs=180):
        self.max_raw = max_raw
        self.max_thumbs = max_thumbs
        self._raw = OrderedDict()
        self._thumbs = OrderedDict()

    def clear_all(self):
        self._raw.clear()
        self._thumbs.clear()

    def invalidate_folder(self, folder_path: str):
        norm = os.path.abspath(folder_path)
        for cache in (self._raw, self._thumbs):
            keys_to_del = [k for k in cache if os.path.abspath(k[0]).startswith(norm)]
            for k in keys_to_del:
                del cache[k]

    def get_pil(self, path: str) -> Image.Image:
        if not path or not os.path.exists(path):
            raise FileNotFoundError(path)
        mtime = os.path.getmtime(path)
        key = (path, mtime)
        if key in self._raw:
            self._raw.move_to_end(key)
            return self._raw[key]

        # Otwieramy przez context manager i kopiujemy do pamięci, aby NIE blokować pliku na Windows!
        with Image.open(path) as im:
            im.load()
            if im.mode not in ("RGB", "RGBA"):
                copied = im.convert("RGB")
            else:
                copied = im.copy()

        self._raw[key] = copied
        while len(self._raw) > self.max_raw:
            self._raw.popitem(last=False)
        return copied

    def get_cover_thumb(self, path: str, target_w: int, target_h: int) -> ImageTk.PhotoImage:
        target_w = max(32, int(target_w))
        target_h = max(24, int(target_h))
        mtime = os.path.getmtime(path)
        key = (path, mtime, target_w, target_h)
        if key in self._thumbs:
            self._thumbs.move_to_end(key)
            return self._thumbs[key]

        # Szybki cache dyskowy miniatur (.thumb.jpg 640x360) — przyspiesza ładowanie galerii ~50x przy starcie
        raw = None
        if target_w <= 640 and target_h <= 360 and os.path.basename(path).lower() == "okladka.png":
            disk_thumb = os.path.join(os.path.dirname(path), ".thumb.jpg")
            if os.path.exists(disk_thumb):
                try:
                    if os.path.getmtime(disk_thumb) >= mtime:
                        with Image.open(disk_thumb) as dt:
                            dt.load()
                            raw = dt.copy()
                except Exception:
                    raw = None
            if raw is None:
                raw = self.get_pil(path)
                try:
                    iw0, ih0 = raw.size
                    sc0 = max(640 / iw0, 360 / ih0)
                    nw0, nh0 = max(1, int(round(iw0 * sc0))), max(1, int(round(ih0 * sc0)))
                    res0 = raw.resize((nw0, nh0), Image.Resampling.LANCZOS)
                    l0, t0 = max(0, (nw0 - 640) // 2), max(0, (nh0 - 360) // 2)
                    crop0 = res0.crop((l0, t0, l0 + 640, t0 + 360)).convert("RGB")
                    crop0.save(disk_thumb, format="JPEG", quality=92, optimize=True)
                    raw = crop0
                except Exception:
                    pass

        if raw is None:
            raw = self.get_pil(path)
        iw, ih = raw.size
        # Dopasowanie typu "cover" (16:9 bez czarnych pasków i bez rozciągania proporcji)
        scale = max(target_w / iw, target_h / ih)
        nw = max(1, int(round(iw * scale)))
        nh = max(1, int(round(ih * scale)))
        resized = raw.resize((nw, nh), Image.Resampling.LANCZOS)
        left = max(0, (nw - target_w) // 2)
        top = max(0, (nh - target_h) // 2)
        cropped = resized.crop((left, top, left + target_w, top + target_h))

        photo = ImageTk.PhotoImage(cropped)
        self._thumbs[key] = photo
        while len(self._thumbs) > self.max_thumbs:
            self._thumbs.popitem(last=False)
        return photo


class ZoomableImageCanvas(tk.Frame):
    """
    Kontener zdjęcia oparty na tk.Canvas:
    - NIGDY nie rozpycha layoutu (rozwiązuje bug ucinania zdjęć na pionowym monitorze!).
    - Obsługuje płynny Zoom kółkiem myszy dokładnie w punkt kursora (100% - 1200%).
    - Obsługuje przesuwanie (Pan) lewym przyciskiem myszy po przybliżeniu.
    - Renderuje tylko widoczny wycinek (crop), zapewniając 60 FPS i ostrość LANCZOS.
    """

    def __init__(
        self,
        parent,
        cache: ImageCacheManager,
        image_path: str = "",
        pil_override: Image.Image = None,
        title: str = "",
        bg_canvas: str = "#0a0e14",
        show_header: bool = True,
        on_open_fullscreen=None,
        enable_crosshair_toggle: bool = False,
    ):
        super().__init__(parent, bg=BG_PANEL, highlightbackground=BORDER_SUBTLE, highlightthickness=1)
        self.cache = cache
        self.image_path = image_path
        self.pil_override = pil_override
        self.bg_canvas = bg_canvas
        self.on_open_fullscreen = on_open_fullscreen
        self.show_crosshair = False

        self.zoom = 1.0
        self.min_zoom = 1.0
        self.max_zoom = 12.0
        self.cx_img = 0.0
        self.cy_img = 0.0
        self._center_initialized = False

        self._photo_ref = None
        self._hq_timer = None
        self._resize_timer = None
        self._last_cw = 0
        self._last_ch = 0

        self._drag_start_x = 0
        self._drag_start_y = 0
        self._was_dragged = False
        self.on_zoom_changed = None

        self.grid_columnconfigure(0, weight=1)
        if show_header:
            self.grid_rowconfigure(1, weight=1)
            hdr = tk.Frame(self, bg=BG_HEADER, height=26)
            hdr.grid(row=0, column=0, sticky="ew")
            hdr.grid_propagate(False)

            self.lbl_title = tk.Label(
                hdr, text=title, font=("Segoe UI", 9, "bold"), fg=TEXT_LIGHT, bg=BG_HEADER
            )
            self.lbl_title.pack(side="left", padx=8)

            if on_open_fullscreen:
                btn_fs = tk.Button(
                    hdr, text="⛶ Pełny ekran", font=("Segoe UI", 8, "bold"),
                    bg=BG_CARD, fg=TEXT_LIGHT, activebackground=ACCENT_RED, activeforeground="white",
                    bd=0, padx=7, pady=1, cursor="hand2", command=on_open_fullscreen
                )
                btn_fs.pack(side="right", padx=(3, 5), pady=3)

            if enable_crosshair_toggle:
                self.btn_xhair = tk.Button(
                    hdr, text="🎯 Celownik", font=("Segoe UI", 8, "bold"),
                    bg=BG_CARD, fg=TEXT_LIGHT, activebackground=ACCENT_RED, activeforeground="white",
                    bd=0, padx=7, pady=1, cursor="hand2", command=self.toggle_crosshair
                )
                self.btn_xhair.pack(side="right", padx=3, pady=3)

            self.btn_reset = tk.Button(
                hdr, text="100%", font=("Segoe UI", 8, "bold"),
                bg=BG_HEADER, fg=ACCENT_CYAN, activebackground=BG_CARD, activeforeground="white",
                bd=0, padx=6, pady=1, cursor="hand2", command=self.reset_zoom
            )
            self.btn_reset.pack(side="right", padx=2, pady=3)
            canvas_row = 1
        else:
            self.grid_rowconfigure(0, weight=1)
            self.lbl_title = None
            self.btn_reset = None
            canvas_row = 0

        # width=1, height=1 gwarantuje, że Canvas nigdy nie rozepchnie siatki na pionowym monitorze
        self.canvas = tk.Canvas(self, width=1, height=1, bg=bg_canvas, highlightthickness=0, cursor="hand2")
        self.canvas.grid(row=canvas_row, column=0, sticky="nsew")

        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", lambda e=None: self.reset_zoom())
        self.canvas.bind("<Double-Button-1>", self._on_double_click)

    def _get_source_image(self):
        if self.pil_override is not None:
            return self.pil_override
        if self.image_path and os.path.exists(self.image_path):
            return self.cache.get_pil(self.image_path)
        return None

    def set_image(self, image_path: str = "", pil_override: Image.Image = None, title: str = None):
        self.image_path = image_path
        self.pil_override = pil_override
        self.zoom = 1.0
        self._center_initialized = False
        if title is not None and self.lbl_title is not None:
            self.lbl_title.config(text=title)
        self._update_zoom_ui()
        self.render(high_quality=True)

    def toggle_crosshair(self):
        self.show_crosshair = not self.show_crosshair
        if hasattr(self, "btn_xhair") and self.btn_xhair.winfo_exists():
            self.btn_xhair.config(
                bg=ACCENT_RED if self.show_crosshair else BG_CARD,
                fg="white" if self.show_crosshair else TEXT_LIGHT,
            )
        self.render(high_quality=True)

    def reset_zoom(self):
        self.zoom = 1.0
        self._center_initialized = False
        self._update_zoom_ui()
        self.render(high_quality=True)

    def zoom_by(self, factor: float, pivot_x=None, pivot_y=None):
        img = self._get_source_image()
        if img is None:
            return
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 10 or ch < 10:
            return

        iw, ih = img.size
        if not self._center_initialized:
            self.cx_img = iw / 2.0
            self.cy_img = ih / 2.0
            self._center_initialized = True

        fit_scale = min(cw / iw, ch / ih)
        old_zoom = self.zoom
        new_zoom = max(self.min_zoom, min(self.max_zoom, old_zoom * factor))
        if abs(new_zoom - old_zoom) < 1e-4:
            return

        old_scale = fit_scale * old_zoom
        new_scale = fit_scale * new_zoom

        mx = cw / 2.0 if pivot_x is None else pivot_x
        my = ch / 2.0 if pivot_y is None else pivot_y

        # Utrzymujemy pod kursorem dokładnie ten sam piksel obrazu
        ix = self.cx_img + (mx - cw / 2.0) / old_scale
        iy = self.cy_img + (my - ch / 2.0) / old_scale

        self.zoom = new_zoom
        if self.zoom <= 1.001:
            self.zoom = 1.0
            self.cx_img = iw / 2.0
            self.cy_img = ih / 2.0
        else:
            self.cx_img = ix - (mx - cw / 2.0) / new_scale
            self.cy_img = iy - (my - ch / 2.0) / new_scale

        self._update_zoom_ui()
        self.render(high_quality=False)
        self._schedule_hq_render()

    def _update_zoom_ui(self):
        pct = int(round(self.zoom * 100))
        if self.btn_reset is not None and self.btn_reset.winfo_exists():
            if pct > 100:
                self.btn_reset.config(text=f"🔍 {pct}% (Reset)", fg=ACCENT_GOLD)
            else:
                self.btn_reset.config(text="100%", fg=TEXT_MUTED)
        if self.canvas.winfo_exists():
            self.canvas.config(cursor="fleur" if self.zoom > 1.01 else "hand2")
        if self.on_zoom_changed:
            self.on_zoom_changed(pct)

    def _on_canvas_configure(self, event):
        if abs(event.width - self._last_cw) < 2 and abs(event.height - self._last_ch) < 2:
            return
        self._last_cw = event.width
        self._last_ch = event.height
        if self._resize_timer:
            self.after_cancel(self._resize_timer)
        self.render(high_quality=False)
        self._resize_timer = self.after(90, lambda: self.render(high_quality=True))

    def _on_mousewheel(self, event):
        factor = 1.22 if event.delta > 0 else (1.0 / 1.22)
        self.zoom_by(factor, pivot_x=event.x, pivot_y=event.y)
        return "break"

    def _on_press(self, event):
        self._drag_start_x = event.x
        self._drag_start_y = event.y
        self._was_dragged = False

    def _on_drag(self, event):
        dx = event.x - self._drag_start_x
        dy = event.y - self._drag_start_y
        if abs(dx) + abs(dy) > 4:
            self._was_dragged = True
        if self.zoom <= 1.001:
            return
        img = self._get_source_image()
        if img is None:
            return
        cw = max(1, self.canvas.winfo_width())
        ch = max(1, self.canvas.winfo_height())
        iw, ih = img.size
        scale = min(cw / iw, ch / ih) * self.zoom

        self.cx_img -= dx / scale
        self.cy_img -= dy / scale
        self._drag_start_x = event.x
        self._drag_start_y = event.y
        self.render(high_quality=False)
        self._schedule_hq_render()

    def _on_release(self, event):
        if not self._was_dragged and self.zoom <= 1.01 and self.on_open_fullscreen:
            self.on_open_fullscreen()

    def _on_double_click(self, event):
        if self.zoom > 1.01:
            self.reset_zoom()
        elif self.on_open_fullscreen:
            self.on_open_fullscreen()

    def _schedule_hq_render(self):
        if self._hq_timer:
            self.after_cancel(self._hq_timer)
        self._hq_timer = self.after(110, lambda: self.render(high_quality=True))

    def render(self, high_quality: bool = True):
        if not self.canvas.winfo_exists():
            return
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 16 or ch < 16:
            return

        self.canvas.delete("all")
        img = self._get_source_image()
        if img is None:
            self.canvas.create_text(
                cw // 2, ch // 2,
                text="Brak zdjęcia", fill=TEXT_MUTED, font=("Segoe UI", 10, "italic")
            )
            return

        iw, ih = img.size
        if iw <= 0 or ih <= 0:
            return

        if not self._center_initialized:
            self.cx_img = iw / 2.0
            self.cy_img = ih / 2.0
            self._center_initialized = True

        fit_scale = min(cw / iw, ch / ih)
        scale = fit_scale * self.zoom

        disp_w = iw * scale
        disp_h = ih * scale
        half_vis_w = (cw / 2.0) / scale
        half_vis_h = (ch / 2.0) / scale

        if disp_w <= cw:
            self.cx_img = iw / 2.0
        else:
            self.cx_img = max(half_vis_w, min(iw - half_vis_w, self.cx_img))

        if disp_h <= ch:
            self.cy_img = ih / 2.0
        else:
            self.cy_img = max(half_vis_h, min(ih - half_vis_h, self.cy_img))

        src_x0 = max(0, int(math.floor(self.cx_img - half_vis_w)))
        src_y0 = max(0, int(math.floor(self.cy_img - half_vis_h)))
        src_x1 = min(iw, int(math.ceil(self.cx_img + half_vis_w)))
        src_y1 = min(ih, int(math.ceil(self.cy_img + half_vis_h)))

        if src_x1 <= src_x0 or src_y1 <= src_y0:
            return

        sub = img.crop((src_x0, src_y0, src_x1, src_y1))
        dst_w = max(1, int(round((src_x1 - src_x0) * scale)))
        dst_h = max(1, int(round((src_y1 - src_y0) * scale)))

        if scale >= 3.5:
            resample = Image.Resampling.NEAREST
        elif high_quality:
            resample = Image.Resampling.LANCZOS if scale < 1.0 else Image.Resampling.BICUBIC
        else:
            resample = Image.Resampling.BILINEAR

        resized = sub.resize((dst_w, dst_h), resample)
        self._photo_ref = ImageTk.PhotoImage(resized)

        draw_x = int(round(cw / 2.0 + (src_x0 - self.cx_img) * scale))
        draw_y = int(round(ch / 2.0 + (src_y0 - self.cy_img) * scale))
        self.canvas.create_image(draw_x, draw_y, anchor="nw", image=self._photo_ref)

        if self.show_crosshair:
            mx, my = cw // 2, ch // 2
            self.canvas.create_line(0, my, cw, my, fill=ACCENT_CYAN, width=1, dash=(4, 4))
            self.canvas.create_line(mx, 0, mx, ch, fill=ACCENT_CYAN, width=1, dash=(4, 4))
            self.canvas.create_oval(mx - 5, my - 5, mx + 5, my + 5, outline=ACCENT_RED, width=2)


class LineupApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Valorant Lineup Manager Pro v2.0")
        self.root.geometry("1220x780")
        self.root.minsize(420, 520)
        self.root.configure(bg=BG_DARK)

        for ico_candidate in (
            os.path.join(getattr(sys, "_MEIPASS", APP_DIR), "logoapk.ico"),
            os.path.join(APP_DIR, "logoapk.ico"),
            os.path.join(os.path.dirname(APP_DIR), "logoapk.ico"),
        ):
            if os.path.exists(ico_candidate):
                try:
                    self.root.iconbitmap(ico_candidate)
                    break
                except Exception:
                    pass

        self.cache = ImageCacheManager()
        self.agenci, self.mapy = wczytaj_konfiguracje()
        self.lineups_index = []
        self.przeladuj_indeks_bazy()

        # Stan filtrów galerii
        self.filtr_agent = "Wszyscy"
        self.filtr_mapa = "EMPTY"
        self.filtr_tekst = ""
        self.filtr_site = "Wszystkie"
        self.filtr_strona = "Wszystkie"
        self.filtr_typ = "Wszystkie"
        self.filtr_tylko_ulubione = False
        self.filtry_zwiniete = False

        # Stan widoku i okna
        self.current_view = "main"
        self.active_folder = ""
        self.detail_layout_mode = "auto"  # "auto" | "vertical" | "horizontal" | "grid2x2"
        self.always_on_top = False
        self.window_opacity = 1.0
        self.compact_mode = False
        self._saved_geometry = "1220x780"

        self.resize_timer = None
        self._last_root_w = 0
        self._last_root_h = 0
        self._gallery_is_narrow = None
        self._detail_effective_layout = None
        self.image_refs = []

        self._skonfiguruj_style()

        # Główna struktura: stały pasek narzędzi u góry + dynamiczny obszar widoku poniżej
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        self._zbuduj_gorny_pasek()
        self.content_frame = tk.Frame(self.root, bg=BG_DARK)
        self.content_frame.grid(row=1, column=0, sticky="nsew")

        self.root.bind("<Configure>", self.on_window_resize)
        self.root.bind("<F8>", lambda e=None: self.przelacz_always_on_top())
        self.root.bind("<F9>", lambda e=None: self.przelacz_tryb_kompaktowy())

        self.pokaz_ekran_glowny()

    def _skonfiguruj_style(self):
        self.style = ttk.Style()
        self.style.theme_use("default")
        self.style.configure(
            "TCombobox",
            fieldbackground=BG_INPUT,
            background=ACCENT_RED,
            foreground="white",
            arrowcolor="white",
            selectbackground=ACCENT_RED,
            selectforeground="white",
            padding=4,
        )
        self.style.map(
            "TCombobox",
            fieldbackground=[("readonly", BG_INPUT)],
            foreground=[("readonly", "white")],
            selectbackground=[("readonly", BG_INPUT)],
            selectforeground=[("readonly", "white")],
        )
        self.root.option_add("*TCombobox*Listbox.background", BG_INPUT)
        self.root.option_add("*TCombobox*Listbox.foreground", "white")
        self.root.option_add("*TCombobox*Listbox.selectBackground", ACCENT_RED)
        self.root.option_add("*TCombobox*Listbox.selectForeground", "white")

    def _zbuduj_gorny_pasek(self):
        self.top_bar = tk.Frame(self.root, bg=BG_HEADER, height=48, highlightbackground=BORDER_SUBTLE, highlightthickness=1)
        self.top_bar.grid(row=0, column=0, sticky="ew")
        self.top_bar.pack_propagate(False)

        self.lbl_brand = tk.Label(
            self.top_bar,
            text="// VALORANT LINEUP MANAGER",
            font=("Impact", 18),
            fg=ACCENT_RED,
            bg=BG_HEADER,
            cursor="hand2",
        )
        self.lbl_brand.pack(side="left", padx=16)
        self.lbl_brand.bind("<Button-1>", lambda e: self.pokaz_ekran_glowny())

        right_tools = tk.Frame(self.top_bar, bg=BG_HEADER)
        right_tools.pack(side="right", padx=10)

        self.btn_pin = tk.Button(
            right_tools,
            text="📌 Na wierzchu [F8]",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
            activebackground=ACCENT_RED,
            activeforeground="white",
            bd=0,
            padx=10,
            pady=5,
            cursor="hand2",
            command=self.przelacz_always_on_top,
        )
        self.btn_pin.pack(side="right", padx=3)

        self.btn_opacity = tk.Button(
            right_tools,
            text="◐ 100%",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=TEXT_MUTED,
            activebackground=BG_CARD_HOVER,
            activeforeground="white",
            bd=0,
            padx=8,
            pady=5,
            cursor="hand2",
            command=self.przelacz_przezroczystosc,
        )
        self.btn_opacity.pack(side="right", padx=3)

        self.btn_compact = tk.Button(
            right_tools,
            text="⚡ Pion / Kompakt [F9]",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
            activebackground=ACCENT_RED,
            activeforeground="white",
            bd=0,
            padx=10,
            pady=5,
            cursor="hand2",
            command=self.przelacz_tryb_kompaktowy,
        )
        self.btn_compact.pack(side="right", padx=3)

        self.btn_quick_add = tk.Button(
            right_tools,
            text="＋ Dodaj",
            font=("Segoe UI", 9, "bold"),
            bg=ACCENT_RED,
            fg="white",
            activebackground=ACCENT_RED_HOVER,
            activeforeground="white",
            bd=0,
            padx=10,
            pady=5,
            cursor="hand2",
            command=lambda: self.pokaz_ekran_dodawania(edit_folder=None),
        )
        self.btn_quick_add.pack(side="right", padx=(3, 6))

    def _aktualizuj_responsywnosc_paska(self, width: int):
        if width < 640:
            self.lbl_brand.config(text="// LINEUPS", font=("Impact", 15))
            self.btn_pin.config(text="📌" if not self.always_on_top else "📌 ON")
            self.btn_compact.config(text="⚡ Pion")
        elif width < 860:
            self.lbl_brand.config(text="// VALORANT LINEUPS", font=("Impact", 16))
            self.btn_pin.config(text="📌 Przypnij" if not self.always_on_top else "📌 Przypięte")
            self.btn_compact.config(text="⚡ Kompakt")
        else:
            self.lbl_brand.config(text="// VALORANT LINEUP MANAGER", font=("Impact", 18))
            self.btn_pin.config(text="📌 Na wierzchu [F8]" if not self.always_on_top else "📌 Przypięte [F8]")
            self.btn_compact.config(text="⚡ Pion / Kompakt [F9]" if not self.compact_mode else "⚡ Zwykłe okno [F9]")

    def przelacz_always_on_top(self):
        self.always_on_top = not self.always_on_top
        self.root.attributes("-topmost", self.always_on_top)
        self.btn_pin.config(
            bg=ACCENT_RED if self.always_on_top else BG_CARD,
            fg="white" if self.always_on_top else TEXT_LIGHT,
        )
        self._aktualizuj_responsywnosc_paska(self.root.winfo_width())

    def przelacz_przezroczystosc(self):
        levels = [1.0, 0.9, 0.78]
        try:
            idx = levels.index(self.window_opacity)
            self.window_opacity = levels[(idx + 1) % len(levels)]
        except ValueError:
            self.window_opacity = 1.0
        self.root.attributes("-alpha", self.window_opacity)
        pct = int(round(self.window_opacity * 100))
        self.btn_opacity.config(
            text=f"◐ {pct}%",
            fg=ACCENT_CYAN if pct < 100 else TEXT_MUTED,
        )

    def przelacz_tryb_kompaktowy(self):
        self.compact_mode = not self.compact_mode
        if self.compact_mode:
            self._saved_geometry = self.root.geometry()
            # Wąski pionowy układ idealny na drugi monitor lub bok ekranu
            sh = max(680, min(1000, self.root.winfo_screenheight() - 90))
            self.root.geometry(f"540x{sh}")
            if not self.always_on_top:
                self.przelacz_always_on_top()
        else:
            if self._saved_geometry:
                self.root.geometry(self._saved_geometry)
        self.btn_compact.config(
            bg=ACCENT_RED if self.compact_mode else BG_CARD,
            fg="white" if self.compact_mode else TEXT_LIGHT,
        )
        self._aktualizuj_responsywnosc_paska(self.root.winfo_width())

    def przeladuj_indeks_bazy(self):
        self.lineups_index = []
        if not os.path.exists(BASE_DIR):
            return
        folders = sorted(
            [f for f in os.listdir(BASE_DIR) if os.path.isdir(os.path.join(BASE_DIR, f))]
        )
        for folder in folders:
            full = os.path.join(BASE_DIR, folder)
            if os.path.exists(os.path.join(full, "okladka.png")) or os.path.exists(os.path.join(full, "szczegol_1.png")):
                self.lineups_index.append(wczytaj_info_lineupu(full))

    def odswiez_listy(self):
        self.agenci, self.mapy = wczytaj_konfiguracje()

    def wyczysc_widok(self):
        if hasattr(self, "lightbox_frame") and self.lightbox_frame and self.lightbox_frame.winfo_exists():
            self.lightbox_frame.destroy()
        self.lightbox_frame = None
        self.image_refs.clear()
        self.scroll_canvas = None
        self.scrollable_inner = None

        for key in (
            "<Left>", "<Right>", "<Escape>", "<Control-v>", "<Control-V>", "<BackSpace>",
            "<KeyPress-1>", "<KeyPress-2>", "<KeyPress-3>", "<KeyPress-4>",
            "<KeyPress-c>", "<KeyPress-C>", "<KeyPress-r>", "<KeyPress-R>", "<KeyPress-0>",
        ):
            self.root.unbind(key)
        self.root.unbind_all("<MouseWheel>")

        for widget in self.content_frame.winfo_children():
            widget.destroy()

    def _utworz_przewijany_kontener(self, parent, bg=BG_DARK):
        wrapper = tk.Frame(parent, bg=bg)
        wrapper.pack(fill="both", expand=True)

        canvas = tk.Canvas(wrapper, bg=bg, highlightthickness=0)
        scrollbar = tk.Scrollbar(wrapper, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=bg)

        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        def _sync_scrollregion(_event=None):
            if canvas.winfo_exists():
                canvas.configure(scrollregion=canvas.bbox("all"))

        def _sync_width(event):
            if canvas.winfo_exists():
                canvas.itemconfig(win_id, width=event.width)

        inner.bind("<Configure>", _sync_scrollregion)
        canvas.bind("<Configure>", _sync_width)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.scroll_canvas = canvas
        self.scrollable_inner = inner
        self.root.bind_all("<MouseWheel>", self._global_mousewheel)
        return canvas, inner

    def _global_mousewheel(self, event):
        if self.current_view == "lightbox":
            return
        if not self.scroll_canvas or not self.scroll_canvas.winfo_exists():
            return
        # Nie przewijaj listy, jeśli zawartość mieści się w całości w oknie
        if self.scrollable_inner and self.scrollable_inner.winfo_exists():
            if self.scrollable_inner.winfo_reqheight() <= self.scroll_canvas.winfo_height():
                return
        # Sprawdź czy kursor nie jest nad Comboboxem lub Listboxem
        hovered = self.root.winfo_containing(event.x_root, event.y_root)
        if hovered is not None and isinstance(hovered, tk.Listbox):
            return
        self.scroll_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def on_window_resize(self, event):
        if event.widget != self.root:
            return
        # Ignorujemy samo przesuwanie okna myszką bez zmiany rozmiaru (brak zbędnego migotania!)
        if abs(event.width - self._last_root_w) < 4 and abs(event.height - self._last_root_h) < 4:
            return
        self._last_root_w = event.width
        self._last_root_h = event.height
        self._aktualizuj_responsywnosc_paska(event.width)

        if self.resize_timer:
            self.root.after_cancel(self.resize_timer)
        self.resize_timer = self.root.after(130, self.delayed_resize)

    def delayed_resize(self):
        if not self.root.winfo_exists():
            return
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        if self.current_view == "main":
            is_narrow = w < 820
            if getattr(self, "_main_is_narrow", None) != is_narrow:
                self.pokaz_ekran_glowny()
        elif self.current_view == "galeria":
            want_narrow = w < 860
            if self._gallery_is_narrow != want_narrow:
                self.pokaz_ekran_galerii(rebuild=True, reset_filters=False)
            else:
                self.pokaz_ekran_galerii(rebuild=False)
        elif self.current_view == "szczegoly":
            eff = self._oblicz_uklad_szczegolow(w, h)
            if eff != self._detail_effective_layout:
                self._przebuduj_siatke_szczegolow()

    # =========================================================================
    # EKRAN GŁÓWNY (DASHBOARD)
    # =========================================================================
    def pokaz_ekran_glowny(self):
        self.current_view = "main"
        self.wyczysc_widok()
        self.odswiez_listy()
        self.przeladuj_indeks_bazy()

        w = max(800, self.root.winfo_width()) if self._last_root_w == 0 else self.root.winfo_width()
        is_narrow = w < 820
        self._main_is_narrow = is_narrow

        _, container = self._utworz_przewijany_kontener(self.content_frame, bg=BG_DARK)
        pad_x = 18 if is_narrow else 36
        body = tk.Frame(container, bg=BG_DARK)
        body.pack(fill="both", expand=True, padx=pad_x, pady=22)

        if is_narrow:
            body.grid_columnconfigure(0, weight=1)
            left_panel = tk.Frame(body, bg=BG_DARK)
            left_panel.grid(row=0, column=0, sticky="ew", pady=(0, 18))
            right_panel = tk.Frame(body, bg=BG_PANEL, highlightbackground=BORDER_SUBTLE, highlightthickness=1, padx=18, pady=18)
            right_panel.grid(row=1, column=0, sticky="ew")
        else:
            body.grid_columnconfigure(0, weight=5)
            body.grid_columnconfigure(1, weight=6)
            left_panel = tk.Frame(body, bg=BG_DARK)
            left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 18))
            right_panel = tk.Frame(body, bg=BG_PANEL, highlightbackground=BORDER_SUBTLE, highlightthickness=1, padx=22, pady=20)
            right_panel.grid(row=0, column=1, sticky="nsew", padx=(18, 0))

        tk.Label(
            left_panel,
            text="TWOJA BAZA TAKTYCZNA",
            font=("Segoe UI", 10, "bold"),
            fg=ACCENT_RED,
            bg=BG_DARK,
        ).pack(anchor="w", pady=(0, 10))

        self._stworz_przycisk_menu(
            left_panel,
            "🎯  PRZEGLĄDAJ BAZĘ LINEUPÓW",
            "Szybki wybór mapy, filtry Site A/B/C, Oneway/Molly i podgląd z Zoomem",
            primary=True,
            command=lambda: self.pokaz_ekran_galerii(rebuild=True, reset_filters=True),
        )
        self._stworz_przycisk_menu(
            left_panel,
            "＋  DODAJ NOWY LINEUP",
            "Wklejanie ze schowka (Ctrl+V), podgląd kroków i auto-okładka",
            primary=False,
            command=lambda: self.pokaz_ekran_dodawania(edit_folder=None),
        )
        self._stworz_przycisk_menu(
            left_panel,
            "★  ZARZĄDZAJ KATEGORIAMI (AGENT / MAPA)",
            "Przypinaj ulubionych mainów na górze listy i dodawaj nowe mapy",
            primary=False,
            command=self.pokaz_ekran_ustawien,
        )

        # Sekcja narzędzi i kopii zapasowej ZIP
        backup_box = tk.Frame(left_panel, bg=BG_PANEL, highlightbackground=BORDER_SUBTLE, highlightthickness=1, padx=14, pady=12)
        backup_box.pack(fill="x", pady=(10, 0))
        tk.Label(
            backup_box,
            text="KOPIA ZAPASOWA I PLIKI",
            font=("Segoe UI", 9, "bold"),
            fg=TEXT_MUTED,
            bg=BG_PANEL,
        ).pack(anchor="w", pady=(0, 8))

        b_row = tk.Frame(backup_box, bg=BG_PANEL)
        b_row.pack(fill="x")
        tk.Button(
            b_row,
            text="📦 Eksportuj ZIP",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
            activebackground=ACCENT_RED,
            activeforeground="white",
            bd=0,
            padx=10,
            pady=7,
            cursor="hand2",
            command=self.eksportuj_baze_zip,
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        tk.Button(
            b_row,
            text="📥 Importuj ZIP",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
            activebackground=ACCENT_RED,
            activeforeground="white",
            bd=0,
            padx=10,
            pady=7,
            cursor="hand2",
            command=self.importuj_baze_zip,
        ).pack(side="left", fill="x", expand=True, padx=4)

        tk.Button(
            b_row,
            text="📂 Folder danych",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
            activebackground=BG_CARD_HOVER,
            activeforeground="white",
            bd=0,
            padx=10,
            pady=7,
            cursor="hand2",
            command=self.otworz_folder_danych,
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        # Prawy panel: Statystyki + Szybki start w mecz (1 kliknięciem w mapę lub agenta!)
        tk.Label(
            right_panel,
            text="STATYSTYKI I SZYBKI START MECZOWY",
            font=("Segoe UI", 10, "bold"),
            fg=ACCENT_RED,
            bg=BG_PANEL,
        ).pack(anchor="w", pady=(0, 12))

        total = len(self.lineups_index)
        fav_count = sum(1 for item in self.lineups_index if item.get("ulubiony"))

        stats_grid = tk.Frame(right_panel, bg=BG_PANEL)
        stats_grid.pack(fill="x", pady=(0, 14))
        for col_i in range(4):
            stats_grid.grid_columnconfigure(col_i, weight=1, uniform="stat")

        self._karta_statystyki(stats_grid, 0, str(total), "Lineupów", ACCENT_RED)
        self._karta_statystyki(stats_grid, 1, str(fav_count), "Ulubionych ★", ACCENT_GOLD)
        self._karta_statystyki(stats_grid, 2, str(len(self.agenci)), "Agentów", TEXT_LIGHT)
        self._karta_statystyki(stats_grid, 3, str(len(self.mapy)), "Map", TEXT_LIGHT)

        # Liczniki wg agentów i map
        by_agent = {}
        by_map = {}
        for item in self.lineups_index:
            ag_clean = clean_agent_name(item["agent"])
            mp = item["mapa"]
            by_agent[ag_clean] = by_agent.get(ag_clean, 0) + 1
            by_map[mp] = by_map.get(mp, 0) + 1

        if by_agent:
            tk.Label(
                right_panel,
                text="SZYBKI WYBÓR AGENTA:",
                font=("Segoe UI", 9, "bold"),
                fg=TEXT_MUTED,
                bg=BG_PANEL,
            ).pack(anchor="w", pady=(4, 6))
            ag_wrap = tk.Frame(right_panel, bg=BG_PANEL)
            ag_wrap.pack(fill="x", pady=(0, 12))
            for ag_name, cnt in sorted(by_agent.items(), key=lambda kv: (-kv[1], kv[0])):
                display_ag = self._znajdz_nazwe_agenta_w_liscie(ag_name)
                tk.Button(
                    ag_wrap,
                    text=f"{display_ag} ({cnt})",
                    font=("Segoe UI", 9, "bold"),
                    bg=BG_CARD,
                    fg=TEXT_LIGHT,
                    activebackground=ACCENT_RED,
                    activeforeground="white",
                    bd=0,
                    padx=10,
                    pady=5,
                    cursor="hand2",
                    command=lambda a=display_ag: self.otworz_galerie_z_filtrem(agent=a, mapa="Wszystkie"),
                ).pack(side="left", padx=(0, 6), pady=3)

        if by_map:
            tk.Label(
                right_panel,
                text="SZYBKI START — KLIKNIJ MAPĘ Z EKRANU ŁADOWANIA MECZU:",
                font=("Segoe UI", 9, "bold"),
                fg=TEXT_MUTED,
                bg=BG_PANEL,
            ).pack(anchor="w", pady=(4, 6))
            mp_grid = tk.Frame(right_panel, bg=BG_PANEL)
            mp_grid.pack(fill="x")
            cols = 3
            for c in range(cols):
                mp_grid.grid_columnconfigure(c, weight=1, uniform="mapjump")
            sorted_maps = sorted(by_map.items(), key=lambda kv: (-kv[1], kv[0]))
            for idx, (m_name, cnt) in enumerate(sorted_maps):
                btn = tk.Button(
                    mp_grid,
                    text=f"{m_name.upper()}  ({cnt})",
                    font=("Segoe UI", 9, "bold"),
                    bg=BG_CARD,
                    fg=TEXT_LIGHT,
                    activebackground=ACCENT_RED,
                    activeforeground="white",
                    bd=0,
                    pady=8,
                    cursor="hand2",
                    command=lambda m=m_name: self.otworz_galerie_z_filtrem(mapa=m),
                )
                btn.grid(row=idx // cols, column=idx % cols, sticky="ew", padx=3, pady=3)

    def _znajdz_nazwe_agenta_w_liscie(self, clean_name: str) -> str:
        for a in self.agenci:
            if clean_agent_name(a).lower() == clean_name.lower():
                return a
        return clean_name

    def _stworz_przycisk_menu(self, parent, title, subtitle, primary, command):
        bg_norm = ACCENT_RED if primary else BG_CARD
        bg_hov = ACCENT_RED_HOVER if primary else BG_CARD_HOVER
        sub_fg = "#ffe3e6" if primary else TEXT_MUTED

        box = tk.Frame(parent, bg=bg_norm, padx=16, pady=13, cursor="hand2")
        box.pack(fill="x", pady=6)

        l1 = tk.Label(box, text=title, font=("Segoe UI", 12, "bold"), fg="white", bg=bg_norm, cursor="hand2")
        l1.pack(anchor="w")
        l2 = tk.Label(box, text=subtitle, font=("Segoe UI", 9), fg=sub_fg, bg=bg_norm, cursor="hand2")
        l2.pack(anchor="w", pady=(2, 0))

        def _enter(_e):
            for w in (box, l1, l2):
                w.config(bg=bg_hov)

        def _leave(_e):
            for w in (box, l1, l2):
                w.config(bg=bg_norm)

        for w in (box, l1, l2):
            w.bind("<Enter>", _enter)
            w.bind("<Leave>", _leave)
            w.bind("<Button-1>", lambda _e: command())

    def _karta_statystyki(self, parent, col, value, label, color):
        card = tk.Frame(parent, bg=BG_CARD, pady=10, padx=6)
        card.grid(row=0, column=col, sticky="ew", padx=3)
        tk.Label(card, text=value, font=("Impact", 20), fg=color, bg=BG_CARD).pack()
        tk.Label(card, text=label, font=("Segoe UI", 8, "bold"), fg=TEXT_MUTED, bg=BG_CARD).pack()

    def otworz_folder_danych(self):
        try:
            if sys.platform == "win32":
                os.startfile(BASE_DIR)
        except Exception as e:
            messagebox.showerror("Błąd", str(e))

    def otworz_galerie_z_filtrem(self, agent="Wszyscy", mapa="Wszystkie"):
        self.filtr_agent = agent
        self.filtr_mapa = mapa
        self.filtr_tekst = ""
        self.filtr_site = "Wszystkie"
        self.filtr_strona = "Wszystkie"
        self.filtr_typ = "Wszystkie"
        self.filtr_tylko_ulubione = False
        self.pokaz_ekran_galerii(rebuild=True, reset_filters=False)

    # =========================================================================
    # KOPIA ZAPASOWA ZIP (EKSPORT / IMPORT)
    # =========================================================================
    def eksportuj_baze_zip(self):
        default_name = f"valorant_lineups_backup_{time.strftime('%Y%m%d')}.zip"
        target_zip = filedialog.asksaveasfilename(
            title="Zapisz kopię zapasową lineupów (ZIP)",
            defaultextension=".zip",
            initialfile=default_name,
            filetypes=[("Archiwum ZIP", "*.zip")],
        )
        if not target_zip:
            return

        prog_win, lbl_info, pbar = self._otworz_okno_postepu("Eksportowanie bazy do ZIP...")

        def _worker():
            try:
                files_to_pack = []
                if os.path.exists(CONFIG_FILE):
                    files_to_pack.append((CONFIG_FILE, "config_lineups.txt"))
                if os.path.exists(BASE_DIR):
                    for root_dir, _, files in os.walk(BASE_DIR):
                        for fn in files:
                            full_p = os.path.join(root_dir, fn)
                            rel_p = os.path.relpath(full_p, APP_DIR)
                            files_to_pack.append((full_p, rel_p))

                total = max(1, len(files_to_pack))
                with zipfile.ZipFile(target_zip, "w", compression=zipfile.ZIP_STORED) as zf:
                    for i, (src, arc) in enumerate(files_to_pack, start=1):
                        zf.write(src, arcname=arc)
                        pct = int(i * 100 / total)
                        self.root.after(0, lambda p=pct, c=i, t=total: self._aktualizuj_postep(lbl_info, pbar, p, f"Pakowanie plików: {c} / {t}"))

                self.root.after(0, lambda: self._zakoncz_postep(prog_win, f"Kopia zapasowa ({len(self.lineups_index)} lineupów) zapisana pomyślnie!"))
            except Exception as err:
                self.root.after(0, lambda e=str(err): (prog_win.destroy(), messagebox.showerror("Błąd eksportu", e)))

        threading.Thread(target=_worker, daemon=True).start()

    def importuj_baze_zip(self):
        src_zip = filedialog.askopenfilename(
            title="Wybierz plik kopii zapasowej ZIP",
            filetypes=[("Archiwum ZIP", "*.zip")],
        )
        if not src_zip:
            return

        prog_win, lbl_info, pbar = self._otworz_okno_postepu("Importowanie bazy z ZIP...")

        def _worker():
            try:
                added_lineups = 0
                with zipfile.ZipFile(src_zip, "r") as zf:
                    members = zf.namelist()
                    lineup_entries = [m for m in members if m.replace("\\", "/").startswith("lineups_data/")]
                    if not lineup_entries and "config_lineups.txt" not in members:
                        raise ValueError("Wybrane archiwum ZIP nie zawiera folderu lineups_data ani pliku config_lineups.txt.")

                    total = max(1, len(members))
                    imported_ids = set()
                    for i, member in enumerate(members, start=1):
                        norm_m = member.replace("\\", "/").strip("/")
                        if not norm_m or ".." in norm_m.split("/"):
                            continue

                        if norm_m == "config_lineups.txt":
                            raw_cfg = zf.read(member).decode("utf-8", errors="ignore")
                            self._scal_konfiguracje_z_tekstu(raw_cfg)
                        elif norm_m.startswith("lineups_data/"):
                            parts = norm_m.split("/")
                            if len(parts) >= 3:
                                lid = parts[1]
                                imported_ids.add(lid)
                                dst_path = os.path.join(APP_DIR, *parts)
                                os.makedirs(os.path.dirname(dst_path), exist_ok=True)
                                with zf.open(member) as src_f, open(dst_path, "wb") as dst_f:
                                    shutil.copyfileobj(src_f, dst_f)

                        pct = int(i * 100 / total)
                        self.root.after(0, lambda p=pct, c=i, t=total: self._aktualizuj_postep(lbl_info, pbar, p, f"Wypakowywanie: {c} / {t}"))

                    added_lineups = len(imported_ids)

                def _finish():
                    self.cache.clear_all()
                    self.odswiez_listy()
                    self.przeladuj_indeks_bazy()
                    self._zakoncz_postep(prog_win, f"Zaimportowano / zaktualizowano {added_lineups} lineupów!")
                    self.pokaz_ekran_glowny()

                self.root.after(0, _finish)
            except Exception as err:
                self.root.after(0, lambda e=str(err): (prog_win.destroy(), messagebox.showerror("Błąd importu", e)))

        threading.Thread(target=_worker, daemon=True).start()

    def _scal_konfiguracje_z_tekstu(self, raw_cfg: str):
        cur_ag, cur_mp = wczytaj_konfiguracje()
        imp_ag, imp_mp = [], []
        for line in raw_cfg.splitlines():
            if line.startswith("AGENCI:"):
                imp_ag = [x.strip() for x in line.replace("AGENCI:", "", 1).split(",") if x.strip()]
            elif line.startswith("MAPY:"):
                imp_mp = [x.strip() for x in line.replace("MAPY:", "", 1).split(",") if x.strip()]
        merged_ag = posortuj_agentow_z_gwiazdkami(cur_ag + imp_ag)
        merged_mp = sorted(set(cur_mp + imp_mp), key=lambda s: s.lower())
        zapisz_konfiguracje(merged_ag, merged_mp)

    def _otworz_okno_postepu(self, tytul: str):
        win = tk.Toplevel(self.root)
        win.title(tytul)
        win.geometry("380x130")
        win.configure(bg=BG_PANEL)
        win.transient(self.root)
        win.grab_set()
        win.resizable(False, False)

        lbl = tk.Label(win, text=tytul, font=("Segoe UI", 10, "bold"), fg=TEXT_LIGHT, bg=BG_PANEL)
        lbl.pack(pady=(22, 10))
        pbar = ttk.Progressbar(win, orient="horizontal", length=320, mode="determinate", maximum=100)
        pbar.pack(pady=6)
        return win, lbl, pbar

    def _aktualizuj_postep(self, lbl, pbar, pct, text):
        if lbl.winfo_exists():
            lbl.config(text=text)
            pbar["value"] = pct

    def _zakoncz_postep(self, win, komunikat):
        if win.winfo_exists():
            win.destroy()
        messagebox.showinfo("Gotowe", komunikat)

    # =========================================================================
    # ZARZĄDZANIE KATEGORIAMI (AGENCI / MAPY)
    # =========================================================================
    def pokaz_ekran_ustawien(self):
        self.current_view = "ustawienia"
        self.wyczysc_widok()
        self.odswiez_listy()

        top_nav = tk.Frame(self.content_frame, bg=BG_DARK)
        top_nav.pack(fill="x", padx=20, pady=(12, 4))
        tk.Button(
            top_nav, text="← Menu Główne", font=("Segoe UI", 10, "bold"),
            bg=BG_CARD, fg=TEXT_LIGHT, bd=0, padx=12, pady=6, cursor="hand2",
            command=self.pokaz_ekran_glowny
        ).pack(side="left")

        tk.Label(
            top_nav, text="ZARZĄDZAJ KATEGORIAMI", font=("Segoe UI", 15, "bold"),
            fg=ACCENT_RED, bg=BG_DARK
        ).pack(side="left", padx=18)

        main_settings_frame = tk.Frame(self.content_frame, bg=BG_DARK)
        main_settings_frame.pack(fill="both", expand=True, padx=24, pady=12)
        main_settings_frame.grid_columnconfigure(0, weight=1)
        main_settings_frame.grid_columnconfigure(1, weight=1)
        main_settings_frame.grid_rowconfigure(0, weight=1)

        # Panel Agentów
        agent_box = tk.LabelFrame(
            main_settings_frame, text=" Agenci (★ ulubieni zawsze na górze) ",
            font=("Segoe UI", 11, "bold"), fg=TEXT_LIGHT, bg=BG_PANEL, bd=1, padx=14, pady=14
        )
        agent_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        self.list_agents = tk.Listbox(
            agent_box, bg=BG_INPUT, fg="white", font=("Segoe UI", 10),
            bd=0, highlightthickness=0, selectbackground=ACCENT_RED
        )
        self.list_agents.pack(fill="both", expand=True, pady=5)
        for a in self.agenci:
            self.list_agents.insert(tk.END, a)
        self.list_agents.bind("<Double-Button-1>", lambda e: self.przelacz_ulubionego())

        entry_agent_frame = tk.Frame(agent_box, bg=BG_PANEL)
        entry_agent_frame.pack(fill="x", pady=6)
        self.entry_new_agent = tk.Entry(
            entry_agent_frame, font=("Segoe UI", 10), bg=BG_INPUT, fg="white", bd=1, insertbackground="white"
        )
        self.entry_new_agent.pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=4)
        self.entry_new_agent.bind("<Return>", lambda e: self.dodaj_agenta())

        tk.Button(
            entry_agent_frame, text="Dodaj", bg=ACCENT_RED, fg="white", bd=0,
            padx=12, pady=5, font=("Segoe UI", 9, "bold"), cursor="hand2", command=self.dodaj_agenta
        ).pack(side="right")

        tk.Button(
            agent_box, text="★ Przełącz ulubionego (lub kliknij 2x)", bg=BG_CARD, fg=ACCENT_GOLD,
            font=("Segoe UI", 9, "bold"), bd=0, pady=6, cursor="hand2", command=self.przelacz_ulubionego
        ).pack(fill="x", pady=2)

        tk.Button(
            agent_box, text="Usuń zaznaczonego agenta", bg=DANGER_BG, fg=ACCENT_RED,
            font=("Segoe UI", 9, "bold"), bd=0, pady=6, cursor="hand2", command=self.usun_agenta
        ).pack(fill="x", pady=2)

        # Panel Map
        map_box = tk.LabelFrame(
            main_settings_frame, text=" Mapy (Alfabetycznie) ",
            font=("Segoe UI", 11, "bold"), fg=TEXT_LIGHT, bg=BG_PANEL, bd=1, padx=14, pady=14
        )
        map_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self.list_maps = tk.Listbox(
            map_box, bg=BG_INPUT, fg="white", font=("Segoe UI", 10),
            bd=0, highlightthickness=0, selectbackground=ACCENT_RED
        )
        self.list_maps.pack(fill="both", expand=True, pady=5)
        for m in self.mapy:
            self.list_maps.insert(tk.END, m)

        entry_map_frame = tk.Frame(map_box, bg=BG_PANEL)
        entry_map_frame.pack(fill="x", pady=6)
        self.entry_new_map = tk.Entry(
            entry_map_frame, font=("Segoe UI", 10), bg=BG_INPUT, fg="white", bd=1, insertbackground="white"
        )
        self.entry_new_map.pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=4)
        self.entry_new_map.bind("<Return>", lambda e: self.dodaj_mape())

        tk.Button(
            entry_map_frame, text="Dodaj", bg=ACCENT_RED, fg="white", bd=0,
            padx=12, pady=5, font=("Segoe UI", 9, "bold"), cursor="hand2", command=self.dodaj_mape
        ).pack(side="right")

        tk.Button(
            map_box, text="Usuń zaznaczoną mapę", bg=DANGER_BG, fg=ACCENT_RED,
            font=("Segoe UI", 9, "bold"), bd=0, pady=6, cursor="hand2", command=self.usun_mape
        ).pack(fill="x", pady=4)

    def przelacz_ulubionego(self):
        zaznaczony = self.list_agents.curselection()
        if not zaznaczony:
            return
        nazwa = self.list_agents.get(zaznaczony[0])
        self.agenci.remove(nazwa)
        base = clean_agent_name(nazwa)
        nowa_nazwa = base if nazwa.startswith("★") else f"★ {base}"
        self.agenci.append(nowa_nazwa)
        self.agenci = posortuj_agentow_z_gwiazdkami(self.agenci)
        zapisz_konfiguracje(self.agenci, self.mapy)
        self.pokaz_ekran_ustawien()

    def dodaj_agenta(self):
        nowy = clean_agent_name(self.entry_new_agent.get())
        existing_clean = {clean_agent_name(a).lower() for a in self.agenci}
        if nowy and nowy.lower() not in existing_clean:
            self.agenci.append(nowy)
            self.agenci = posortuj_agentow_z_gwiazdkami(self.agenci)
            zapisz_konfiguracje(self.agenci, self.mapy)
            self.pokaz_ekran_ustawien()
        else:
            self.entry_new_agent.delete(0, tk.END)

    def usun_agenta(self):
        zaznaczony = self.list_agents.curselection()
        if zaznaczony:
            usun_nazwa = self.list_agents.get(zaznaczony[0])
            if messagebox.askyesno("Potwierdzenie", f"Czy usunąć agenta '{usun_nazwa}' z listy wyborów?"):
                self.agenci.remove(usun_nazwa)
                zapisz_konfiguracje(self.agenci, self.mapy)
                self.pokaz_ekran_ustawien()

    def dodaj_mape(self):
        nowa = self.entry_new_map.get().strip()
        existing_lower = {m.lower() for m in self.mapy}
        if nowa and nowa.lower() not in existing_lower:
            self.mapy.append(nowa)
            self.mapy.sort(key=lambda s: s.lower())
            zapisz_konfiguracje(self.agenci, self.mapy)
            self.pokaz_ekran_ustawien()
        else:
            self.entry_new_map.delete(0, tk.END)

    def usun_mape(self):
        zaznaczona = self.list_maps.curselection()
        if zaznaczona:
            usun_nazwa = self.list_maps.get(zaznaczona[0])
            if messagebox.askyesno("Potwierdzenie", f"Czy usunąć mapę '{usun_nazwa}' z listy wyborów?"):
                self.mapy.remove(usun_nazwa)
                zapisz_konfiguracje(self.agenci, self.mapy)
                self.pokaz_ekran_ustawien()

    # =========================================================================
    # DODAWANIE I EDYCJA LINEUPU (PODGLĄD, SCHOWEK CTRL+V, KOLEJNOŚĆ, TAGI)
    # =========================================================================
    def pokaz_ekran_dodawania(self, edit_folder: str = None, return_to: str = "main"):
        self.current_view = "dodawanie"
        self.wyczysc_widok()
        self.odswiez_listy()

        self.edit_folder = edit_folder
        self.edit_return_to = return_to
        is_edit = bool(edit_folder and os.path.isdir(edit_folder))

        # Sloty obrazów: indeksy 0,1,2 -> szczegol_1..3, indeks 3 -> okladka
        # Każdy element to ("path", str) lub ("pil", PIL.Image) lub None
        self.form_slots = [None, None, None, None]
        self.active_slot_idx = 0
        self.auto_cover_var = tk.BooleanVar(value=True)
        self.fav_lineup_var = tk.BooleanVar(value=False)
        self.site_var = tk.StringVar(value="")
        self.side_var = tk.StringVar(value="")
        self.throw_var = tk.StringVar(value="")

        existing_data = None
        if is_edit:
            existing_data = wczytaj_info_lineupu(edit_folder)
            for idx in range(3):
                p = os.path.join(edit_folder, f"szczegol_{idx + 1}.png")
                if os.path.exists(p):
                    self.form_slots[idx] = ("path", p)
            cov_p = os.path.join(edit_folder, "okladka.png")
            if os.path.exists(cov_p):
                self.form_slots[3] = ("path", cov_p)
                s3_p = os.path.join(edit_folder, "szczegol_3.png")
                if os.path.exists(s3_p) and os.path.getsize(cov_p) == os.path.getsize(s3_p):
                    self.auto_cover_var.set(True)
                else:
                    self.auto_cover_var.set(False)

            self.fav_lineup_var.set(existing_data.get("ulubiony", False))
            self.site_var.set(existing_data.get("effective_site", ""))
            self.side_var.set(existing_data.get("strona", ""))
            self.throw_var.set(existing_data.get("rzut", ""))

        _, inner = self._utworz_przewijany_kontener(self.content_frame, bg=BG_DARK)
        wrap = tk.Frame(inner, bg=BG_DARK)
        wrap.pack(fill="both", expand=True, padx=22, pady=14)

        # Nagłówek formularza
        hdr = tk.Frame(wrap, bg=BG_DARK)
        hdr.pack(fill="x", pady=(0, 10))
        tk.Button(
            hdr,
            text="← Anuluj",
            font=("Segoe UI", 10, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
            command=self._anuluj_formularz,
        ).pack(side="left")

        tytul_ekranu = "EDYTUJ LINEUP" if is_edit else "DODAJ NOWY LINEUP"
        tk.Label(hdr, text=tytul_ekranu, font=("Segoe UI", 15, "bold"), fg=ACCENT_RED, bg=BG_DARK).pack(
            side="left", padx=16
        )

        tk.Button(
            hdr,
            text="💾 ZAPISZ LINEUP",
            font=("Segoe UI", 11, "bold"),
            bg=ACCENT_RED,
            fg="white",
            activebackground=ACCENT_RED_HOVER,
            activeforeground="white",
            bd=0,
            padx=18,
            pady=7,
            cursor="hand2",
            command=self.zapisz_lineup_do_bazy,
        ).pack(side="right")

        # Sekcja metadanych i tagów
        meta_card = tk.Frame(wrap, bg=BG_PANEL, highlightbackground=BORDER_SUBTLE, highlightthickness=1, padx=18, pady=14)
        meta_card.pack(fill="x", pady=(0, 14))
        meta_card.grid_columnconfigure(1, weight=1)
        meta_card.grid_columnconfigure(3, weight=1)

        tk.Label(meta_card, text="Agent:", font=("Segoe UI", 10, "bold"), fg=TEXT_LIGHT, bg=BG_PANEL).grid(
            row=0, column=0, sticky="w", padx=(0, 8), pady=5
        )
        self.combo_agent = ttk.Combobox(meta_card, values=self.agenci, font=("Segoe UI", 10), state="readonly")
        self.combo_agent.grid(row=0, column=1, sticky="ew", padx=(0, 16), pady=5)
        if is_edit and existing_data:
            self.combo_agent.set(self._znajdz_nazwe_agenta_w_liscie(clean_agent_name(existing_data["agent"])))
        elif self.filtr_agent != "Wszyscy":
            self.combo_agent.set(self.filtr_agent)
        elif self.agenci:
            self.combo_agent.set(self.agenci[0])

        tk.Label(meta_card, text="Mapa:", font=("Segoe UI", 10, "bold"), fg=TEXT_LIGHT, bg=BG_PANEL).grid(
            row=0, column=2, sticky="w", padx=(0, 8), pady=5
        )
        self.combo_mapa = ttk.Combobox(meta_card, values=self.mapy, font=("Segoe UI", 10), state="readonly")
        self.combo_mapa.grid(row=0, column=3, sticky="ew", pady=5)
        if is_edit and existing_data:
            self.combo_mapa.set(existing_data["mapa"])
        elif self.filtr_mapa not in ("EMPTY", "Wszystkie"):
            self.combo_mapa.set(self.filtr_mapa)
        elif self.mapy:
            self.combo_mapa.set(self.mapy[0])

        tk.Label(meta_card, text="Tytuł / Opis:", font=("Segoe UI", 10, "bold"), fg=TEXT_LIGHT, bg=BG_PANEL).grid(
            row=1, column=0, sticky="w", padx=(0, 8), pady=5
        )
        self.entry_opis = tk.Entry(
            meta_card, font=("Segoe UI", 10), bg=BG_INPUT, fg="white", bd=1, insertbackground="white"
        )
        self.entry_opis.grid(row=1, column=1, sticky="ew", padx=(0, 16), pady=5, ipady=4)
        if is_edit and existing_data:
            self.entry_opis.insert(0, existing_data.get("opis", ""))

        tk.Label(meta_card, text="Typ utility:", font=("Segoe UI", 10, "bold"), fg=TEXT_LIGHT, bg=BG_PANEL).grid(
            row=1, column=2, sticky="w", padx=(0, 8), pady=5
        )
        self.combo_typ = ttk.Combobox(meta_card, values=[""] + TYPES_LIST, font=("Segoe UI", 10), state="readonly")
        self.combo_typ.grid(row=1, column=3, sticky="ew", pady=5)
        if is_edit and existing_data:
            self.combo_typ.set(existing_data.get("effective_typ", ""))

        # Szybkie przyciski Site / Strona / Rzut / Ulubiony
        tags_frame = tk.Frame(meta_card, bg=BG_PANEL)
        tags_frame.grid(row=2, column=0, columnspan=4, sticky="ew", pady=(8, 4))

        self._zbuduj_pasek_wyboru_tagu(tags_frame, "Site:", self.site_var, [("", "Brak")] + [(s, s) for s in SITES_LIST])
        self._zbuduj_pasek_wyboru_tagu(tags_frame, "Strona:", self.side_var, [("", "Brak")] + [(s, s) for s in SIDES_LIST])
        self._zbuduj_pasek_wyboru_tagu(tags_frame, "Rzut:", self.throw_var, [("", "Brak")] + [(t, t) for t in THROWS_LIST])

        chk_fav = tk.Checkbutton(
            meta_card,
            text="★ Oznacz ten lineup jako Ulubiony",
            variable=self.fav_lineup_var,
            bg=BG_PANEL,
            fg=ACCENT_GOLD,
            selectcolor=BG_INPUT,
            activebackground=BG_PANEL,
            activeforeground=ACCENT_GOLD,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        chk_fav.grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 2))

        tk.Label(meta_card, text="Notatka (opcjonalnie):", font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg=BG_PANEL).grid(
            row=4, column=0, sticky="w", pady=(6, 2)
        )
        self.entry_notatki = tk.Entry(
            meta_card, font=("Segoe UI", 9), bg=BG_INPUT, fg=TEXT_LIGHT, bd=1, insertbackground="white"
        )
        self.entry_notatki.grid(row=4, column=1, columnspan=3, sticky="ew", pady=(6, 2), ipady=3)
        if is_edit and existing_data:
            self.entry_notatki.insert(0, existing_data.get("notatki", "").replace("\n", " "))

        # Pasek narzędzi zdjęć
        photos_hdr = tk.Frame(wrap, bg=BG_PANEL, highlightbackground=BORDER_SUBTLE, highlightthickness=1, padx=14, pady=10)
        photos_hdr.pack(fill="x", pady=(0, 10))

        tk.Button(
            photos_hdr,
            text="📂 Wybierz 3 (lub 4) zdjęcia naraz",
            font=("Segoe UI", 10, "bold"),
            bg=ACCENT_RED,
            fg="white",
            activebackground=ACCENT_RED_HOVER,
            activeforeground="white",
            bd=0,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self.wybierz_wiele_zdjec_naraz,
        ).pack(side="left", padx=(0, 10))

        tk.Button(
            photos_hdr,
            text="📋 Wklej ze schowka [Ctrl+V]",
            font=("Segoe UI", 10, "bold"),
            bg=BG_CARD,
            fg=ACCENT_CYAN,
            activebackground=BG_CARD_HOVER,
            activeforeground="white",
            bd=0,
            padx=12,
            pady=5,
            cursor="hand2",
            command=lambda: self.wklej_ze_schowka_do_slotu(None),
        ).pack(side="left", padx=(0, 12))

        chk_cov = tk.Checkbutton(
            photos_hdr,
            text="Użyj Kroku 3 (Efekt) automatycznie jako okładki",
            variable=self.auto_cover_var,
            command=self._odswiez_podglad_slotow,
            bg=BG_PANEL,
            fg=TEXT_LIGHT,
            selectcolor=BG_INPUT,
            activebackground=BG_PANEL,
            activeforeground="white",
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        chk_cov.pack(side="left")

        # Siatka 2x2 slotów zdjęć z podglądem i zmianą kolejności
        self.slots_grid = tk.Frame(wrap, bg=BG_DARK)
        self.slots_grid.pack(fill="x", pady=(0, 14))
        self.slots_grid.grid_columnconfigure(0, weight=1, uniform="slotcol")
        self.slots_grid.grid_columnconfigure(1, weight=1, uniform="slotcol")

        self.slot_widgets = []
        for idx in range(4):
            card = tk.Frame(self.slots_grid, bg=BG_PANEL, highlightbackground=BORDER_SUBTLE, highlightthickness=2, padx=10, pady=8)
            card.grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=5, pady=5)

            top_r = tk.Frame(card, bg=BG_PANEL)
            top_r.pack(fill="x")
            lbl_t = tk.Label(top_r, text=STEP_TITLES[idx], font=("Segoe UI", 9, "bold"), fg=TEXT_LIGHT, bg=BG_PANEL)
            lbl_t.pack(side="left")
            lbl_st = tk.Label(top_r, text="Pusty", font=("Segoe UI", 8, "bold"), fg=TEXT_MUTED, bg=BG_PANEL)
            lbl_st.pack(side="right")

            preview_lbl = tk.Label(
                card,
                text="Kliknij slot i wciśnij Ctrl+V\nlub wybierz plik poniżej",
                font=("Segoe UI", 9),
                fg=TEXT_MUTED,
                bg="#0a0e14",
                height=9,
                cursor="hand2",
            )
            preview_lbl.pack(fill="x", pady=6)
            preview_lbl.bind("<Button-1>", lambda _e, i=idx: self._ustaw_aktywny_slot(i))
            card.bind("<Button-1>", lambda _e, i=idx: self._ustaw_aktywny_slot(i))

            btns = tk.Frame(card, bg=BG_PANEL)
            btns.pack(fill="x")

            btn_pick = tk.Button(
                btns, text="📂 Plik", font=("Segoe UI", 8, "bold"),
                bg=BG_CARD, fg=TEXT_LIGHT, bd=0, padx=8, pady=4, cursor="hand2",
                command=lambda i=idx: self.wybierz_plik_do_slotu(i)
            )
            btn_pick.pack(side="left", padx=(0, 4))

            btn_paste = tk.Button(
                btns, text="📋 Wklej", font=("Segoe UI", 8, "bold"),
                bg=BG_CARD, fg=ACCENT_CYAN, bd=0, padx=8, pady=4, cursor="hand2",
                command=lambda i=idx: self.wklej_ze_schowka_do_slotu(i)
            )
            btn_paste.pack(side="left", padx=(0, 4))

            if idx in (0, 1):
                tk.Button(
                    btns, text=f"⇄ Zamień z #{idx + 2}", font=("Segoe UI", 8, "bold"),
                    bg=BG_CARD, fg=ACCENT_GOLD, bd=0, padx=8, pady=4, cursor="hand2",
                    command=lambda i=idx: self.zamien_sloty(i, i + 1)
                ).pack(side="right")
            elif idx == 2:
                tk.Button(
                    btns, text="⇄ Zamień z #2", font=("Segoe UI", 8, "bold"),
                    bg=BG_CARD, fg=ACCENT_GOLD, bd=0, padx=8, pady=4, cursor="hand2",
                    command=lambda: self.zamien_sloty(1, 2)
                ).pack(side="right")

            self.slot_widgets.append({
                "card": card,
                "preview": preview_lbl,
                "status": lbl_st,
                "btn_pick": btn_pick,
                "btn_paste": btn_paste,
                "photo": None,
            })

        self.root.bind("<Control-v>", self._ctrl_v_handler)
        self.root.bind("<Control-V>", self._ctrl_v_handler)

        self._odswiez_podglad_slotow()

    def _zbuduj_pasek_wyboru_tagu(self, parent, label_txt, var: tk.StringVar, options):
        row = tk.Frame(parent, bg=BG_PANEL)
        row.pack(side="left", padx=(0, 18), pady=3)
        tk.Label(row, text=label_txt, font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg=BG_PANEL).pack(side="left", padx=(0, 5))

        btns = []

        def _refresh():
            cur = var.get()
            for val, b in btns:
                active = (cur == val)
                b.config(
                    bg=ACCENT_RED if active else BG_CARD,
                    fg="white" if active else TEXT_LIGHT,
                )

        for val, caption in options:
            b = tk.Button(
                row,
                text=caption,
                font=("Segoe UI", 8, "bold"),
                bd=0,
                padx=7,
                pady=3,
                cursor="hand2",
                command=lambda v=val: (var.set(v), _refresh()),
            )
            b.pack(side="left", padx=1)
            btns.append((val, b))

        _refresh()

    def _ctrl_v_handler(self, event):
        # Jeśli fokus jest w polu tekstowym i w schowku nie ma obrazu, pozwól na zwykłe wklejenie tekstu
        focused = self.root.focus_get()
        if isinstance(focused, tk.Entry):
            try:
                clip = ImageGrab.grabclipboard()
                if clip is None:
                    return
            except Exception:
                return
        self.wklej_ze_schowka_do_slotu(None)
        return "break"

    def _ustaw_aktywny_slot(self, idx: int):
        if idx == 3 and self.auto_cover_var.get():
            return
        self.active_slot_idx = idx
        self._odswiez_podglad_slotow()

    def wybierz_wiele_zdjec_naraz(self):
        pliki = filedialog.askopenfilenames(
            title="Wybierz zdjęcia lineupu (1 do 4 plików)",
            filetypes=[("Obrazy", "*.png *.jpg *.jpeg *.webp *.bmp")],
        )
        if not pliki:
            return
        pliki = list(pliki)
        if len(pliki) >= 3:
            for i in range(3):
                self.form_slots[i] = ("path", pliki[i])
            if len(pliki) >= 4:
                self.auto_cover_var.set(False)
                self.form_slots[3] = ("path", pliki[3])
            self.active_slot_idx = 0
        else:
            for p in pliki:
                self.form_slots[self.active_slot_idx] = ("path", p)
                self.active_slot_idx = min(2, self.active_slot_idx + 1)
        self._odswiez_podglad_slotow()

    def wybierz_plik_do_slotu(self, idx: int):
        if idx == 3 and self.auto_cover_var.get():
            self.auto_cover_var.set(False)
        plik = filedialog.askopenfilename(
            title=f"Wybierz zdjęcie — {STEP_TITLES[idx]}",
            filetypes=[("Obrazy", "*.png *.jpg *.jpeg *.webp *.bmp")],
        )
        if plik:
            self.form_slots[idx] = ("path", plik)
            self.active_slot_idx = idx
            self._odswiez_podglad_slotow()

    def wklej_ze_schowka_do_slotu(self, target_idx=None):
        try:
            clip = ImageGrab.grabclipboard()
        except Exception as e:
            messagebox.showerror("Schowek", f"Nie udało się odczytać schowka: {e}")
            return

        if clip is None:
            messagebox.showwarning(
                "Schowek jest pusty",
                "W schowku nie znaleziono zrzutu ekranu ani pliku graficznego.\n"
                "Zrób wycinek w grze (np. Win+Shift+S lub PrtScn) i wciśnij Ctrl+V.",
            )
            return

        idx = self.active_slot_idx if target_idx is None else target_idx
        if idx == 3 and self.auto_cover_var.get():
            idx = 2

        if isinstance(clip, Image.Image):
            self.form_slots[idx] = ("pil", clip.convert("RGB"))
            # Automatycznie przesuń aktywny slot na kolejny pusty krok (1 -> 2 -> 3)
            if target_idx is None:
                for nxt in range(3):
                    if self.form_slots[nxt] is None:
                        self.active_slot_idx = nxt
                        break
                else:
                    self.active_slot_idx = min(2, idx + 1)
            else:
                self.active_slot_idx = idx
            self._odswiez_podglad_slotow()
        elif isinstance(clip, list):
            valid_exts = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
            img_files = [p for p in clip if isinstance(p, str) and os.path.isfile(p) and p.lower().endswith(valid_exts)]
            if not img_files:
                messagebox.showwarning("Schowek", "Skopiowane pliki nie są obsługiwanymi obrazami.")
                return
            for p in img_files[:4]:
                if idx == 3 and self.auto_cover_var.get():
                    self.auto_cover_var.set(False)
                self.form_slots[idx] = ("path", p)
                idx = min(3, idx + 1)
            self.active_slot_idx = min(2, idx)
            self._odswiez_podglad_slotow()

    def zamien_sloty(self, i: int, j: int):
        self.form_slots[i], self.form_slots[j] = self.form_slots[j], self.form_slots[i]
        self._odswiez_podglad_slotow()

    def _pobierz_pil_ze_slotu(self, idx: int):
        slot = self.form_slots[2] if (idx == 3 and self.auto_cover_var.get()) else self.form_slots[idx]
        if slot is None:
            return None
        kind, payload = slot
        if kind == "pil":
            return payload
        if kind == "path" and os.path.exists(payload):
            return self.cache.get_pil(payload)
        return None

    def _odswiez_podglad_slotow(self):
        for idx, sw in enumerate(self.slot_widgets):
            is_auto_cov = (idx == 3 and self.auto_cover_var.get())
            is_active = (idx == self.active_slot_idx and not is_auto_cov)
            sw["card"].config(highlightbackground=ACCENT_RED if is_active else BORDER_SUBTLE)

            pil_img = self._pobierz_pil_ze_slotu(idx)
            if pil_img is not None:
                thumb = pil_img.copy()
                thumb.thumbnail((320, 165), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(thumb)
                sw["photo"] = photo
                sw["preview"].config(image=photo, text="", height=165)
                if is_auto_cov:
                    sw["status"].config(text="Auto z Kroku 3 ✓", fg=ACCENT_CYAN)
                else:
                    slot = self.form_slots[idx]
                    lbl = "Ze schowka ✓" if slot[0] == "pil" else f"{os.path.basename(slot[1])[:22]} ✓"
                    sw["status"].config(text=lbl, fg="#6ee7b7")
            else:
                sw["photo"] = None
                msg = "Automatycznie użyje Kroku 3" if is_auto_cov else "Kliknij tutaj i wciśnij Ctrl+V\nlub wybierz plik"
                sw["preview"].config(image="", text=msg, height=9)
                sw["status"].config(text="Auto (czekam na #3)" if is_auto_cov else "Brak zdjęcia", fg=TEXT_MUTED)

    def _anuluj_formularz(self):
        if self.edit_return_to == "szczegoly" and self.edit_folder and os.path.isdir(self.edit_folder):
            self.pokaz_szczegoly_lineupu(self.edit_folder, rebuild=True)
        elif self.edit_return_to == "galeria":
            self.pokaz_ekran_galerii(rebuild=True, reset_filters=False)
        else:
            self.pokaz_ekran_glowny()

    def _zapisz_slot_do_pliku(self, slot, dst_path: str):
        kind, payload = slot
        if kind == "pil":
            payload.save(dst_path, format="PNG")
        elif kind == "path":
            if os.path.abspath(payload) == os.path.abspath(dst_path):
                return
            shutil.copy2(payload, dst_path)

    def zapisz_lineup_do_bazy(self):
        for i in range(3):
            if self.form_slots[i] is None:
                messagebox.showwarning("Brakujące zdjęcia", f"Uzupełnij zdjęcie dla: {STEP_TITLES[i]}.")
                return

        cover_slot = self.form_slots[2] if self.auto_cover_var.get() else self.form_slots[3]
        if cover_slot is None:
            messagebox.showwarning("Brak okładki", "Wybierz zdjęcie na okładkę lub zaznacz auto-okładkę z Kroku 3.")
            return

        is_edit = bool(self.edit_folder and os.path.isdir(self.edit_folder))
        if is_edit:
            folder_sciezka = self.edit_folder
        else:
            lineup_id = str(uuid.uuid4())[:8]
            folder_sciezka = os.path.join(BASE_DIR, lineup_id)
            os.makedirs(folder_sciezka, exist_ok=True)

        # Bezpieczny zapis przez pliki tymczasowe w przypadku zamiany kolejności istniejących kroków!
        tmp_dir = tempfile.mkdtemp(prefix="lineup_save_")
        try:
            targets = [
                (self.form_slots[0], "szczegol_1.png"),
                (self.form_slots[1], "szczegol_2.png"),
                (self.form_slots[2], "szczegol_3.png"),
                (cover_slot, "okladka.png"),
            ]
            for slot, fname in targets:
                self._zapisz_slot_do_pliku(slot, os.path.join(tmp_dir, fname))

            for _, fname in targets:
                shutil.move(os.path.join(tmp_dir, fname), os.path.join(folder_sciezka, fname))
            old_thumb = os.path.join(folder_sciezka, ".thumb.jpg")
            if os.path.exists(old_thumb):
                try:
                    os.remove(old_thumb)
                except Exception:
                    pass
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

        meta = {
            "agent": self.combo_agent.get(),
            "mapa": self.combo_mapa.get(),
            "opis": self.entry_opis.get(),
            "site": self.site_var.get(),
            "strona": self.side_var.get(),
            "typ": self.combo_typ.get(),
            "rzut": self.throw_var.get(),
            "ulubiony": self.fav_lineup_var.get(),
            "notatki": self.entry_notatki.get(),
        }
        zapisz_info_lineupu(folder_sciezka, meta)

        self.cache.invalidate_folder(folder_sciezka)
        self.przeladuj_indeks_bazy()

        if is_edit:
            if self.edit_return_to == "szczegoly":
                self.pokaz_szczegoly_lineupu(folder_sciezka, rebuild=True)
            else:
                self.pokaz_ekran_galerii(rebuild=True, reset_filters=False)
        else:
            messagebox.showinfo("Sukces", "Lineup został zapisany!")
            self.pokaz_ekran_glowny()

    # =========================================================================
    # GALERIA LINEUPÓW (ADAPTACYJNA: PIONOWY MONITOR / POZIOMY MONITOR)
    # =========================================================================
    def pokaz_ekran_galerii(self, rebuild=True, reset_filters=False):
        if rebuild:
            if reset_filters:
                self.filtr_mapa = "EMPTY"
                self.filtr_agent = "Wszyscy"
                self.filtr_tekst = ""
                self.filtr_site = "Wszystkie"
                self.filtr_strona = "Wszystkie"
                self.filtr_typ = "Wszystkie"
                self.filtr_tylko_ulubione = False

            self.current_view = "galeria"
            self.wyczysc_widok()
            self.odswiez_listy()
            self.przeladuj_indeks_bazy()

            w = max(800, self.root.winfo_width()) if self._last_root_w == 0 else self.root.winfo_width()
            is_narrow = w < 860
            self._gallery_is_narrow = is_narrow

            master = tk.Frame(self.content_frame, bg=BG_DARK)
            master.pack(fill="both", expand=True)

            if is_narrow:
                self._zbuduj_gorne_filtry_pionowe(master)
            else:
                self._zbuduj_boczny_panel_filtrow(master)

            right_container = tk.Frame(master, bg=BG_DARK)
            right_container.pack(side="top" if is_narrow else "right", fill="both", expand=True)

            self.gallery_header = tk.Frame(right_container, bg=BG_DARK, padx=14, pady=6)
            self.gallery_header.pack(fill="x")

            self.lbl_wyniki = tk.Label(
                self.gallery_header, text="", font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg=BG_DARK
            )
            self.lbl_wyniki.pack(side="left")

            tk.Button(
                self.gallery_header,
                text="🗺 Wybór mapy",
                font=("Segoe UI", 8, "bold"),
                bg=BG_CARD,
                fg=TEXT_LIGHT,
                activebackground=ACCENT_RED,
                activeforeground="white",
                bd=0,
                padx=9,
                pady=3,
                cursor="hand2",
                command=self._pokaz_ekran_wyboru_mapy,
            ).pack(side="right", padx=3)

            tk.Button(
                self.gallery_header,
                text="Wyczyść filtry",
                font=("Segoe UI", 8, "bold"),
                bg=BG_CARD,
                fg=TEXT_MUTED,
                activebackground=BG_CARD_HOVER,
                activeforeground="white",
                bd=0,
                padx=9,
                pady=3,
                cursor="hand2",
                command=self.resetuj_filtry_do_wszystkich,
            ).pack(side="right", padx=3)

            self.canvas, self.scrollable_frame = self._utworz_przewijany_kontener(right_container, bg=BG_DARK)

        self._renderuj_zawartosc_galerii()

    def _zbuduj_boczny_panel_filtrow(self, master):
        sidebar = tk.Frame(master, bg=BG_PANEL, width=270, highlightbackground=BORDER_SUBTLE, highlightthickness=1)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Button(
            sidebar, text="← MENU GŁÓWNE", font=("Segoe UI", 10, "bold"),
            bg=BG_CARD, fg="white", activebackground=ACCENT_RED, activeforeground="white",
            bd=0, padx=10, pady=10, cursor="hand2", command=self.pokaz_ekran_glowny
        ).pack(fill="x", side="top", pady=(0, 10))

        fsec = tk.Frame(sidebar, bg=BG_PANEL, padx=14)
        fsec.pack(fill="x", side="top")

        tk.Label(fsec, text="SZUKAJ (OPIS / AGENT / MAPA)", font=("Segoe UI", 8, "bold"), fg=ACCENT_RED, bg=BG_PANEL).pack(
            anchor="w", pady=(4, 2)
        )
        self.entry_szukaj = tk.Entry(fsec, font=("Segoe UI", 10), bg=BG_INPUT, fg="white", bd=1, insertbackground="white")
        self.entry_szukaj.pack(fill="x", pady=(0, 8), ipady=3)
        if self.filtr_tekst:
            self.entry_szukaj.insert(0, self.filtr_tekst)
        self.entry_szukaj.bind("<KeyRelease>", self.odswiez_filtry_tekstowe)

        tk.Label(fsec, text="MAPA TAKTYCZNA", font=("Segoe UI", 8, "bold"), fg=ACCENT_RED, bg=BG_PANEL).pack(
            anchor="w", pady=(4, 2)
        )
        self.filter_mapa_combo = ttk.Combobox(
            fsec, values=["Wszystkie"] + self.mapy, state="readonly", font=("Segoe UI", 10)
        )
        self.filter_mapa_combo.set("Wybierz mapę..." if self.filtr_mapa == "EMPTY" else self.filtr_mapa)
        self.filter_mapa_combo.pack(fill="x", pady=(0, 8))
        self.filter_mapa_combo.bind("<<ComboboxSelected>>", self.odswiez_filtry_combo)

        tk.Label(fsec, text="AGENT / POSTAĆ", font=("Segoe UI", 8, "bold"), fg=ACCENT_RED, bg=BG_PANEL).pack(
            anchor="w", pady=(4, 2)
        )
        self.filter_agent_combo = ttk.Combobox(
            fsec, values=["Wszyscy"] + self.agenci, state="readonly", font=("Segoe UI", 10)
        )
        self.filter_agent_combo.set(self.filtr_agent)
        self.filter_agent_combo.pack(fill="x", pady=(0, 10))
        self.filter_agent_combo.bind("<<ComboboxSelected>>", self.odswiez_filtry_combo)

        # Szybkie pigułki SITE
        tk.Label(fsec, text="SITE (BOMBSITE)", font=("Segoe UI", 8, "bold"), fg=ACCENT_RED, bg=BG_PANEL).pack(
            anchor="w", pady=(2, 3)
        )
        site_row = tk.Frame(fsec, bg=BG_PANEL)
        site_row.pack(fill="x", pady=(0, 8))
        self._site_filter_btns = []
        for val, label in [("Wszystkie", "Wszystkie"), ("A", "A"), ("B", "B"), ("C", "C"), ("Mid", "Mid")]:
            b = tk.Button(
                site_row, text=label, font=("Segoe UI", 8, "bold"), bd=0, padx=7, pady=4, cursor="hand2",
                command=lambda v=val: self._ustaw_filtr_site(v)
            )
            b.pack(side="left", padx=(0, 3), fill="x", expand=(val != "Wszystkie"))
            self._site_filter_btns.append((val, b))

        # Szybkie pigułki STRONA
        tk.Label(fsec, text="STRONA", font=("Segoe UI", 8, "bold"), fg=ACCENT_RED, bg=BG_PANEL).pack(
            anchor="w", pady=(2, 3)
        )
        side_row = tk.Frame(fsec, bg=BG_PANEL)
        side_row.pack(fill="x", pady=(0, 8))
        self._side_filter_btns = []
        for val, label in [("Wszystkie", "Wszystkie"), ("Attack", "Attack"), ("Defense", "Defense")]:
            b = tk.Button(
                side_row, text=label, font=("Segoe UI", 8, "bold"), bd=0, padx=8, pady=4, cursor="hand2",
                command=lambda v=val: self._ustaw_filtr_strona(v)
            )
            b.pack(side="left", padx=(0, 3), fill="x", expand=True)
            self._side_filter_btns.append((val, b))

        # Typ utility
        tk.Label(fsec, text="TYP UTILITY", font=("Segoe UI", 8, "bold"), fg=ACCENT_RED, bg=BG_PANEL).pack(
            anchor="w", pady=(2, 2)
        )
        self.filter_typ_combo = ttk.Combobox(
            fsec, values=["Wszystkie"] + TYPES_LIST, state="readonly", font=("Segoe UI", 9)
        )
        self.filter_typ_combo.set(self.filtr_typ)
        self.filter_typ_combo.pack(fill="x", pady=(0, 10))
        self.filter_typ_combo.bind("<<ComboboxSelected>>", self.odswiez_filtry_combo)

        self.btn_fav_filter = tk.Button(
            fsec,
            text="★ Tylko ulubione lineupy",
            font=("Segoe UI", 9, "bold"),
            bd=0,
            pady=6,
            cursor="hand2",
            command=self._przelacz_filtr_ulubione,
        )
        self.btn_fav_filter.pack(fill="x", pady=(2, 6))

        self._odswiez_kolory_przyciskow_filtrow()

        info_box = tk.Frame(sidebar, bg=BG_HEADER, padx=10, pady=8, highlightbackground=BORDER_SUBTLE, highlightthickness=1)
        info_box.pack(fill="x", side="bottom", padx=12, pady=12)
        tk.Label(info_box, text="SKRÓTY PODGLĄDU:", font=("Segoe UI", 8, "bold"), fg=ACCENT_RED, bg=BG_HEADER).pack(anchor="w")
        tk.Label(info_box, text="• Kółko myszy: Zoom w kursor", font=("Segoe UI", 8), fg=TEXT_LIGHT, bg=BG_HEADER).pack(anchor="w")
        tk.Label(info_box, text="• LPM przeciągnij: Przesuń", font=("Segoe UI", 8), fg=TEXT_LIGHT, bg=BG_HEADER).pack(anchor="w")
        tk.Label(info_box, text="• PPM / 2x LPM: Reset 100%", font=("Segoe UI", 8), fg=TEXT_LIGHT, bg=BG_HEADER).pack(anchor="w")
        tk.Label(info_box, text="• 1/2/3, ◀/▶, Esc: Nawigacja", font=("Segoe UI", 8), fg=TEXT_LIGHT, bg=BG_HEADER).pack(anchor="w")

    def _zbuduj_gorne_filtry_pionowe(self, master):
        """Kompaktowy pasek filtrów na górze dla pionowego monitora / wąskiego okna."""
        topbar = tk.Frame(master, bg=BG_PANEL, highlightbackground=BORDER_SUBTLE, highlightthickness=1, padx=10, pady=8)
        topbar.pack(side="top", fill="x")

        r1 = tk.Frame(topbar, bg=BG_PANEL)
        r1.pack(fill="x", pady=(0, 5))

        tk.Button(
            r1, text="← Menu", font=("Segoe UI", 9, "bold"),
            bg=BG_CARD, fg="white", bd=0, padx=9, pady=4, cursor="hand2",
            command=self.pokaz_ekran_glowny
        ).pack(side="left", padx=(0, 6))

        self.entry_szukaj = tk.Entry(r1, font=("Segoe UI", 9), bg=BG_INPUT, fg="white", bd=1, insertbackground="white")
        self.entry_szukaj.pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=3)
        if self.filtr_tekst:
            self.entry_szukaj.insert(0, self.filtr_tekst)
        self.entry_szukaj.bind("<KeyRelease>", self.odswiez_filtry_tekstowe)

        self.btn_fav_filter = tk.Button(
            r1, text="★", font=("Segoe UI", 10, "bold"), bd=0, padx=8, pady=3, cursor="hand2",
            command=self._przelacz_filtr_ulubione
        )
        self.btn_fav_filter.pack(side="right", padx=(4, 0))

        btn_toggle = tk.Button(
            r1,
            text="▲ Mniej" if not self.filtry_zwiniete else "▼ Filtry",
            font=("Segoe UI", 8, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
            bd=0,
            padx=8,
            pady=4,
            cursor="hand2",
            command=self._przelacz_zwiniecie_filtrow,
        )
        btn_toggle.pack(side="right")

        if not self.filtry_zwiniete:
            r2 = tk.Frame(topbar, bg=BG_PANEL)
            r2.pack(fill="x", pady=2)
            r2.grid_columnconfigure(0, weight=1)
            r2.grid_columnconfigure(1, weight=1)
            r2.grid_columnconfigure(2, weight=1)

            self.filter_mapa_combo = ttk.Combobox(
                r2, values=["Wszystkie"] + self.mapy, state="readonly", font=("Segoe UI", 9)
            )
            self.filter_mapa_combo.set("Mapa..." if self.filtr_mapa == "EMPTY" else self.filtr_mapa)
            self.filter_mapa_combo.grid(row=0, column=0, sticky="ew", padx=(0, 4))
            self.filter_mapa_combo.bind("<<ComboboxSelected>>", self.odswiez_filtry_combo)

            self.filter_agent_combo = ttk.Combobox(
                r2, values=["Wszyscy"] + self.agenci, state="readonly", font=("Segoe UI", 9)
            )
            self.filter_agent_combo.set(self.filtr_agent)
            self.filter_agent_combo.grid(row=0, column=1, sticky="ew", padx=4)
            self.filter_agent_combo.bind("<<ComboboxSelected>>", self.odswiez_filtry_combo)

            self.filter_typ_combo = ttk.Combobox(
                r2, values=["Wszystkie"] + TYPES_LIST, state="readonly", font=("Segoe UI", 9)
            )
            self.filter_typ_combo.set(self.filtr_typ)
            self.filter_typ_combo.grid(row=0, column=2, sticky="ew", padx=(4, 0))
            self.filter_typ_combo.bind("<<ComboboxSelected>>", self.odswiez_filtry_combo)

            r3 = tk.Frame(topbar, bg=BG_PANEL)
            r3.pack(fill="x", pady=(5, 0))
            self._site_filter_btns = []
            for val, label in [("Wszystkie", "Site: Wszystkie"), ("A", "A"), ("B", "B"), ("C", "C"), ("Mid", "Mid")]:
                b = tk.Button(
                    r3, text=label, font=("Segoe UI", 8, "bold"), bd=0, padx=8, pady=3, cursor="hand2",
                    command=lambda v=val: self._ustaw_filtr_site(v)
                )
                b.pack(side="left", padx=(0, 3))
                self._site_filter_btns.append((val, b))

            self._side_filter_btns = []
            for val, label in [("Attack", "ATK"), ("Defense", "DEF")]:
                b = tk.Button(
                    r3, text=label, font=("Segoe UI", 8, "bold"), bd=0, padx=7, pady=3, cursor="hand2",
                    command=lambda v=val: self._ustaw_filtr_strona("Wszystkie" if self.filtr_strona == v else v)
                )
                b.pack(side="right", padx=(3, 0))
                self._side_filter_btns.append((val, b))
        else:
            self._site_filter_btns = []
            self._side_filter_btns = []

        self._odswiez_kolory_przyciskow_filtrow()

    def _przelacz_zwiniecie_filtrow(self):
        self.filtry_zwiniete = not self.filtry_zwiniete
        self.pokaz_ekran_galerii(rebuild=True, reset_filters=False)

    def _odswiez_kolory_przyciskow_filtrow(self):
        for val, b in getattr(self, "_site_filter_btns", []):
            if b.winfo_exists():
                act = (self.filtr_site == val)
                b.config(bg=ACCENT_RED if act else BG_CARD, fg="white" if act else TEXT_LIGHT)
        for val, b in getattr(self, "_side_filter_btns", []):
            if b.winfo_exists():
                act = (self.filtr_strona == val)
                b.config(bg=ACCENT_RED if act else BG_CARD, fg="white" if act else TEXT_LIGHT)
        if hasattr(self, "btn_fav_filter") and self.btn_fav_filter.winfo_exists():
            self.btn_fav_filter.config(
                bg=ACCENT_GOLD if self.filtr_tylko_ulubione else BG_CARD,
                fg="#111" if self.filtr_tylko_ulubione else ACCENT_GOLD,
            )

    def _ustaw_filtr_site(self, val: str):
        self.filtr_site = val
        if self.filtr_mapa == "EMPTY":
            self.filtr_mapa = "Wszystkie"
            if hasattr(self, "filter_mapa_combo") and self.filter_mapa_combo.winfo_exists():
                self.filter_mapa_combo.set("Wszystkie")
        self._odswiez_kolory_przyciskow_filtrow()
        self._renderuj_zawartosc_galerii()

    def _ustaw_filtr_strona(self, val: str):
        self.filtr_strona = val
        if self.filtr_mapa == "EMPTY":
            self.filtr_mapa = "Wszystkie"
            if hasattr(self, "filter_mapa_combo") and self.filter_mapa_combo.winfo_exists():
                self.filter_mapa_combo.set("Wszystkie")
        self._odswiez_kolory_przyciskow_filtrow()
        self._renderuj_zawartosc_galerii()

    def _przelacz_filtr_ulubione(self):
        self.filtr_tylko_ulubione = not self.filtr_tylko_ulubione
        if self.filtr_tylko_ulubione and self.filtr_mapa == "EMPTY":
            self.filtr_mapa = "Wszystkie"
            if hasattr(self, "filter_mapa_combo") and self.filter_mapa_combo.winfo_exists():
                self.filter_mapa_combo.set("Wszystkie")
        self._odswiez_kolory_przyciskow_filtrow()
        self._renderuj_zawartosc_galerii()

    def _pokaz_ekran_wyboru_mapy(self):
        self.filtr_mapa = "EMPTY"
        if hasattr(self, "filter_mapa_combo") and self.filter_mapa_combo.winfo_exists():
            self.filter_mapa_combo.set("Wybierz mapę...")
        self._renderuj_zawartosc_galerii()

    def resetuj_filtry_do_wszystkich(self):
        self.filtr_agent = "Wszyscy"
        self.filtr_mapa = "Wszystkie"
        self.filtr_tekst = ""
        self.filtr_site = "Wszystkie"
        self.filtr_strona = "Wszystkie"
        self.filtr_typ = "Wszystkie"
        self.filtr_tylko_ulubione = False
        self.pokaz_ekran_galerii(rebuild=True, reset_filters=False)

    def odswiez_filtry_combo(self, _event=None):
        if hasattr(self, "filter_agent_combo") and self.filter_agent_combo.winfo_exists():
            self.filtr_agent = self.filter_agent_combo.get()
        if hasattr(self, "filter_mapa_combo") and self.filter_mapa_combo.winfo_exists():
            mp = self.filter_mapa_combo.get()
            if mp not in ("Wybierz mapę...", "Mapa..."):
                self.filtr_mapa = mp
        if hasattr(self, "filter_typ_combo") and self.filter_typ_combo.winfo_exists():
            self.filtr_typ = self.filter_typ_combo.get()

        # Wybór agenta lub typu od razu odblokowuje widok wszystkich map!
        if self.filtr_mapa == "EMPTY" and (self.filtr_agent != "Wszyscy" or self.filtr_typ != "Wszystkie"):
            self.filtr_mapa = "Wszystkie"
            if hasattr(self, "filter_mapa_combo") and self.filter_mapa_combo.winfo_exists():
                self.filter_mapa_combo.set("Wszystkie")

        self._renderuj_zawartosc_galerii()

    def odswiez_filtry_tekstowe(self, _event=None):
        self.filtr_tekst = self.entry_szukaj.get().strip()
        if self.filtr_tekst and self.filtr_mapa == "EMPTY":
            self.filtr_mapa = "Wszystkie"
            if hasattr(self, "filter_mapa_combo") and self.filter_mapa_combo.winfo_exists():
                self.filter_mapa_combo.set("Wszystkie")
        self._renderuj_zawartosc_galerii()

    def _czy_pasuje_do_filtrow(self, item: dict) -> bool:
        if self.filtr_agent != "Wszyscy":
            if clean_agent_name(item["agent"]).lower() != clean_agent_name(self.filtr_agent).lower():
                return False
        if self.filtr_mapa not in ("Wszystkie", "EMPTY"):
            if item["mapa"].lower() != self.filtr_mapa.lower():
                return False
        if self.filtr_site != "Wszystkie":
            if (item.get("effective_site") or "").lower() != self.filtr_site.lower():
                return False
        if self.filtr_strona != "Wszystkie":
            st = (item.get("strona") or "").lower()
            if st not in (self.filtr_strona.lower(), "obie"):
                return False
        if self.filtr_typ != "Wszystkie":
            if (item.get("effective_typ") or "").lower() != self.filtr_typ.lower():
                return False
        if self.filtr_tylko_ulubione and not item.get("ulubiony"):
            return False
        if self.filtr_tekst:
            q = self.filtr_tekst.lower()
            hay = " ".join([
                item.get("agent", ""),
                item.get("mapa", ""),
                item.get("opis", ""),
                item.get("effective_site", ""),
                item.get("effective_typ", ""),
                item.get("strona", ""),
                item.get("rzut", ""),
                item.get("notatki", ""),
            ]).lower()
            if q not in hay:
                return False
        return True

    def _renderuj_zawartosc_galerii(self):
        if not hasattr(self, "scrollable_frame") or not self.scrollable_frame.winfo_exists():
            return
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        self.image_refs.clear()

        # Reset kolumn poprzedniej siatki
        for c in range(8):
            self.scrollable_frame.grid_columnconfigure(c, weight=0)

        self.root.update_idletasks()
        usable_w = max(240, self.canvas.winfo_width() - 20)

        # Ekran szybkiego wyboru mapy kafelkami (gdy mapa == EMPTY)
        if self.filtr_mapa == "EMPTY":
            self.lbl_wyniki.config(text=f"Wybierz mapę taktyczną ({len(self.lineups_index)} lineupów w bazie)")
            self._renderuj_siatke_wyboru_mapy(usable_w)
            return

        matching = [it for it in self.lineups_index if self._czy_pasuje_do_filtrow(it)]
        # Ulubione lineupy pokazujemy na początku listy
        matching.sort(key=lambda it: (not it.get("ulubiony", False), it.get("mapa", "").lower(), clean_agent_name(it.get("agent", "")).lower(), it.get("opis", "").lower()))

        self.lbl_wyniki.config(text=f"Wyświetlono: {len(matching)} z {len(self.lineups_index)} lineupów")

        if not matching:
            empty_box = tk.Frame(self.scrollable_frame, bg=BG_DARK, pady=60)
            empty_box.pack(fill="x")
            tk.Label(
                empty_box, text="Brak lineupów spełniających wybrane filtry.",
                font=("Segoe UI", 12, "bold"), fg=TEXT_MUTED, bg=BG_DARK
            ).pack(pady=(0, 12))
            tk.Button(
                empty_box, text="Pokaż wszystkie lineupy", font=("Segoe UI", 10, "bold"),
                bg=ACCENT_RED, fg="white", bd=0, padx=14, pady=7, cursor="hand2",
                command=self.resetuj_filtry_do_wszystkich
            ).pack()
            return

        min_tile_w = 215 if usable_w < 540 else 245
        kolumny = max(1, usable_w // (min_tile_w + 16))
        for c in range(kolumny):
            self.scrollable_frame.grid_columnconfigure(c, weight=1)

        kafelek_w = max(180, (usable_w - (kolumny + 1) * 16) // kolumny)
        kafelek_h = int(kafelek_w * 0.5625)

        for idx, item in enumerate(matching):
            sciezka_folderu = item["folder"]
            sciezka_okladki = os.path.join(sciezka_folderu, "okladka.png")
            if not os.path.exists(sciezka_okladki):
                sciezka_okladki = os.path.join(sciezka_folderu, "szczegol_3.png")
            if not os.path.exists(sciezka_okladki):
                continue

            border_col = ACCENT_GOLD if item.get("ulubiony") else BORDER_SUBTLE
            card = tk.Frame(
                self.scrollable_frame,
                bg=BG_CARD,
                highlightbackground=border_col,
                highlightthickness=1,
            )

            try:
                img_tk = self.cache.get_cover_thumb(sciezka_okladki, kafelek_w, kafelek_h)
                self.image_refs.append(img_tk)
                btn_img = tk.Label(card, image=img_tk, bg="#0a0e14", cursor="hand2")
                btn_img.pack(side="top", fill="x")
                btn_img.bind("<Button-1>", lambda _e, f=sciezka_folderu: self.pokaz_szczegoly_lineupu(f, True))
            except Exception:
                pass

            # Pasek odznak (Agent · Mapa + Site + Typ + Gwiazdka)
            meta_top = tk.Frame(card, bg=BG_CARD, padx=8, pady=5)
            meta_top.pack(fill="x")

            ag_disp = clean_agent_name(item["agent"]).upper()
            tk.Label(
                meta_top,
                text=f"{ag_disp} · {item['mapa'].upper()}",
                font=("Segoe UI", 8, "bold"),
                fg=ACCENT_RED,
                bg=BG_CARD,
            ).pack(side="left")

            is_fav = item.get("ulubiony", False)
            btn_star = tk.Button(
                meta_top,
                text="★" if is_fav else "☆",
                font=("Segoe UI", 10, "bold"),
                fg=ACCENT_GOLD if is_fav else TEXT_MUTED,
                bg=BG_CARD,
                activebackground=BG_CARD,
                activeforeground=ACCENT_GOLD,
                bd=0,
                padx=2,
                pady=0,
                cursor="hand2",
                command=lambda f=sciezka_folderu: self.przelacz_ulubiony_lineup(f),
            )
            btn_star.pack(side="right")

            opis_txt = item.get("opis") or "(Bez opisu)"
            lbl_opis = tk.Label(
                card,
                text=opis_txt,
                font=("Segoe UI", 10, "bold"),
                fg="white",
                bg=BG_CARD,
                padx=8,
                anchor="w",
                justify="left",
                wraplength=max(150, kafelek_w - 18),
                cursor="hand2",
            )
            lbl_opis.pack(fill="x", pady=(0, 4))
            lbl_opis.bind("<Button-1>", lambda _e, f=sciezka_folderu: self.pokaz_szczegoly_lineupu(f, True))

            # Tagi (Site / Typ / Strona / Rzut)
            badges_row = tk.Frame(card, bg=BG_CARD, padx=8)
            badges_row.pack(fill="x", pady=(0, 6))
            has_badge = False
            if item.get("effective_site"):
                self._dodaj_odznake(badges_row, f"SITE {item['effective_site']}", "#1e3a5f", "#93c5fd")
                has_badge = True
            if item.get("effective_typ"):
                self._dodaj_odznake(badges_row, item["effective_typ"].upper(), "#2d223c", "#d8b4fe")
                has_badge = True
            if item.get("strona"):
                self._dodaj_odznake(badges_row, item["strona"].upper(), "#1c3829", "#86efac")
                has_badge = True
            if item.get("rzut"):
                self._dodaj_odznake(badges_row, item["rzut"], BG_HEADER, TEXT_MUTED)
                has_badge = True
            if not has_badge:
                tk.Label(badges_row, text=" ", font=("Segoe UI", 7), bg=BG_CARD).pack(side="left")

            # Dolny rząd akcji: Otwórz / Edytuj / Usuń
            act_row = tk.Frame(card, bg=BG_HEADER)
            act_row.pack(fill="x", side="bottom")

            tk.Button(
                act_row,
                text="OTWÓRZ",
                font=("Segoe UI", 8, "bold"),
                bg=BG_HEADER,
                fg=TEXT_LIGHT,
                activebackground=ACCENT_RED,
                activeforeground="white",
                bd=0,
                pady=5,
                cursor="hand2",
                command=lambda f=sciezka_folderu: self.pokaz_szczegoly_lineupu(f, True),
            ).pack(side="left", fill="x", expand=True)

            tk.Button(
                act_row,
                text="✎ EDYTUJ",
                font=("Segoe UI", 8, "bold"),
                bg=BG_HEADER,
                fg=ACCENT_CYAN,
                activebackground=BG_CARD_HOVER,
                activeforeground="white",
                bd=0,
                padx=10,
                pady=5,
                cursor="hand2",
                command=lambda f=sciezka_folderu: self.pokaz_ekran_dodawania(edit_folder=f, return_to="galeria"),
            ).pack(side="left")

            tk.Button(
                act_row,
                text="🗑",
                font=("Segoe UI", 8, "bold"),
                bg=DANGER_BG,
                fg=ACCENT_RED,
                activebackground=ACCENT_RED,
                activeforeground="white",
                bd=0,
                padx=10,
                pady=5,
                cursor="hand2",
                command=lambda f=sciezka_folderu: self.usun_lineup(f),
            ).pack(side="right")

            rzad = idx // kolumny
            kol = idx % kolumny
            card.grid(row=rzad, column=kol, padx=7, pady=7, sticky="ew")

        self.canvas.yview_moveto(0)

    def _renderuj_siatke_wyboru_mapy(self, usable_w: int):
        box = tk.Frame(self.scrollable_frame, bg=BG_DARK, padx=14, pady=12)
        box.pack(fill="both", expand=True)

        top = tk.Frame(box, bg=BG_DARK)
        top.pack(fill="x", pady=(0, 14))
        tk.Label(
            top,
            text="// WYBIERZ MAPĘ JEDNYM KLIKNIĘCIEM",
            font=("Impact", 20),
            fg=ACCENT_RED,
            bg=BG_DARK,
        ).pack(side="left")

        tk.Button(
            top,
            text=f"POKAŻ WSZYSTKIE ({len(self.lineups_index)})",
            font=("Segoe UI", 9, "bold"),
            bg=ACCENT_RED,
            fg="white",
            activebackground=ACCENT_RED_HOVER,
            activeforeground="white",
            bd=0,
            padx=14,
            pady=7,
            cursor="hand2",
            command=self.resetuj_filtry_do_wszystkich,
        ).pack(side="right")

        counts = {}
        first_cover = {}
        for it in self.lineups_index:
            if self.filtr_agent != "Wszyscy" and clean_agent_name(it["agent"]).lower() != clean_agent_name(self.filtr_agent).lower():
                continue
            mp = it["mapa"]
            counts[mp] = counts.get(mp, 0) + 1
            if mp not in first_cover:
                cov = os.path.join(it["folder"], "okladka.png")
                if os.path.exists(cov):
                    first_cover[mp] = cov

        all_maps = sorted(set(self.mapy) | set(counts.keys()), key=lambda m: (-counts.get(m, 0), m.lower()))
        cols = max(1, usable_w // 230)
        grid = tk.Frame(box, bg=BG_DARK)
        grid.pack(fill="x")
        for c in range(cols):
            grid.grid_columnconfigure(c, weight=1)

        card_w = max(170, (usable_w - (cols + 1) * 16) // cols)
        card_h = int(card_w * 0.48)

        for idx, m_name in enumerate(all_maps):
            cnt = counts.get(m_name, 0)
            card = tk.Frame(
                grid,
                bg=BG_CARD if cnt > 0 else BG_PANEL,
                highlightbackground=ACCENT_RED if cnt > 0 else BORDER_SUBTLE,
                highlightthickness=1,
                cursor="hand2",
            )
            card.grid(row=idx // cols, column=idx % cols, padx=6, pady=6, sticky="ew")

            def _select_map(_e=None, chosen=m_name):
                self.filtr_mapa = chosen
                if hasattr(self, "filter_mapa_combo") and self.filter_mapa_combo.winfo_exists():
                    self.filter_mapa_combo.set(chosen)
                self._renderuj_zawartosc_galerii()

            if m_name in first_cover:
                try:
                    ph = self.cache.get_cover_thumb(first_cover[m_name], card_w, card_h)
                    self.image_refs.append(ph)
                    im_l = tk.Label(card, image=ph, bg="#0a0e14", cursor="hand2")
                    im_l.pack(fill="x")
                    im_l.bind("<Button-1>", _select_map)
                except Exception:
                    pass

            info_r = tk.Frame(card, bg=card["bg"], padx=10, pady=8, cursor="hand2")
            info_r.pack(fill="x")
            l_name = tk.Label(
                info_r, text=m_name.upper(), font=("Segoe UI", 11, "bold"),
                fg="white" if cnt > 0 else TEXT_MUTED, bg=card["bg"], cursor="hand2"
            )
            l_name.pack(side="left")
            l_cnt = tk.Label(
                info_r, text=f"{cnt} lineupów", font=("Segoe UI", 9, "bold"),
                fg=ACCENT_CYAN if cnt > 0 else TEXT_MUTED, bg=card["bg"], cursor="hand2"
            )
            l_cnt.pack(side="right")

            for w in (card, info_r, l_name, l_cnt):
                w.bind("<Button-1>", _select_map)

    def _dodaj_odznake(self, parent, text, bg_col, fg_col):
        tk.Label(
            parent, text=text, font=("Segoe UI", 7, "bold"),
            bg=bg_col, fg=fg_col, padx=5, pady=1
        ).pack(side="left", padx=(0, 4))

    def przelacz_ulubiony_lineup(self, sciezka_folderu: str, refresh_detail: bool = False):
        data = wczytaj_info_lineupu(sciezka_folderu)
        data["ulubiony"] = not data.get("ulubiony", False)
        zapisz_info_lineupu(sciezka_folderu, data)
        self.przeladuj_indeks_bazy()
        if refresh_detail:
            self.pokaz_szczegoly_lineupu(sciezka_folderu, rebuild=True)
        else:
            self._renderuj_zawartosc_galerii()

    def usun_lineup(self, sciezka_folderu: str, from_detail: bool = False):
        if messagebox.askyesno("Potwierdzenie", "Czy na pewno chcesz trwale usunąć ten lineup?"):
            try:
                self.cache.invalidate_folder(sciezka_folderu)
                shutil.rmtree(sciezka_folderu)
                self.przeladuj_indeks_bazy()
                if from_detail:
                    self.pokaz_ekran_galerii(rebuild=True, reset_filters=False)
                else:
                    self._renderuj_zawartosc_galerii()
            except Exception as e:
                messagebox.showerror("Błąd usuwania", str(e))

    # =========================================================================
    # WIDOK SZCZEGÓŁÓW LINEUPU (3 KROKI Z ZOOMEM + PERFEKCYJNY UKŁAD PIONOWY!)
    # =========================================================================
    def _oblicz_uklad_szczegolow(self, w: int, h: int) -> str:
        if self.detail_layout_mode != "auto":
            return self.detail_layout_mode
        # Na pionowym monitorze (h >= w) lub wąskim oknie (< 820 px) układamy 3 zdjęcia jedno pod drugim!
        if h >= w or w < 820:
            return "vertical"
        return "horizontal"

    def _cykl_ukladu_szczegolow(self):
        order = ["auto", "vertical", "horizontal", "grid2x2"]
        idx = (order.index(self.detail_layout_mode) + 1) % len(order)
        self.detail_layout_mode = order[idx]
        self.pokaz_szczegoly_lineupu(self.active_folder, rebuild=True)

    def _etykieta_ukladu(self) -> str:
        labels = {
            "auto": "Układ: Auto (Pion/Poziom)",
            "vertical": "Układ: Pionowy (1×3)",
            "horizontal": "Układ: Poziomy (3×1)",
            "grid2x2": "Układ: Siatka 2×2 (+Okładka)",
        }
        return labels.get(self.detail_layout_mode, "Układ: Auto")

    def pokaz_szczegoly_lineupu(self, sciezka_folderu: str, rebuild=True):
        self.active_folder = sciezka_folderu
        self.current_view = "szczegoly"
        if rebuild:
            self.wyczysc_widok()

        info = wczytaj_info_lineupu(sciezka_folderu)

        # zbieramy pliki 3 kroków + okładka
        self.szczegoly_pliki = []
        self.szczegoly_tytuly = []
        for i in range(1, 4):
            p = os.path.join(sciezka_folderu, f"szczegol_{i}.png")
            if os.path.exists(p):
                self.szczegoly_pliki.append(p)
                self.szczegoly_tytuly.append(STEP_TITLES[i - 1])

        cov_p = os.path.join(sciezka_folderu, "okladka.png")
        self.okladka_plik = cov_p if os.path.exists(cov_p) else ""

        self.content_frame.grid_columnconfigure(0, weight=1)
        self.content_frame.grid_rowconfigure(0, weight=0)
        self.content_frame.grid_rowconfigure(1, weight=0)
        self.content_frame.grid_rowconfigure(2, weight=1)

        # Pasek nawigacji i informacji o lineupie
        nav = tk.Frame(self.content_frame, bg=BG_PANEL, padx=12, pady=7, highlightbackground=BORDER_SUBTLE, highlightthickness=1)
        nav.grid(row=0, column=0, sticky="ew")

        tk.Button(
            nav,
            text="← Galeria",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg="white",
            activebackground=ACCENT_RED,
            activeforeground="white",
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
            command=lambda: self.pokaz_ekran_galerii(True, reset_filters=False),
        ).pack(side="left", padx=(0, 10))

        ag_clean = clean_agent_name(info["agent"]).upper()
        title_str = f"{ag_clean} · {info['mapa'].upper()}"
        if info.get("opis"):
            title_str += f"  —  {info['opis']}"

        tk.Label(nav, text=title_str, font=("Segoe UI", 10, "bold"), fg=TEXT_LIGHT, bg=BG_PANEL).pack(side="left")

        if info.get("effective_site"):
            self._dodaj_odznake(nav, f"SITE {info['effective_site']}", "#1e3a5f", "#93c5fd")
        if info.get("effective_typ"):
            self._dodaj_odznake(nav, info["effective_typ"].upper(), "#2d223c", "#d8b4fe")
        if info.get("rzut"):
            self._dodaj_odznake(nav, info["rzut"].upper(), "#1c3829", "#86efac")

        # Przyciski po prawej
        tk.Button(
            nav,
            text="🗑",
            font=("Segoe UI", 9, "bold"),
            bg=DANGER_BG,
            fg=ACCENT_RED,
            bd=0,
            padx=8,
            pady=4,
            cursor="hand2",
            command=lambda: self.usun_lineup(sciezka_folderu, from_detail=True),
        ).pack(side="right", padx=(4, 0))

        tk.Button(
            nav,
            text="✎ Edytuj",
            font=("Segoe UI", 9, "bold"),
            bg=BG_CARD,
            fg=ACCENT_CYAN,
            bd=0,
            padx=9,
            pady=4,
            cursor="hand2",
            command=lambda: self.pokaz_ekran_dodawania(edit_folder=sciezka_folderu, return_to="szczegoly"),
        ).pack(side="right", padx=3)

        is_fav = info.get("ulubiony", False)
        tk.Button(
            nav,
            text="★ Ulubiony" if is_fav else "☆ Ulubiony",
            font=("Segoe UI", 9, "bold"),
            bg=ACCENT_GOLD if is_fav else BG_CARD,
            fg="#111" if is_fav else ACCENT_GOLD,
            bd=0,
            padx=9,
            pady=4,
            cursor="hand2",
            command=lambda: self.przelacz_ulubiony_lineup(sciezka_folderu, refresh_detail=True),
        ).pack(side="right", padx=3)

        tk.Button(
            nav,
            text=self._etykieta_ukladu(),
            font=("Segoe UI", 8, "bold"),
            bg=BG_CARD,
            fg=TEXT_LIGHT,
            activebackground=ACCENT_RED,
            activeforeground="white",
            bd=0,
            padx=9,
            pady=4,
            cursor="hand2",
            command=self._cykl_ukladu_szczegolow,
        ).pack(side="right", padx=3)

        # Pasek notatki (tylko jeśli istnieje)
        if info.get("notatki"):
            note_bar = tk.Frame(self.content_frame, bg=BG_HEADER, padx=14, pady=4)
            note_bar.grid(row=1, column=0, sticky="ew")
            tk.Label(
                note_bar,
                text=f"💡 Wskazówka: {info['notatki']}",
                font=("Segoe UI", 9),
                fg=ACCENT_GOLD,
                bg=BG_HEADER,
                anchor="w",
                justify="left",
            ).pack(fill="x")

        self.frame_zdjecia = tk.Frame(self.content_frame, bg=BG_DARK)
        self.frame_zdjecia.grid(row=2, column=0, sticky="nsew", padx=6, pady=6)

        self.root.bind("<Escape>", lambda e=None: self.pokaz_ekran_galerii(True, reset_filters=False))
        self.root.bind("<BackSpace>", lambda e=None: self.pokaz_ekran_galerii(True, reset_filters=False))
        for num in (1, 2, 3):
            self.root.bind(
                f"<KeyPress-{num}>",
                lambda e=None, idx=num - 1: self.otworz_lightbox(idx) if idx < len(self.szczegoly_pliki) else None,
            )

        self._przebuduj_siatke_szczegolow()

    def _przebuduj_siatke_szczegolow(self):
        if not hasattr(self, "frame_zdjecia") or not self.frame_zdjecia.winfo_exists():
            return
        for widget in self.frame_zdjecia.winfo_children():
            widget.destroy()
        for r in range(4):
            self.frame_zdjecia.grid_rowconfigure(r, weight=0, uniform="")
            self.frame_zdjecia.grid_columnconfigure(r, weight=0, uniform="")

        w = max(400, self.root.winfo_width())
        h = max(400, self.root.winfo_height())
        eff = self._oblicz_uklad_szczegolow(w, h)
        self._detail_effective_layout = eff

        items = list(zip(self.szczegoly_pliki, self.szczegoly_tytuly))
        if eff == "grid2x2" and self.okladka_plik:
            items.append((self.okladka_plik, STEP_TITLES[3]))

        if eff == "vertical":
            # 3 równe wiersze (1 kolumna) — idealne na pionowy monitor, zero ucinania 3. zdjęcia!
            self.frame_zdjecia.grid_columnconfigure(0, weight=1)
            for idx, (path, title) in enumerate(items):
                self.frame_zdjecia.grid_rowconfigure(idx, weight=1, uniform="vstep")
                zc = ZoomableImageCanvas(
                    self.frame_zdjecia,
                    cache=self.cache,
                    image_path=path,
                    title=title,
                    on_open_fullscreen=lambda i=idx: self.otworz_lightbox(i),
                    enable_crosshair_toggle=(idx == 1),
                )
                zc.grid(row=idx, column=0, sticky="nsew", padx=3, pady=3)
        elif eff == "grid2x2":
            for r in range(2):
                self.frame_zdjecia.grid_rowconfigure(r, weight=1, uniform="g2r")
            for c in range(2):
                self.frame_zdjecia.grid_columnconfigure(c, weight=1, uniform="g2c")
            for idx, (path, title) in enumerate(items[:4]):
                zc = ZoomableImageCanvas(
                    self.frame_zdjecia,
                    cache=self.cache,
                    image_path=path,
                    title=title,
                    on_open_fullscreen=lambda i=idx: self.otworz_lightbox(i),
                    enable_crosshair_toggle=(idx == 1),
                )
                zc.grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=3, pady=3)
        else:
            # 3 równe kolumny (1 wiersz) — szeroki monitor poziomy
            self.frame_zdjecia.grid_rowconfigure(0, weight=1)
            for idx, (path, title) in enumerate(items):
                self.frame_zdjecia.grid_columnconfigure(idx, weight=1, uniform="hstep")
                zc = ZoomableImageCanvas(
                    self.frame_zdjecia,
                    cache=self.cache,
                    image_path=path,
                    title=title,
                    on_open_fullscreen=lambda i=idx: self.otworz_lightbox(i),
                    enable_crosshair_toggle=(idx == 1),
                )
                zc.grid(row=0, column=idx, sticky="nsew", padx=3, pady=3)

    # =========================================================================
    # TRYB PEŁNOEKRANOWY (LIGHTBOX Z PŁYNNYM ZOOMEM, PANORAMOWANIEM I CELOWNIKIEM)
    # =========================================================================
    def otworz_lightbox(self, start_idx: int):
        self.lightbox_files = list(self.szczegoly_pliki)
        self.lightbox_titles = list(self.szczegoly_tytuly)
        if self.okladka_plik and self.okladka_plik not in self.lightbox_files:
            self.lightbox_files.append(self.okladka_plik)
            self.lightbox_titles.append(STEP_TITLES[3])
        elif self.okladka_plik:
            self.lightbox_files.append(self.okladka_plik)
            self.lightbox_titles.append(STEP_TITLES[3])

        if not self.lightbox_files:
            return

        self.current_view = "lightbox"
        self.lightbox_index = max(0, min(start_idx, len(self.lightbox_files) - 1))

        self.lightbox_frame = tk.Frame(self.root, bg="#05070a")
        self.lightbox_frame.place(x=0, y=0, relwidth=1.0, relheight=1.0)
        self.lightbox_frame.grid_columnconfigure(1, weight=1)
        self.lightbox_frame.grid_rowconfigure(1, weight=1)

        # Górny pasek Lightboxa (grid zapobiega wypychaniu przycisków poza ekran na pionowym monitorze!)
        top_bar = tk.Frame(self.lightbox_frame, bg=BG_HEADER, padx=12, pady=8)
        top_bar.grid(row=0, column=0, columnspan=3, sticky="ew")

        self.lb_step_btns = []
        steps_wrap = tk.Frame(top_bar, bg=BG_HEADER)
        steps_wrap.pack(side="left")
        short_names = ["1: Pozycja", "2: Celownik", "3: Efekt", "4: Okładka"]
        for idx in range(len(self.lightbox_files)):
            b = tk.Button(
                steps_wrap,
                text=short_names[idx] if idx < len(short_names) else f"#{idx + 1}",
                font=("Segoe UI", 9, "bold"),
                bd=0,
                padx=10,
                pady=4,
                cursor="hand2",
                command=lambda i=idx: self._ustaw_slajd_lightbox(i),
            )
            b.pack(side="left", padx=2)
            self.lb_step_btns.append(b)

        tk.Button(
            top_bar,
            text="✕ ZAMKNIJ [Esc]",
            font=("Segoe UI", 9, "bold"),
            bg=ACCENT_RED,
            fg="white",
            activebackground=ACCENT_RED_HOVER,
            activeforeground="white",
            bd=0,
            padx=12,
            pady=5,
            cursor="hand2",
            command=self.zamknij_lightbox,
        ).pack(side="right", padx=(8, 0))

        zoom_ctrl = tk.Frame(top_bar, bg=BG_HEADER)
        zoom_ctrl.pack(side="right", padx=6)

        tk.Button(
            zoom_ctrl, text="−", font=("Segoe UI", 11, "bold"),
            bg=BG_CARD, fg="white", bd=0, padx=9, pady=2, cursor="hand2",
            command=lambda: self.lb_viewer.zoom_by(1 / 1.3)
        ).pack(side="left", padx=2)

        self.lbl_lb_zoom = tk.Button(
            zoom_ctrl, text="100%", font=("Segoe UI", 9, "bold"),
            bg=BG_CARD, fg=ACCENT_CYAN, bd=0, padx=9, pady=4, cursor="hand2",
            command=lambda: self.lb_viewer.reset_zoom()
        )
        self.lbl_lb_zoom.pack(side="left", padx=2)

        tk.Button(
            zoom_ctrl, text="＋", font=("Segoe UI", 11, "bold"),
            bg=BG_CARD, fg="white", bd=0, padx=9, pady=2, cursor="hand2",
            command=lambda: self.lb_viewer.zoom_by(1.3)
        ).pack(side="left", padx=2)

        self.btn_lb_xhair = tk.Button(
            zoom_ctrl, text="🎯 Celownik [C]", font=("Segoe UI", 9, "bold"),
            bg=BG_CARD, fg=TEXT_LIGHT, bd=0, padx=9, pady=4, cursor="hand2",
            command=self._przelacz_celownik_lightbox
        )
        self.btn_lb_xhair.pack(side="left", padx=(6, 2))

        # Boczne strzałki + centralny ZoomableImageCanvas
        btn_prev = tk.Button(
            self.lightbox_frame, text="◀", font=("Segoe UI", 22, "bold"),
            bg="#05070a", fg="white", activebackground=BG_CARD, activeforeground=ACCENT_RED,
            bd=0, padx=10, cursor="hand2", command=self.lightbox_prev
        )
        btn_prev.grid(row=1, column=0, sticky="ns")

        self.lb_viewer = ZoomableImageCanvas(
            self.lightbox_frame,
            cache=self.cache,
            image_path=self.lightbox_files[self.lightbox_index],
            bg_canvas="#05070a",
            show_header=False,
        )
        self.lb_viewer.configure(highlightthickness=0)
        self.lb_viewer.on_zoom_changed = lambda pct: self.lbl_lb_zoom.config(text=f"{pct}%") if self.lbl_lb_zoom.winfo_exists() else None
        self.lb_viewer.grid(row=1, column=1, sticky="nsew")

        btn_next = tk.Button(
            self.lightbox_frame, text="▶", font=("Segoe UI", 22, "bold"),
            bg="#05070a", fg="white", activebackground=BG_CARD, activeforeground=ACCENT_RED,
            bd=0, padx=10, cursor="hand2", command=self.lightbox_next
        )
        btn_next.grid(row=1, column=2, sticky="ns")

        self.root.bind("<Left>", lambda e=None: self.lightbox_prev())
        self.root.bind("<Right>", lambda e=None: self.lightbox_next())
        self.root.bind("<Escape>", lambda e=None: self.zamknij_lightbox())
        self.root.bind("<KeyPress-r>", lambda e=None: self.lb_viewer.reset_zoom())
        self.root.bind("<KeyPress-R>", lambda e=None: self.lb_viewer.reset_zoom())
        self.root.bind("<KeyPress-0>", lambda e=None: self.lb_viewer.reset_zoom())
        self.root.bind("<KeyPress-c>", lambda e=None: self._przelacz_celownik_lightbox())
        self.root.bind("<KeyPress-C>", lambda e=None: self._przelacz_celownik_lightbox())
        for idx in range(min(4, len(self.lightbox_files))):
            self.root.bind(f"<KeyPress-{idx + 1}>", lambda e=None, i=idx: self._ustaw_slajd_lightbox(i))

        self._odswiez_przyciski_slajdow_lightbox()

    def _przelacz_celownik_lightbox(self):
        if hasattr(self, "lb_viewer"):
            self.lb_viewer.toggle_crosshair()
            on = self.lb_viewer.show_crosshair
            self.btn_lb_xhair.config(bg=ACCENT_RED if on else BG_CARD, fg="white" if on else TEXT_LIGHT)

    def _odswiez_przyciski_slajdow_lightbox(self):
        for i, b in enumerate(getattr(self, "lb_step_btns", [])):
            if b.winfo_exists():
                act = (i == self.lightbox_index)
                b.config(bg=ACCENT_RED if act else BG_CARD, fg="white" if act else TEXT_LIGHT)

    def _ustaw_slajd_lightbox(self, idx: int):
        if 0 <= idx < len(self.lightbox_files):
            self.lightbox_index = idx
            self.lb_viewer.set_image(image_path=self.lightbox_files[idx])
            self._odswiez_przyciski_slajdow_lightbox()

    def lightbox_prev(self):
        self._ustaw_slajd_lightbox((self.lightbox_index - 1) % len(self.lightbox_files))

    def lightbox_next(self):
        self._ustaw_slajd_lightbox((self.lightbox_index + 1) % len(self.lightbox_files))

    def zamknij_lightbox(self):
        for key in (
            "<Left>", "<Right>", "<Escape>",
            "<KeyPress-1>", "<KeyPress-2>", "<KeyPress-3>", "<KeyPress-4>",
            "<KeyPress-c>", "<KeyPress-C>", "<KeyPress-r>", "<KeyPress-R>", "<KeyPress-0>",
        ):
            self.root.unbind(key)
        if hasattr(self, "lightbox_frame") and self.lightbox_frame and self.lightbox_frame.winfo_exists():
            self.lightbox_frame.destroy()
        self.lightbox_frame = None
        self.current_view = "szczegoly"
        # Przywracamy skróty widoku szczegółów bez niszczenia i ponownego budowania 3 zdjęć!
        self.root.bind("<Escape>", lambda e=None: self.pokaz_ekran_galerii(True, reset_filters=False))
        self.root.bind("<BackSpace>", lambda e=None: self.pokaz_ekran_galerii(True, reset_filters=False))
        for num in (1, 2, 3):
            self.root.bind(
                f"<KeyPress-{num}>",
                lambda e=None, idx=num - 1: self.otworz_lightbox(idx) if idx < len(self.szczegoly_pliki) else None,
            )


if __name__ == "__main__":
    root = tk.Tk()
    app = LineupApp(root)
    root.mainloop()

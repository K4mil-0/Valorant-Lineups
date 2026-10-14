import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import os
import shutil
import uuid
from PIL import Image, ImageTk

BASE_DIR = "lineups_data"
CONFIG_FILE = "config_lineups.txt"

if not os.path.exists(BASE_DIR):
    os.makedirs(BASE_DIR)

DOMYSLNI_AGENCI = ["Brimstone", "Sova", "Viper", "Killjoy", "Cypher", "Fade", "Gekko", "Deadlock", "KAY/O", "Breach", "Omen", "Jett", "Raze", "Phoenix", "Reyna", "Yoru", "Neon", "Harbor", "Iso", "Clove"]
DOMYSLNE_MAPY = ["Ascent", "Bind", "Haven", "Split", "Icebox", "Breeze", "Fracture", "Pearl", "Lotus", "Sunset", "Abyss"]

def wczytaj_konfiguracje():
    if not os.path.exists(CONFIG_FILE):
        posortowani_domyslni = sorted(DOMYSLNI_AGENCI)
        posortowane_domyslne = sorted(DOMYSLNE_MAPY)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            f.write("AGENCI:" + ",".join(posortowani_domyslni) + "\n")
            f.write("MAPY:" + ",".join(posortowane_domyslne) + "\n")
        return posortowani_domyslni, posortowane_domyslne
    
    agenci, mapy = [], []
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        for linia in f:
            if linia.startswith("AGENCI:"):
                agenci = [x.strip() for x in linia.replace("AGENCI:", "").split(",") if x.strip()]
            elif linia.startswith("MAPY:"):
                mapy = [x.strip() for x in linia.replace("MAPY:", "").split(",") if x.strip()]
                
    mapy.sort()
    agenci = posortuj_agentow_z_gwiazdkami(agenci)
    return agenci, mapy

def posortuj_agentow_z_gwiazdkami(lista_agentow):
    ulubieni = sorted([a for a in lista_agentow if a.startswith("★")])
    zwykli = sorted([a for a in lista_agentow if not a.startswith("★")])
    return ulubieni + zwykli

def zapisz_konfiguracje(agenci, mapy):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        f.write("AGENCI:" + ",".join(agenci) + "\n")
        f.write("MAPY:" + ",".join(mapy) + "\n")

class LineupApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Valorant Lineup Manager Pro")
        self.root.geometry("1100x700")
        self.root.configure(bg="#0f141c")
        
        self.agenci, self.mapy = wczytaj_konfiguracje()
        
        self.filtr_agent = "Wszyscy"
        self.filtr_mapa = "EMPTY"
        self.filtr_tekst = ""
        
        self.image_cache = []
        self.pil_cache = {}
        self.current_view = "main"
        self.active_folder = ""
        self.resize_timer = None
        
        self.style = ttk.Style()
        self.style.theme_use('default')
        self.style.configure("TCombobox", fieldbackground="#232931", background="#ff4655", foreground="white", arrowcolor="white")
        
        self.root.bind("<Configure>", self.on_window_resize)
        self.pokaz_ekran_glowny()

    def wyczysc_okno(self):
        self.image_cache.clear()
        self.root.unbind("<Left>")
        self.root.unbind("<Right>")
        self.root.unbind("<Escape>")
        self.root.unbind_all("<MouseWheel>")
        for widget in self.root.winfo_children():
            widget.destroy()

    def on_window_resize(self, event):
        if event.widget == self.root:
            if self.resize_timer:
                self.root.after_cancel(self.resize_timer)
            self.resize_timer = self.root.after(150, self.delayed_resize)

    def delayed_resize(self):
        if self.current_view == "galeria":
            self.pokaz_ekran_galerii(rebuild=False)
        elif self.current_view == "szczegoly":
            self.pokaz_szczegoly_lineupu(self.active_folder, rebuild=False)

    def odswiez_listy(self):
        self.agenci, self.mapy = wczytaj_konfiguracje()

    def pobierz_statystyki(self):
        total_lineups = 0
        if os.path.exists(BASE_DIR):
            total_lineups = len([f for f in os.listdir(BASE_DIR) if os.path.isdir(os.path.join(BASE_DIR, f))])
        return total_lineups, len(self.agenci), len(self.mapy)

    def pokaz_ekran_glowny(self):
        self.current_view = "main"
        self.wyczysc_okno()
        self.odswiez_listy()
        
        header_frame = tk.Frame(self.root, bg="#1f2326", height=100)
        header_frame.pack(fill="x", side="top")
        header_frame.pack_propagate(False)
        
        lbl_tytul = tk.Label(header_frame, text="// VALORANT LINEUP MANAGER", font=("Impact", 28), fg="#ff4655", bg="#1f2326")
        lbl_tytul.pack(side="left", padx=30, pady=20)
        
        main_container = tk.Frame(self.root, bg="#0f141c")
        main_container.pack(fill="both", expand=True, padx=40, pady=40)
        
        left_panel = tk.Frame(main_container, bg="#0f141c")
        left_panel.pack(side="left", fill="both", expand=True, padx=(0, 20))
        
        def on_enter_red(e): e.widget.config(bg="#d13e49")
        def on_leave_red(e): e.widget.config(bg="#ff4655")
        def on_enter_grey(e): e.widget.config(bg="#3a3f45")
        def on_leave_grey(e): e.widget.config(bg="#232931")
        
        btn_zobacz = tk.Button(left_panel, text="PRZEGLĄDAJ BAZĘ LINEUPÓW", font=("Arial", 14, "bold"), bg="#ff4655", fg="white", 
                               activebackground="#d13e49", activeforeground="white", bd=0, height=3, cursor="hand2",
                               command=lambda: self.pokaz_ekran_galerii(True, reset_filters=True))
        btn_zobacz.pack(fill="x", pady=10)
        btn_zobacz.bind("<Enter>", on_enter_red)
        btn_zobacz.bind("<Leave>", on_leave_red)
        
        btn_dodaj = tk.Button(left_panel, text="DODAJ NOWY UKŁAD (LINEUP)", font=("Arial", 14, "bold"), bg="#232931", fg="#ece8e1", 
                              activebackground="#3a3f45", activeforeground="white", bd=0, height=3, cursor="hand2",
                              command=self.pokaz_ekran_dodawania)
        btn_dodaj.pack(fill="x", pady=10)
        btn_dodaj.bind("<Enter>", on_enter_grey)
        btn_dodaj.bind("<Leave>", on_leave_grey)

        btn_zarzadzaj = tk.Button(left_panel, text="ZARZĄDZAJ KATEGORIAMI (AGENT / MAPA)", font=("Arial", 12, "bold"), bg="#232931", fg="#ece8e1", 
                                  activebackground="#3a3f45", activeforeground="white", bd=0, height=2, cursor="hand2",
                                  command=self.pokaz_ekran_ustawien)
        btn_zarzadzaj.pack(fill="x", pady=10)
        btn_zarzadzaj.bind("<Enter>", on_enter_grey)
        btn_zarzadzaj.bind("<Leave>", on_leave_grey)
        
        right_panel = tk.LabelFrame(main_container, text=" STATYSTYKI TWOJEJ BAZY ", font=("Arial", 11, "bold"), fg="#ff4655", bg="#151b24", bd=1, padx=20, pady=20)
        right_panel.pack(side="right", fill="both", expand=True, padx=(20, 0))
        
        n_lineups, n_agents, n_maps = self.pobierz_statystyki()
        
        stat_frame1 = tk.Frame(right_panel, bg="#232931", pady=15)
        stat_frame1.pack(fill="x", pady=8)
        tk.Label(stat_frame1, text=str(n_lineups), font=("Impact", 24), fg="#ff4655", bg="#232931").pack()
        tk.Label(stat_frame1, text="Zapisanych lineupów ogółem", font=("Arial", 10, "bold"), fg="lightgray", bg="#232931").pack()
        
        stat_frame2 = tk.Frame(right_panel, bg="#232931", pady=10)
        stat_frame2.pack(fill="x", pady=8)
        tk.Label(stat_frame2, text=str(n_agents), font=("Impact", 18), fg="white", bg="#232931").pack()
        tk.Label(stat_frame2, text="Aktywnych Agentów w menu", font=("Arial", 9), fg="gray", bg="#232931").pack()
        
        stat_frame3 = tk.Frame(right_panel, bg="#232931", pady=10)
        stat_frame3.pack(fill="x", pady=8)
        tk.Label(stat_frame3, text=str(n_maps), font=("Impact", 18), fg="white", bg="#232931").pack()
        tk.Label(stat_frame3, text="Aktywnych Map w menu", font=("Arial", 9), fg="gray", bg="#232931").pack()

    def pokaz_ekran_ustawien(self):
        self.current_view = "ustawienia"
        self.wyczysc_okno()
        self.odswiez_listy()

        btn_wstecz = tk.Button(self.root, text="← Menu Główne", font=("Arial", 11, "bold"), bg="#0f141c", fg="white", bd=0, cursor="hand2", command=self.pokaz_ekran_glowny)
        btn_wstecz.pack(anchor="w", padx=20, pady=10)

        tk.Label(self.root, text="ZARZĄDZAJ KATEGORIAMI", font=("Arial", 18, "bold"), fg="#ff4655", bg="#0f141c").pack(pady=10)

        main_settings_frame = tk.Frame(self.root, bg="#0f141c")
        main_settings_frame.pack(fill="both", expand=True, padx=40, pady=10)

        agent_box = tk.LabelFrame(main_settings_frame, text=" Agenci (★ na górze) ", font=("Arial", 12, "bold"), fg="white", bg="#151b24", padx=15, pady=15)
        agent_box.pack(side="left", fill="both", expand=True, padx=10)

        self.list_agents = tk.Listbox(agent_box, bg="#232931", fg="white", font=("Arial", 10), bd=0, highlightthickness=0, selectbackground="#ff4655")
        self.list_agents.pack(fill="both", expand=True, pady=5)
        for a in self.agenci: self.list_agents.insert(tk.END, a)

        entry_agent_frame = tk.Frame(agent_box, bg="#151b24")
        entry_agent_frame.pack(fill="x", pady=5)
        self.entry_new_agent = tk.Entry(entry_agent_frame, font=("Arial", 11), bg="#232931", fg="white", bd=1)
        self.entry_new_agent.pack(side="left", fill="x", expand=True, padx=(0, 5))
        
        tk.Button(entry_agent_frame, text="Dodaj", bg="#ff4655", fg="white", bd=0, padx=10, font=("Arial", 9, "bold"), command=self.dodaj_agenta).pack(side="right")
        
        btn_fav = tk.Button(agent_box, text="Oznacz jako ulubiony (Gwiazdka)", bg="#232931", fg="#ece8e1", font=("Arial", 9, "bold"), bd=0, pady=5, command=self.przelacz_ulubionego)
        btn_fav.pack(fill="x", pady=2)
        
        tk.Button(agent_box, text="Usuń zaznaczonego", bg="#291616", fg="#ff4655", font=("Arial", 9, "bold"), bd=0, pady=5, command=self.usun_agenta).pack(fill="x", pady=2)

        map_box = tk.LabelFrame(main_settings_frame, text=" Mapy (Alfabetycznie) ", font=("Arial", 12, "bold"), fg="white", bg="#151b24", padx=15, pady=15)
        map_box.pack(side="left", fill="both", expand=True, padx=10)

        self.list_maps = tk.Listbox(map_box, bg="#232931", fg="white", font=("Arial", 10), bd=0, highlightthickness=0, selectbackground="#ff4655")
        self.list_maps.pack(fill="both", expand=True, pady=5)
        for m in self.mapy: self.list_maps.insert(tk.END, m)

        entry_map_frame = tk.Frame(map_box, bg="#151b24")
        entry_map_frame.pack(fill="x", pady=5)
        self.entry_new_map = tk.Entry(entry_map_frame, font=("Arial", 11), bg="#232931", fg="white", bd=1)
        self.entry_new_map.pack(side="left", fill="x", expand=True, padx=(0, 5))
        
        tk.Button(entry_map_frame, text="Dodaj", bg="#ff4655", fg="white", bd=0, padx=10, font=("Arial", 9, "bold"), command=self.dodaj_mape).pack(side="right")
        tk.Button(map_box, text="Usuń zaznaczoną", bg="#291616", fg="#ff4655", font=("Arial", 9, "bold"), bd=0, pady=5, command=self.usun_mape).pack(fill="x", pady=5)

    def przelacz_ulubionego(self):
        zaznaczony = self.list_agents.curselection()
        if zaznaczony:
            index = zaznaczony[0]
            nazwa = self.list_agents.get(index)
            
            self.agenci.remove(nazwa)
            if nazwa.startswith("★ "):
                nowa_nazwa = nazwa.replace("★ ", "")
            else:
                nowa_nazwa = "★ " + nazwa
                
            self.agenci.append(nowa_nazwa)
            self.agenci = posortuj_agentow_z_gwiazdkami(self.agenci)
            zapisz_konfiguracje(self.agenci, self.mapy)
            self.pokaz_ekran_ustawien()

    def dodaj_agenta(self):
        nowy = self.entry_new_agent.get().strip()
        if nowy and nowy not in self.agenci and ("★ " + nowy) not in self.agenci:
            self.agenci.append(nowy)
            self.agenci = posortuj_agentow_z_gwiazdkami(self.agenci)
            zapisz_konfiguracje(self.agenci, self.mapy)
            self.pokaz_ekran_ustawien()
        self.entry_new_agent.delete(0, tk.END)

    def usun_agenta(self):
        zaznaczony = self.list_agents.curselection()
        if zaznaczony:
            index = zaznaczony[0]
            usun_nazwa = self.list_agents.get(index)
            if messagebox.askyesno("Potwierdzenie", f"Czy chcesz usunąć agenta '{usun_nazwa}' z listy wyborów?"):
                self.agenci.remove(usun_nazwa)
                zapisz_konfiguracje(self.agenci, self.mapy)
                self.pokaz_ekran_ustawien()

    def dodaj_mape(self):
        nowa = self.entry_new_map.get().strip()
        if nowa and nowa not in self.mapy:
            self.mapy.append(nowa)
            self.mapy.sort()
            zapisz_konfiguracje(self.agenci, self.mapy)
            self.pokaz_ekran_ustawien()
        self.entry_new_map.delete(0, tk.END)

    def usun_mape(self):
        zaznaczona = self.list_maps.curselection()
        if zaznaczona:
            index = zaznaczona[0]
            usun_nazwa = self.list_maps.get(index)
            if messagebox.askyesno("Potwierdzenie", f"Czy chcesz usunąć mapę '{usun_nazwa}' z listy wyborów?"):
                self.mapy.remove(usun_nazwa)
                zapisz_konfiguracje(self.agenci, self.mapy)
                self.pokaz_ekran_ustawien()

    def pokaz_ekran_dodawania(self):
        self.current_view = "dodawanie"
        self.wyczysc_okno()
        self.odswiez_listy()
        
        self.sciezki_szczegoly = []
        self.sciezka_okladka = ""

        tk.Label(self.root, text="DODAJ NOWY LINEUP", font=("Arial", 18, "bold"), fg="#ff4655", bg="#0f141c").pack(pady=15)

        meta_frame = tk.Frame(self.root, bg="#151b24", padx=25, pady=20, bd=1, relief="solid")
        meta_frame.pack(pady=5)

        tk.Label(meta_frame, text="Agent / Postać:", font=("Arial", 11), fg="#ece8e1", bg="#151b24").grid(row=0, column=0, padx=10, pady=5, sticky="e")
        self.combo_agent = ttk.Combobox(meta_frame, values=self.agenci, font=("Arial", 11), state="readonly", width=25)
        self.combo_agent.grid(row=0, column=1, padx=10, pady=5)
        if self.agenci: self.combo_agent.set(self.agenci[0])

        tk.Label(meta_frame, text="Mapa:", font=("Arial", 11), fg="#ece8e1", bg="#151b24").grid(row=1, column=0, padx=10, pady=5, sticky="e")
        self.combo_mapa = ttk.Combobox(meta_frame, values=self.mapy, font=("Arial", 11), state="readonly", width=25)
        self.combo_mapa.grid(row=1, column=1, padx=10, pady=5)
        if self.mapy: self.combo_mapa.set(self.mapy[0])

        tk.Label(meta_frame, text="Krótki opis / Tytuł:", font=("Arial", 11), fg="#ece8e1", bg="#151b24").grid(row=2, column=0, padx=10, pady=5, sticky="e")
        self.entry_opis = tk.Entry(meta_frame, font=("Arial", 11), bg="#232931", fg="white", bd=1, width=27, insertbackground="white")
        self.entry_opis.grid(row=2, column=1, padx=10, pady=5)

        tk.Label(self.root, text="Krok 1: Wybierz 3 zdjęcia (szczegóły lineupu)", font=("Arial", 11), fg="#ece8e1", bg="#0f141c").pack(pady=8)
        btn_wybierz_szczegoly = tk.Button(self.root, text="Wybierz 3 zdjęcia", font=("Arial", 10, "bold"), bg="#232931", fg="white", width=22, bd=0, command=self.wybierz_szczegoly)
        btn_wybierz_szczegoly.pack()
        self.lbl_status_szczegoly = tk.Label(self.root, text="Nie wybrano plików", font=("Arial", 9), fg="gray", bg="#0f141c")
        self.lbl_status_szczegoly.pack(pady=2)

        tk.Label(self.root, text="Krok 2: Wybierz czwarte zdjęcie (okładka na kafelek)", font=("Arial", 11), fg="#ece8e1", bg="#0f141c").pack(pady=8)
        btn_wybierz_okladke = tk.Button(self.root, text="Wybierz okładkę", font=("Arial", 10, "bold"), bg="#232931", fg="white", width=22, bd=0, command=self.wybierz_okladke)
        btn_wybierz_okladke.pack()
        self.lbl_status_okladka = tk.Label(self.root, text="Nie wybrano okładki", font=("Arial", 9), fg="gray", bg="#0f141c")
        self.lbl_status_okladka.pack(pady=2)

        btn_zapisz = tk.Button(self.root, text="ZAPISZ LINEUP", font=("Arial", 14, "bold"), bg="#ff4655", fg="white", width=25, height=2, bd=0, command=self.zapisz_lineup_do_bazy)
        btn_zapisz.pack(pady=15)
        
        btn_anuluj = tk.Button(self.root, text="Anuluj i wróć", font=("Arial", 10), bg="#0f141c", fg="gray", bd=0, command=self.pokaz_ekran_glowny)
        btn_anuluj.pack()

    def wybierz_szczegoly(self):
        pliki = filedialog.askopenfilenames(title="Wybierz dokładnie 3 zdjęcia szczegółowe", filetypes=[("Obrazy", "*.png *.jpg *.jpeg")])
        if len(pliki) == 3:
            self.sciezki_szczegoly = list(pliki)
            self.lbl_status_szczegoly.config(text=f"Wybrano 3 pliki", fg="lightgreen")
        else:
            messagebox.showerror("Błąd", "Musisz wybrać dokładnie 3 zdjęcia na raz!")

    def wybierz_okladke(self):
        plik = filedialog.askopenfilename(title="Wybierz zdjęcie na okładkę", filetypes=[("Obrazy", "*.png *.jpg *.jpeg")])
        if plik:
            self.sciezka_okladka = plik
            self.lbl_status_okladka.config(text=f"Wybrano: {os.path.basename(plik)}", fg="lightgreen")

    def zapisz_lineup_do_bazy(self):
        if len(self.sciezki_szczegoly) != 3 or not self.sciezka_okladka:
            messagebox.showwarning("Błąd", "Uzupełnij wszystkie zdjęcia!")
            return
        
        lineup_id = str(uuid.uuid4())[:8]
        folder_sciezka = os.path.join(BASE_DIR, lineup_id)
        os.makedirs(folder_sciezka, exist_ok=True)
        
        opis_clean = self.entry_opis.get().strip().replace("\n", " ")
        with open(os.path.join(folder_sciezka, "info.txt"), "w", encoding="utf-8") as f:
            f.write(f"Agent: {self.combo_agent.get()}\n")
            f.write(f"Mapa: {self.combo_mapa.get()}\n")
            f.write(f"Opis: {opis_clean}\n")
        
        shutil.copy(self.sciezka_okladka, os.path.join(folder_sciezka, "okladka.png"))
        for i, sciezka in enumerate(self.sciezki_szczegoly):
            shutil.copy(sciezka, os.path.join(folder_sciezka, f"szczegol_{i+1}.png"))
            
        messagebox.showinfo("Sukces", "Lineup został pomyślnie dodany!")
        self.pokaz_ekran_glowny()

    def get_cached_pil_image(self, path):
        if path not in self.pil_cache:
            self.pil_cache[path] = Image.open(path)
        return self.pil_cache[path]

    def _on_mousewheel(self, event):
        if hasattr(self, 'canvas') and self.canvas.winfo_exists():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def pokaz_ekran_galerii(self, rebuild=True, reset_filters=False):
        if rebuild:
            if reset_filters:
                self.filtr_mapa = "EMPTY"
                self.filtr_agent = "Wszyscy"
                self.filtr_tekst = ""

            self.current_view = "galeria"
            self.wyczysc_okno()
            self.odswiez_listy()
            
            master_gallery_frame = tk.Frame(self.root, bg="#0f141c")
            master_gallery_frame.pack(fill="both", expand=True)
            
            sidebar = tk.Frame(master_gallery_frame, bg="#151b24", width=260, bd=0)
            sidebar.pack(side="left", fill="y")
            sidebar.pack_propagate(False)
            
            btn_wstecz = tk.Button(sidebar, text="← MENU GŁÓWNE", font=("Arial", 11, "bold"), bg="#1f2326", fg="white", bd=0, padx=10, pady=10, cursor="hand2", command=self.pokaz_ekran_glowny)
            btn_wstecz.pack(fill="x", side="top", pady=(0, 20))
            
            filter_section = tk.Frame(sidebar, bg="#151b24", padx=15)
            filter_section.pack(fill="x", side="top")
            
            tk.Label(filter_section, text="WYSZUKIWARKA", font=("Arial", 10, "bold"), fg="#ff4655", bg="#151b24").pack(anchor="w", pady=(10, 2))
            self.entry_szukaj = tk.Entry(filter_section, font=("Arial", 11), bg="#232931", fg="white", bd=1, insertbackground="white")
            self.entry_szukaj.pack(fill="x", pady=5)
            if self.filtr_tekst:
                self.entry_szukaj.insert(0, self.filtr_tekst)
            self.entry_szukaj.bind("<KeyRelease>", self.odswiez_filtry_tekstowe)

            tk.Label(filter_section, text="AGENT / POSTAĆ", font=("Arial", 10, "bold"), fg="#ff4655", bg="#151b24").pack(anchor="w", pady=(15, 2))
            lista_filtr_agent = ["Wszyscy"] + self.agenci
            self.filter_agent_combo = ttk.Combobox(filter_section, values=lista_filtr_agent, state="readonly", font=("Arial", 10))
            self.filter_agent_combo.set(self.filtr_agent)
            self.filter_agent_combo.pack(fill="x", pady=5)
            self.filter_agent_combo.bind("<<ComboboxSelected>>", self.odswiez_filtry)

            tk.Label(filter_section, text="MAPA TAKTYCZNA", font=("Arial", 10, "bold"), fg="#ff4655", bg="#151b24").pack(anchor="w", pady=(15, 2))
            lista_filtr_mapa = ["Wszystkie"] + self.mapy
            self.filter_mapa_combo = ttk.Combobox(filter_section, values=lista_filtr_mapa, state="readonly", font=("Arial", 10))
            self.filter_mapa_combo.set(self.filtr_mapa)
            self.filter_mapa_combo.pack(fill="x", pady=5)
            self.filter_mapa_combo.bind("<<ComboboxSelected>>", self.odswiez_filtry)
            
            info_box = tk.LabelFrame(sidebar, text=" SKRÓTY KLAWIATURY ", font=("Arial", 9, "bold"), fg="gray", bg="#1f2326", bd=1, padx=10, pady=10)
            info_box.pack(fill="x", side="bottom", padx=15, pady=20)
            
            tk.Label(info_box, text="W trybie pełnoekranowym:", font=("Arial", 9, "italic"), fg="lightgray", bg="#1f2326").pack(anchor="w", pady=2)
            tk.Label(info_box, text="[ Esc ]  - Zamknij podgląd", font=("Arial", 9, "bold"), fg="#ff4655", bg="#1f2326").pack(anchor="w", pady=2)
            tk.Label(info_box, text="[ ◀ ]    - Poprzednie zdjęcie", font=("Arial", 9), fg="white", bg="#1f2326").pack(anchor="w", pady=1)
            tk.Label(info_box, text="[ ▶ ]    - Następne zdjęcie", font=("Arial", 9), fg="white", bg="#1f2326").pack(anchor="w", pady=1)

            right_container = tk.Frame(master_gallery_frame, bg="#0f141c")
            right_container.pack(side="right", fill="both", expand=True)

            self.canvas = tk.Canvas(right_container, bg="#0f141c", highlightthickness=0)
            self.scrollbar = tk.Scrollbar(right_container, orient="vertical", command=self.canvas.yview)
            self.scrollable_frame = tk.Frame(self.canvas, bg="#0f141c")
            
            self.scrollable_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
            self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
            self.canvas.configure(yscrollcommand=self.scrollbar.set)
            
            def on_canvas_configure(event):
                self.canvas.itemconfig(self.canvas_window, width=event.width)
            self.canvas.bind('<Configure>', on_canvas_configure)
            
            self.canvas.pack(side="left", fill="both", expand=True, padx=10, pady=10)
            self.scrollbar.pack(side="right", fill="y")
            
            self.root.bind_all("<MouseWheel>", self._on_mousewheel)

        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        self.image_cache.clear()

        self.root.update_idletasks()

        if self.filtr_mapa == "EMPTY":
            tk.Label(self.scrollable_frame, text="// WYBIERZ MAPĘ LUB AGENTA Z FILTRÓW", font=("Impact", 22), fg="#ff4655", bg="#0f141c").pack(pady=100)
            return

        if not os.path.exists(BASE_DIR):
            return
            
        foldery_lineupow = [f for f in os.listdir(BASE_DIR) if os.path.isdir(os.path.join(BASE_DIR, f))]
        
        canvas_width = max(300, self.canvas.winfo_width())
        min_kafelek_w = 230
        kolumny = max(1, canvas_width // (min_kafelek_w + 20))
        kafelek_width = max(200, (canvas_width - (kolumny + 1) * 20) // kolumny)
        kafelek_height = int(kafelek_width * 0.56)

        widoczne_indeksy = 0
        for folder in foldery_lineupow:
            sciezka_folderu = os.path.join(BASE_DIR, folder)
            sciezka_okladki = os.path.join(sciezka_folderu, "okladka.png")
            sciezka_info = os.path.join(sciezka_folderu, "info.txt")
            
            agent_pliku = "Nieznany"
            mapa_pliku = "Nieznana"
            opis_pliku = ""
            
            if os.path.exists(sciezka_info):
                with open(sciezka_info, "r", encoding="utf-8") as f:
                    linie = f.readlines()
                    for linia in linie:
                        if linia.startswith("Agent:"): agent_pliku = linia.split(":")[1].strip()
                        if linia.startswith("Mapa:"): mapa_pliku = linia.split(":")[1].strip()
                        if linia.startswith("Opis:"): opis_pliku = linia.split(":")[1].strip()

            if self.filtr_agent != "Wszyscy" and agent_pliku != self.filtr_agent:
                continue
            if self.filtr_mapa != "Wszystkie" and mapa_pliku != self.filtr_mapa:
                continue
                
            if self.filtr_tekst:
                txt = self.filtr_tekst.lower()
                if txt not in agent_pliku.lower() and txt not in mapa_pliku.lower() and txt not in opis_pliku.lower():
                    continue

            if os.path.exists(sciezka_okladki):
                try:
                    item_frame = tk.Frame(self.scrollable_frame, bg="#232931", highlightbackground="#ff4655", highlightcolor="#ff4655", highlightthickness=1)
                    
                    img_raw = self.get_cached_pil_image(sciezka_okladki)
                    img = img_raw.resize((kafelek_width, kafelek_height), Image.Resampling.NEAREST)
                    img_tk = ImageTk.PhotoImage(img)
                    self.image_cache.append(img_tk)
                    
                    btn_kafelek = tk.Button(item_frame, image=img_tk, bg="#151b24", bd=0, highlightthickness=0, cursor="hand2",
                                           command=lambda f=sciezka_folderu: self.pokaz_szczegoly_lineupu(f, True))
                    btn_kafelek.pack(side="top")

                    tekst_podpisu = f"// {agent_pliku.upper()} · {mapa_pliku.upper()}"
                    if opis_pliku:
                        tekst_podpisu += f"\n{opis_pliku}"
                        
                    lbl_tagi = tk.Label(item_frame, text=tekst_podpisu, font=("Arial", 9, "bold"), fg="white", bg="#232931", pady=6, justify="center")
                    lbl_tagi.pack(side="top", fill="x")

                    btn_usun = tk.Button(item_frame, text="USUŃ", font=("Arial", 8, "bold"), bg="#291616", fg="#ff4655", 
                                         activebackground="#ff4655", activeforeground="white", bd=0, pady=3, cursor="hand2",
                                         command=lambda f=sciezka_folderu: self.usun_lineup(f))
                    btn_usun.pack(side="top", fill="x")
                    
                    rzad = widoczne_indeksy // kolumny
                    kol = widoczne_indeksy % kolumny
                    item_frame.grid(row=rzad, column=kol, padx=10, pady=10, sticky="n")
                    widoczne_indeksy += 1
                except Exception as e:
                    print(e)
                    
        if widoczne_indeksy == 0:
            tk.Label(self.scrollable_frame, text="Brak lineupów spełniających kryteria.", font=("Arial", 11), fg="gray", bg="#0f141c").pack(pady=40)

    def odswiez_filtry(self, event):
        self.filtr_agent = self.filter_agent_combo.get()
        self.filtr_mapa = self.filter_mapa_combo.get()
        self.pokaz_ekran_galerii(rebuild=False)

    def odswiez_filtry_tekstowe(self, event):
        self.filtr_tekst = self.entry_szukaj.get()
        self.pokaz_ekran_galerii(rebuild=False)

    def usun_lineup(self, sciezka_folderu):
        if messagebox.askyesno("Potwierdzenie", "Czy na pewno chcesz usunąć ten lineup?"):
            try:
                shutil.rmtree(sciezka_folderu)
                self.pokaz_ekran_galerii(rebuild=False)
            except Exception as e:
                messagebox.showerror("Błąd", str(e))

    def pokaz_szczegoly_lineupu(self, sciezka_folderu, rebuild=True):
        self.active_folder = sciezka_folderu
        if rebuild:
            self.current_view = "szczegoly"
            self.wyczysc_okno()
            
            btn_wstecz = tk.Button(self.root, text="← Wróć do galerii", font=("Arial", 11, "bold"), bg="#0f141c", fg="white", bd=0, cursor="hand2", command=lambda: self.pokaz_ekran_galerii(True, reset_filters=False))
            btn_wstecz.pack(anchor="w", padx=20, pady=10)
            
            self.frame_zdjecia = tk.Frame(self.root, bg="#0f141c")
            self.frame_zdjecia.pack(fill="both", expand=True, padx=10, pady=10)

        for widget in self.frame_zdjecia.winfo_children():
            widget.destroy()
            
        window_width = self.root.winfo_width()
        window_height = self.root.winfo_height() - 60
        
        is_vertical = window_height > window_width

        if is_vertical:
            box_width = max(150, window_width - 40)
            box_height = max(100, (window_height - 60) // 3)
            side_pack = "top"
        else:
            box_width = max(150, (window_width - 60) // 3)
            box_height = max(150, window_height)
            side_pack = "left"

        self.szczegoly_pliki = []
        for i in range(1, 4):
            sciezka_szczegolu = os.path.join(sciezka_folderu, f"szczegol_{i}.png")
            if os.path.exists(sciezka_szczegolu):
                self.szczegoly_pliki.append(sciezka_szczegolu)
                try:
                    img_raw = self.get_cached_pil_image(sciezka_szczegolu)
                    img = img_raw.copy()
                    img.thumbnail((box_width, box_height), Image.Resampling.NEAREST)
                    img_tk = ImageTk.PhotoImage(img)
                    self.image_cache.append(img_tk)
                    
                    btn_zdjecie = tk.Button(self.frame_zdjecia, image=img_tk, bg="#0f141c", bd=0, highlightthickness=0, cursor="hand2",
                                           command=lambda idx=i-1: self.otworz_lightbox(idx))
                    btn_zdjecie.pack(side=side_pack, expand=True, fill="both", padx=5, pady=5)
                except Exception as e:
                    tk.Label(self.frame_zdjecia, text="Błąd", fg="red", bg="#0f141c").pack(side=side_pack, expand=True)

    def otworz_lightbox(self, start_idx):
        self.current_view = "lightbox"
        self.lightbox_index = start_idx
        
        self.lightbox_frame = tk.Frame(self.root, bg="black")
        self.lightbox_frame.place(x=0, y=0, relwidth=1.0, relheight=1.0)
        
        btn_zamknij = tk.Button(self.lightbox_frame, text="ZAMKNIJ X", font=("Arial", 12, "bold"), bg="#ff4655", fg="white", bd=0, padx=15, pady=5, cursor="hand2", command=self.zamknij_lightbox)
        btn_zamknij.pack(side="top", anchor="ne", padx=20, pady=20)
        
        viewer_frame = tk.Frame(self.lightbox_frame, bg="black")
        viewer_frame.pack(expand=True, fill="both", padx=10)
        
        self.btn_prev = tk.Button(viewer_frame, text="◀", font=("Arial", 30, "bold"), bg="black", fg="white", activebackground="black", activeforeground="#ff4655", bd=0, cursor="hand2", command=self.lightbox_prev)
        self.btn_prev.pack(side="left", padx=20)
        
        self.lightbox_label = tk.Label(viewer_frame, bg="black")
        self.lightbox_label.pack(side="left", expand=True, fill="both")
        
        self.btn_next = tk.Button(viewer_frame, text="▶", font=("Arial", 30, "bold"), bg="black", fg="white", activebackground="black", activeforeground="#ff4655", bd=0, cursor="hand2", command=self.lightbox_next)
        self.btn_next.pack(side="left", padx=20)
        
        self.root.bind("<Left>", lambda e: self.lightbox_prev())
        self.root.bind("<Right>", lambda e: self.lightbox_next())
        self.root.bind("<Escape>", lambda e: self.zamknij_lightbox())
        
        self.lightbox_frame.bind("<Configure>", lambda e: self.renderuj_lightbox_image())
        self.renderuj_lightbox_image()

    def renderuj_lightbox_image(self):
        if not hasattr(self, 'lightbox_frame') or not self.lightbox_frame.winfo_exists():
            return
        sciezka = self.szczegoly_pliki[self.lightbox_index]
        w_width = self.lightbox_frame.winfo_width() - 200
        w_height = self.lightbox_frame.winfo_height() - 120
        if w_width < 100 or w_height < 100: return

        try:
            img_raw = self.get_cached_pil_image(sciezka)
            img = img_raw.copy()
            img.thumbnail((w_width, w_height), Image.Resampling.BILINEAR)
            self.lightbox_img_tk = ImageTk.PhotoImage(img)
            self.lightbox_label.config(image=self.lightbox_img_tk)
        except Exception as e:
            print(e)

    def lightbox_prev(self):
        self.lightbox_index = (self.lightbox_index - 1) % len(self.szczegoly_pliki)
        self.renderuj_lightbox_image()

    def lightbox_next(self):
        self.lightbox_index = (self.lightbox_index + 1) % len(self.szczegoly_pliki)
        self.renderuj_lightbox_image()

    def zamknij_lightbox(self):
        self.root.unbind("<Left>")
        self.root.unbind("<Right>")
        self.root.unbind("<Escape>")
        self.lightbox_frame.destroy()
        self.pokaz_szczegoly_lineupu(self.active_folder, rebuild=True)

if __name__ == "__main__":
    root = tk.Tk()
    app = LineupApp(root)
    root.mainloop()
# 🎯 Valorant Lineup Manager Pro v2.0

Desktopowa aplikacja stworzona w języku **Python** (`Tkinter` + `Pillow`), służąca do budowania i błyskawicznego przeglądania własnej, lokalnej bazy lineupów do gry **VALORANT**. Zaprojektowana pod szybkie użycie w trakcie meczu — również na **drugim, pionowym monitorze** lub w trybie przypiętym nad grą.

---

## ✨ Główne funkcje (v2.0)

* **Perfekcyjna obsługa pionowych i poziomych monitorów (High-DPI):**
  * Silnik wyświetlania zdjęć oparty na `Canvas` — 3 kroki lineupu układają się w idealnie równych częściach ekranu (1×3 w pionie, 3×1 w poziomie lub siatka 2×2 z okładką) **bez ucinania zdjęć i migotania**.
  * Automatyczne przełączanie panelu filtrów w kompaktowy pasek górny na wąskich / pionowych ekranach.
  * Ostre skalowanie `LANCZOS` / `BICUBIC` zamiast poszarpanych pikseli.
* **Płynny Zoom pod kursorem i przesuwanie (Pan & Zoom):**
  * Przybliżanie kółkiem myszy (`100%` – `1200%`) bezpośrednio w punkt kursora zarówno w widoku 3 kroków, jak i na pełnym ekranie (Lightbox) — idealne do sprawdzenia pojedynczego piksela celownika na niebie.
  * Przeciąganie przybliżonego zdjęcia lewym przyciskiem myszy oraz szybki reset (`PPM`, podwójne kliknięcie lub klawisz `R` / `0`).
  * Wbudowany **celownik pomocniczy (`🎯 Celownik` / klawisz `C`)**.
* **Tryb meczowy: Zawsze na wierzchu + Tryb kompaktowy + Przezroczystość:**
  * `📌 Na wierzchu [F8]` — przypina okno nad innymi aplikacjami (np. Valorantem w trybie *Windowed Fullscreen*).
  * `⚡ Pion / Kompakt [F9]` — jednym klawiszem przełącza okno w wąski pionowy panel meczowy.
  * `◐ 100% / 90% / 78%` — szybka zmiana przezroczystości okna.
* **Tagi meczowe, szybkie filtry i ulubione lineupy (`★`):**
  * Błyskawiczne filtrowanie jednym kliknięciem po **Site (`A`, `B`, `C`, `Mid`)**, **Stronie (`Attack`, `Defense`)**, **Typie utility (`Molly`, `Oneway`, `Smoke`, `Post-plant`, `Recon`, `Wall`, `Flash`)** oraz **Ulubionych lineupach (`★`)**.
  * Automatyczne rozpoznawanie Site i Typu z tytułów starszych lineupów (100% kompatybilności wstecznej z bazą v1).
  * Ekran szybkiego wyboru mapy jednym kliknięciem (wraz z podglądem i licznikiem lineupów na każdej mapie).
* **Edycja lineupów + Wygodny kreator ze schowkiem (`Ctrl+V`):**
  * Możliwość pełnej edycji istniejących lineupów (tytułu, agenta, mapy, tagów, notatek oraz pojedynczych zdjęć).
  * **Wklejanie wycinków ekranu bezpośrednio ze schowka (`Ctrl+V`)** po zrobieniu `Win+Shift+S` lub `PrtScn` w grze — bez konieczności ręcznego zapisywania plików.
  * Podgląd wszystkich slotów na żywo, zamiana kolejności kroków jednym kliknięciem (`⇄`) oraz **automatyczna okładka z Kroku 3**.
* **Kopia zapasowa ZIP (Eksport / Import):**
  * Eksport całej bazy (`lineups_data` + `config_lineups.txt`) do jednego pliku `.zip` oraz bezpieczny import / scalanie lineupów z archiwum.

---

## ⌨️ Skróty klawiszowe

| Skrót | Działanie |
| :--- | :--- |
| `F8` | Przełącz tryb **Zawsze na wierzchu (Always on Top)** |
| `F9` | Przełącz **Tryb Kompaktowy (Pionowy)** |
| `Kółko myszy` | Przybliż / oddal zdjęcie dokładnie w miejscu kursora |
| `LPM + ruch` | Przesuwaj przybliżone zdjęcie |
| `PPM` / `2× LPM` / `R` / `0` | Resetuj przybliżenie zdjęcia do `100%` |
| `1` / `2` / `3` / `4` | Szybkie przejście do Kroku 1, 2, 3 lub Okładki |
| `◀` / `▶` | Poprzednie / następne zdjęcie w trybie pełnoekranowym |
| `C` | Włącz / wyłącz linie pomocniczego celownika w Lightboxie |
| `Ctrl + V` | Wklej zrzut ekranu ze schowka do aktywnego kroku (w kreatorze) |
| `Esc` / `Backspace` | Zamknij pełny ekran / wróć do galerii |

---

## 🚀 Jak pobrać i uruchomić?

### Sposób 1: Gotowa aplikacja `.exe` (Windows – bez instalacji Pythona)
1. Pobierz najnowsze wydanie `lineupy.exe` z zakładki **[📥 Releases (Pobierz najnowszą wersję)](https://github.com/K4mil-0/Valorant-Lineups/releases/latest)** lub bezpośrednio z plików repozytorium.
2. Uruchom pobrany plik `lineupy.exe`.
3. Przy pierwszym uruchomieniu program sam utworzy obok siebie plik konfiguracyjny `config_lineups.txt` (z domyślną listą agentów i map) oraz folder `lineups_data` na Twoje zrzuty ekranu.

### Sposób 2: Uruchomienie z kodu źródłowego (`.py`)
1. Upewnij się, że masz zainstalowanego **Pythona 3.x**.
2. Zainstaluj bibliotekę **Pillow**:
   ```bash
   pip install Pillow
   ```
3. Uruchom aplikację:
   ```bash
   python lineupy.py
   ```

---

## 🛠️ Technologie
* **Python 3**
* **Tkinter / ttk** – responsywny interfejs graficzny (GUI) z obsługą High-DPI
* **Pillow (PIL)** – przetwarzanie, skalowanie `LANCZOS`, obsługa schowka (`ImageGrab`) i cache miniatur

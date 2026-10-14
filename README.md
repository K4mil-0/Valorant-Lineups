# 🎯 Valorant Lineup Manager Pro

Desktopowa aplikacja stworzona w języku **Python** (Tkinter + Pillow), służąca do budowania własnej, lokalnej bazy lineupów do gry **VALORANT**. Pozwala na błyskawiczne wyszukiwanie ustawień podczas meczu bez konieczności przekopywania się przez foldery ze zrzutami ekranu czy filmy na YouTube.

---

## ✨ Główne funkcje

* **System 3 kroków + Okładka:** Każdy lineup składa się ze zdjęcia głównego (okładki widocznej na kafelku w galerii, np. miejsce lądowania utility) oraz **3 zdjęć szczegółowych** (np. pozycja stania, punkt celowania na niebie i dokładny detal celownika).
* **Zaawansowana galeria i filtrowanie:**
  * Filtrowanie po **Agencie** oraz **Mapie taktycznej**.
  * Wyszukiwarka tekstowa działająca w czasie rzeczywistym (szuka po nazwie agenta, mapy oraz opisie/tytule).
* **System ulubionych agentów (`★`):** Możliwość oznaczenia swoich mainów gwiazdką w ustawieniach – wybrani agenci są automatycznie przypinani na samej górze list wyboru.
* **Zarządzanie kategoriami:** Możliwość swobodnego dodawania i usuwania nowych agentów oraz map z poziomu aplikacji (np. po wyjściu nowej aktualizacji gry) bez konieczności edycji kodu.
* **Responsywny układ (Pion / Poziom):** Widok szczegółów lineupu automatycznie dopasowuje układ 3 zdjęć – ustawia je obok siebie na szerokim ekranie lub jedno pod drugim, gdy okno aplikacji jest wąskie/pionowe (idealne na drugi, pionowy monitor!).
* **Tryb pełnoekranowy (Lightbox):** Podgląd pojedynczego zrzutu ekranu w pełnej rozdzielczości z obsługą klawiatury:
  * `◀` / `▶` – przełączanie między 3 zdjęciami szczegółowymi,
  * `Esc` – szybkie zamknięcie podglądu.
* **Statystyki bazy:** Licznik zapisanych lineupów, aktywnych agentów oraz map na ekranie głównym.
* **Dark Mode UI:** Ciemny motyw utrzymany w kolorystyce VALORANT (`#0f141c` / `#ff4655`).

---

## 🚀 Jak pobrać i uruchomić?

Aplikacja nie wymaga instalowania Pythona ani żadnych dodatkowych bibliotek:

1. Przejdź do sekcji wydań i pobierz gotową aplikację tutaj: **[📥 Pobierz Valorant Lineup Manager Pro (v1)](https://github.com/K4mil-0/Valorant-Lineups/releases/tag/v1)** (plik `lineupy.exe` na dole w sekcji *Assets*).
2. Uruchom pobrany plik.
3. Przy pierwszym uruchomieniu program sam utworzy obok siebie plik konfiguracyjny `config_lineups.txt` (z domyślną listą agentów i map) oraz folder `lineups_data` na Twoje zrzuty ekranu.

---

## 🛠️ Technologie
* **Python 3**
* **Tkinter / ttk** – interfejs graficzny (GUI)
* **Pillow (PIL)** – przetwarzanie, skalowanie i cache'owanie zrzutów ekranu

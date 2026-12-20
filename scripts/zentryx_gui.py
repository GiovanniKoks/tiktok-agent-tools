from __future__ import annotations

import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "scripts" / "run_zentryx.py"
CONFIG = ROOT / "config.yaml"
EXAMPLE = ROOT / "config.example.yaml"

# Native Tk/ttk only: the refreshed interface adds no runtime dependencies.
COLORS = {
    "bg": "#0B1020",
    "sidebar": "#0E1629",
    "surface": "#121D33",
    "surface_alt": "#17243D",
    "border": "#263653",
    "text": "#F2F6FF",
    "muted": "#9AAAC4",
    "accent": "#8B7CFF",
    "accent_hover": "#A397FF",
    "cyan": "#48D8D0",
    "success": "#55D6A3",
    "danger": "#FF7185",
}


class ZentryxApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("ZENTRYX AI — Studio")
        root.geometry("1120x790")
        root.minsize(940, 700)
        root.configure(bg=COLORS["bg"])
        self._configure_style()

        self.events: queue.Queue = queue.Queue()
        self.process: subprocess.Popen | None = None
        self.worker: threading.Thread | None = None
        self.video = tk.StringVar()
        model_default = ROOT / "models" / "face_detection_yunet_2023mar.onnx"
        self.face_model = tk.StringVar(value=str(model_default) if model_default.is_file() else "")
        self.output = tk.StringVar(value=str(ROOT / "output"))
        self.language = tk.StringVar(value="auto")
        self.count = tk.StringVar(value="15")
        self.minimum = tk.StringVar(value="20")
        self.maximum = tk.StringVar(value="60")
        self.overwrite = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Gotowy do pracy")
        self.status_detail = tk.StringVar(value="Wybierz materiał źródłowy, aby rozpocząć.")

        self._build()
        root.after(120, self._poll)
        root.protocol("WM_DELETE_WINDOW", self._close)

    def _configure_style(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", font=("Segoe UI", 10), background=COLORS["bg"], foreground=COLORS["text"])
        style.configure("TFrame", background=COLORS["bg"])
        style.configure("Sidebar.TFrame", background=COLORS["sidebar"])
        style.configure("Card.TFrame", background=COLORS["surface"])
        style.configure("CardAlt.TFrame", background=COLORS["surface_alt"])
        style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"])
        style.configure("Muted.TLabel", background=COLORS["bg"], foreground=COLORS["muted"])
        style.configure("Card.TLabel", background=COLORS["surface"], foreground=COLORS["text"])
        style.configure("CardMuted.TLabel", background=COLORS["surface"], foreground=COLORS["muted"])
        style.configure("Eyebrow.TLabel", background=COLORS["bg"], foreground=COLORS["cyan"],
                        font=("Segoe UI Semibold", 8))
        style.configure("CardEyebrow.TLabel", background=COLORS["surface"], foreground=COLORS["cyan"],
                        font=("Segoe UI Semibold", 8))
        style.configure("Title.TLabel", background=COLORS["bg"], foreground=COLORS["text"],
                        font=("Segoe UI Semibold", 25))
        style.configure("Section.TLabel", background=COLORS["surface"], foreground=COLORS["text"],
                        font=("Segoe UI Semibold", 11))
        style.configure("TEntry", fieldbackground=COLORS["surface_alt"], foreground=COLORS["text"],
                        insertcolor=COLORS["text"], bordercolor=COLORS["border"], lightcolor=COLORS["border"],
                        darkcolor=COLORS["border"], padding=9)
        style.map("TEntry", bordercolor=[("focus", COLORS["accent"])])
        style.configure("TCombobox", fieldbackground=COLORS["surface_alt"], background=COLORS["surface_alt"],
                        foreground=COLORS["text"], arrowcolor=COLORS["muted"], bordercolor=COLORS["border"],
                        padding=8)
        style.map("TCombobox", fieldbackground=[("readonly", COLORS["surface_alt"])],
                  foreground=[("readonly", COLORS["text"])])
        style.configure("Accent.TButton", background=COLORS["accent"], foreground="#FFFFFF",
                        borderwidth=0, padding=(17, 11), font=("Segoe UI Semibold", 10))
        style.map("Accent.TButton", background=[("active", COLORS["accent_hover"]), ("disabled", "#45415F")])
        style.configure("Secondary.TButton", background=COLORS["surface_alt"], foreground=COLORS["text"],
                        bordercolor=COLORS["border"], padding=(13, 9), borderwidth=1)
        style.map("Secondary.TButton", background=[("active", "#223250")])
        style.configure("Stop.TButton", background="#3A2030", foreground="#FFB2BE",
                        borderwidth=0, padding=(13, 9))
        style.configure("TCheckbutton", background=COLORS["surface"], foreground=COLORS["muted"],
                        focuscolor=COLORS["surface"])
        style.map("TCheckbutton", background=[("active", COLORS["surface"])])
        style.configure("Horizontal.TProgressbar", troughcolor=COLORS["surface_alt"],
                        background=COLORS["cyan"], bordercolor=COLORS["surface_alt"], thickness=7)

    def _build(self):
        shell = ttk.Frame(self.root)
        shell.pack(fill="both", expand=True)

        sidebar = ttk.Frame(shell, style="Sidebar.TFrame", padding=(22, 24))
        sidebar.pack(side="left", fill="y")
        sidebar.configure(width=220)
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=COLORS["sidebar"])
        brand.pack(fill="x", pady=(2, 34))
        tk.Label(brand, text="Z", bg=COLORS["accent"], fg="white",
                 font=("Segoe UI Semibold", 17), width=2, height=1).pack(side="left")
        wordmark = tk.Frame(brand, bg=COLORS["sidebar"])
        wordmark.pack(side="left", padx=10)
        tk.Label(wordmark, text="ZENTRYX", bg=COLORS["sidebar"], fg=COLORS["text"],
                 font=("Segoe UI Semibold", 14)).pack(anchor="w")
        tk.Label(wordmark, text="AI VIDEO STUDIO", bg=COLORS["sidebar"], fg=COLORS["muted"],
                 font=("Segoe UI", 7)).pack(anchor="w")

        tk.Label(sidebar, text="WORKSPACE", bg=COLORS["sidebar"], fg=COLORS["muted"],
                 font=("Segoe UI Semibold", 8)).pack(anchor="w", pady=(0, 12))
        self._sidebar_step(sidebar, "01", "Import materiału", "Plik źródłowy", active=True)
        self._sidebar_step(sidebar, "02", "AI Clip Finder", "Wybór najlepszych momentów")
        self._sidebar_step(sidebar, "03", "Smart framing", "Kadr pionowy 9:16")
        self._sidebar_step(sidebar, "04", "Render & QA", "Eksport i kontrola")

        spacer = tk.Frame(sidebar, bg=COLORS["sidebar"])
        spacer.pack(fill="both", expand=True)
        tk.Frame(sidebar, bg=COLORS["border"], height=1).pack(fill="x", pady=(14, 14))
        tk.Label(sidebar, text="LOCAL PROCESSING", bg=COLORS["sidebar"], fg=COLORS["success"],
                 font=("Segoe UI Semibold", 8)).pack(anchor="w")
        tk.Label(sidebar, text="Twoje pliki pozostają na komputerze.", bg=COLORS["sidebar"],
                 fg=COLORS["muted"], font=("Segoe UI", 8), wraplength=170,
                 justify="left").pack(anchor="w", pady=(6, 0))

        main = ttk.Frame(shell, padding=(30, 25, 30, 22))
        main.pack(side="left", fill="both", expand=True)

        header = ttk.Frame(main)
        header.pack(fill="x", pady=(0, 22))
        heading = ttk.Frame(header)
        heading.pack(side="left", fill="x", expand=True)
        ttk.Label(heading, text="VIDEO WORKSPACE  /  DASHBOARD", style="Eyebrow.TLabel").pack(anchor="w")
        ttk.Label(heading, text="Stwórz coś, co zatrzyma uwagę.", style="Title.TLabel").pack(anchor="w", pady=(5, 3))
        ttk.Label(heading, text="Zamień długi materiał w krótkie klipy gotowe do publikacji.",
                  style="Muted.TLabel").pack(anchor="w")
        self.status_pill = tk.Label(header, text="● GOTOWY", bg="#173B37", fg=COLORS["success"],
                                    padx=12, pady=8, font=("Segoe UI Semibold", 8))
        self.status_pill.pack(side="right", anchor="ne", padx=(12, 0), pady=8)

        source_card = self._card(main)
        source_card.pack(fill="x", pady=(0, 14))
        self._card_heading(source_card, "01  /  MATERIAŁ ŹRÓDŁOWY", "Wybierz film i miejsce zapisu.")
        self._path_row(source_card, "PLIK WIDEO", self.video, self._choose_video,
                       "Wybierz plik MP4, MOV lub MKV")
        self._path_row(source_card, "FOLDER WYNIKOWY", self.output, self._choose_output,
                       "Gdzie zapisać gotowe klipy")

        settings_card = self._card(main)
        settings_card.pack(fill="x", pady=(0, 14))
        self._card_heading(settings_card, "02  /  USTAWIENIA", "Dopasuj wynik do swojego formatu.")
        settings_grid = ttk.Frame(settings_card, style="Card.TFrame")
        settings_grid.pack(fill="x", padx=18, pady=(0, 12))
        fields = [
            ("LICZBA KLIPÓW", self.count, 8),
            ("MIN. DŁUGOŚĆ (S)", self.minimum, 8),
            ("MAX. DŁUGOŚĆ (S)", self.maximum, 8),
        ]
        for column, (label, variable, width) in enumerate(fields):
            cell = ttk.Frame(settings_grid, style="Card.TFrame")
            cell.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 12, 0))
            settings_grid.columnconfigure(column, weight=1)
            ttk.Label(cell, text=label, style="CardEyebrow.TLabel").pack(anchor="w", pady=(0, 7))
            ttk.Entry(cell, textvariable=variable, width=width).pack(fill="x")
        language_cell = ttk.Frame(settings_grid, style="Card.TFrame")
        language_cell.grid(row=0, column=3, sticky="ew", padx=(12, 0))
        settings_grid.columnconfigure(3, weight=1)
        ttk.Label(language_cell, text="JĘZYK", style="CardEyebrow.TLabel").pack(anchor="w", pady=(0, 7))
        ttk.Combobox(language_cell, textvariable=self.language,
                     values=("auto", "pl", "en", "es", "de", "fr"),
                     width=8, state="readonly").pack(fill="x")
        ttk.Checkbutton(settings_card, text="Zezwól na nadpisanie istniejących plików",
                        variable=self.overwrite).pack(anchor="w", padx=18, pady=(0, 15))

        smart_card = self._card(main)
        smart_card.pack(fill="x", pady=(0, 14))
        self._card_heading(smart_card, "03  /  INTELIGENTNE KADROWANIE",
                           "Opcjonalne śledzenie twarzy działa lokalnie na CPU.")
        self._path_row(smart_card, "MODEL YUNET", self.face_model, self._choose_face_model,
                       "Opcjonalny model ONNX — bez niego użyjemy kadru centralnego")

        run_row = ttk.Frame(main)
        run_row.pack(fill="x", pady=(2, 12))
        self.start_button = ttk.Button(run_row, text="URUCHOM ANALIZĘ  →",
                                       style="Accent.TButton", command=self._start)
        self.start_button.pack(side="left")
        self.stop_button = ttk.Button(run_row, text="ZATRZYMAJ",
                                      style="Stop.TButton", command=self._stop, state="disabled")
        self.stop_button.pack(side="left", padx=9)
        ttk.Button(run_row, text="OTWÓRZ WYNIKI", style="Secondary.TButton",
                   command=self._open_output).pack(side="right")

        status_area = ttk.Frame(main)
        status_area.pack(fill="x", pady=(0, 8))
        ttk.Label(status_area, textvariable=self.status, font=("Segoe UI Semibold", 9)).pack(anchor="w")
        ttk.Label(status_area, textvariable=self.status_detail, style="Muted.TLabel").pack(anchor="w", pady=(2, 0))
        self.progress = ttk.Progressbar(main, mode="indeterminate")
        self.progress.pack(fill="x", pady=(0, 13))

        log_card = self._card(main)
        log_card.pack(fill="both", expand=True)
        log_header = ttk.Frame(log_card, style="Card.TFrame")
        log_header.pack(fill="x", padx=18, pady=(13, 7))
        ttk.Label(log_header, text="LIVE CONSOLE", style="CardEyebrow.TLabel").pack(side="left")
        ttk.Label(log_header, text="OUTPUT LOG", style="CardMuted.TLabel").pack(side="right")
        self.log = tk.Text(log_card, height=8, wrap="word", state="disabled",
                           bg="#0A1222", fg="#B9C9E3", insertbackground=COLORS["text"],
                           relief="flat", borderwidth=0, padx=14, pady=12,
                           font=("Cascadia Mono", 9), selectbackground="#394A70")
        self.log.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._append("ZENTRYX Studio gotowy. Wybierz materiał źródłowy, aby rozpocząć.\n")

    def _sidebar_step(self, parent, number, title, subtitle, active=False):
        frame = tk.Frame(parent, bg=COLORS["sidebar"])
        frame.pack(fill="x", pady=7)
        chip_bg = "#302B58" if active else "#1B2941"
        chip_fg = COLORS["accent_hover"] if active else COLORS["muted"]
        tk.Label(frame, text=number, bg=chip_bg, fg=chip_fg, width=3, pady=5,
                 font=("Segoe UI Semibold", 8)).pack(side="left", anchor="n")
        labels = tk.Frame(frame, bg=COLORS["sidebar"])
        labels.pack(side="left", padx=10, fill="x", expand=True)
        tk.Label(labels, text=title, bg=COLORS["sidebar"],
                 fg=COLORS["text"] if active else "#C0CBE0",
                 font=("Segoe UI Semibold", 9)).pack(anchor="w")
        tk.Label(labels, text=subtitle, bg=COLORS["sidebar"], fg=COLORS["muted"],
                 font=("Segoe UI", 7), wraplength=145, justify="left").pack(anchor="w", pady=(2, 0))

    def _card(self, parent):
        return ttk.Frame(parent, style="Card.TFrame", padding=0)

    def _card_heading(self, parent, eyebrow, subtitle):
        head = ttk.Frame(parent, style="Card.TFrame")
        head.pack(fill="x", padx=18, pady=(14, 12))
        ttk.Label(head, text=eyebrow, style="CardEyebrow.TLabel").pack(anchor="w")
        ttk.Label(head, text=subtitle, style="CardMuted.TLabel").pack(anchor="w", pady=(4, 0))

    def _path_row(self, parent, label, variable, callback, placeholder):
        row = ttk.Frame(parent, style="Card.TFrame")
        row.pack(fill="x", padx=18, pady=(0, 11))
        ttk.Label(row, text=label, style="CardEyebrow.TLabel", width=16).pack(side="left")
        ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True, padx=(4, 9))
        ttk.Button(row, text="PRZEGLĄDAJ", style="Secondary.TButton",
                   command=callback).pack(side="right")
        ttk.Label(parent, text=placeholder, style="CardMuted.TLabel").pack(
            anchor="w", padx=18, pady=( -5, 10)
        )

    def _append(self, value: str):
        self.log.configure(state="normal")
        self.log.insert("end", value)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _choose_video(self):
        path = filedialog.askopenfilename(
            filetypes=[("Pliki wideo", "*.mp4 *.mov *.mkv *.avi"), ("Wszystkie pliki", "*.*")]
        )
        if path:
            self.video.set(path)
            self.status.set("Materiał wybrany")
            self.status_detail.set(Path(path).name)

    def _choose_output(self):
        path = filedialog.askdirectory()
        if path:
            self.output.set(path)

    def _choose_face_model(self):
        path = filedialog.askopenfilename(
            filetypes=[("Model YuNet ONNX", "*.onnx"), ("Wszystkie pliki", "*.*")]
        )
        if path:
            self.face_model.set(path)

    def _set_running(self, running: bool):
        self.start_button.configure(state="disabled" if running else "normal")
        self.stop_button.configure(state="normal" if running else "disabled")
        if running:
            self.status_pill.configure(text="● PRACUJE", bg="#3B3020", fg="#FFD18A")
        else:
            self.status_pill.configure(text="● GOTOWY", bg="#173B37", fg=COLORS["success"])

    def _start(self):
        source = Path(self.video.get().strip()).expanduser()
        if not source.is_file():
            messagebox.showerror("Brak filmu", "Wybierz istniejący plik wideo.")
            return
        try:
            count, low, high = int(self.count.get()), float(self.minimum.get()), float(self.maximum.get())
        except ValueError:
            messagebox.showerror("Błędne ustawienia", "Liczba klipów i długości muszą być liczbami.")
            return
        if not 1 <= count <= 100 or low <= 0 or high < low:
            messagebox.showerror("Błędne ustawienia", "Ustaw 1–100 klipów i poprawny zakres długości.")
            return
        if self.worker and self.worker.is_alive():
            return
        if not CONFIG.exists():
            if not EXAMPLE.exists():
                messagebox.showerror("Brak konfiguracji", "Nie znaleziono config.example.yaml.")
                return
            shutil.copy2(EXAMPLE, CONFIG)
            self._append("Utworzono config.yaml z konfiguracji przykładowej.\n")
        cmd = [
            sys.executable, str(PIPELINE), "--config", str(CONFIG), "--input", str(source),
            "--output-dir", self.output.get(), "--work-dir", str(ROOT / "work"),
            "--top-k", str(count), "--min-seconds", str(low), "--max-seconds", str(high),
        ]
        if self.language.get() != "auto":
            cmd += ["--language", self.language.get()]
        if self.face_model.get().strip():
            cmd += ["--face-model", self.face_model.get().strip()]
        if self.overwrite.get():
            cmd.append("--overwrite")
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
        self._append("\n" + "─" * 58 + "\n")
        self._append(f"Źródło: {source}\nUstawienia: {count} klipów · {low:g}–{high:g} s · {self.language.get()}\n")
        self._append("Pipeline: transkrypcja → wybór fragmentów → render → kontrola jakości.\n")
        if self.face_model.get().strip():
            self._append("Kadrowanie: śledzenie twarzy (YuNet + optical flow).\n")
        else:
            self._append("Kadrowanie: centralne (opcjonalny model YuNet nie został wskazany).\n")
        self.status.set("Analizuję materiał…")
        self.status_detail.set("Transkrypcja może potrwać kilka minut lub dłużej.")
        self._set_running(True)
        self.progress.start(12)
        self.worker = threading.Thread(target=self._run, args=(cmd, env), daemon=True)
        self.worker.start()

    def _run(self, cmd, env):
        try:
            self.process = subprocess.Popen(
                cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
            )
            for line in self.process.stdout:
                self.events.put(("line", line))
            self.events.put(("done", self.process.wait()))
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def _poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "line":
                    self._append(value)
                elif kind == "done":
                    self._finish(value)
                else:
                    self._append("BŁĄD: " + value + "\n")
                    self._finish(1)
        except queue.Empty:
            pass
        self.root.after(120, self._poll)

    def _finish(self, code):
        self.progress.stop()
        self._set_running(False)
        if code == 0:
            self.status.set("Gotowe — pipeline zakończył się poprawnie.")
            self.status_detail.set("Pliki wynikowe są dostępne w wybranym folderze.")
            self._append("\nZakończono pomyślnie.\n")
        elif code == 130:
            self.status.set("Proces zatrzymany.")
            self.status_detail.set("Możesz zmienić ustawienia i uruchomić go ponownie.")
            self._append("\nProces zatrzymany.\n")
        else:
            self.status.set(f"Pipeline zakończył się błędem (kod {code}).")
            self.status_detail.set("Sprawdź dziennik pracy, aby znaleźć szczegóły.")
            self._append(f"Pipeline zakończony kodem {code}. Sprawdź log powyżej.\n")
        self.process = None

    def _stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.status.set("Zatrzymywanie…")
            self.status_detail.set("Czekam na bezpieczne zakończenie procesu.")

    def _open_output(self):
        folder = Path(self.output.get()).expanduser()
        folder.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(folder)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(folder)])
        else:
            subprocess.Popen(["xdg-open", str(folder)])

    def _close(self):
        if self.process and self.process.poll() is None:
            if not messagebox.askyesno("Zamknąć ZENTRYX?", "Proces nadal działa. Zatrzymać go?"):
                return
            self.process.terminate()
        self.root.destroy()


def main():
    root = tk.Tk()
    ZentryxApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

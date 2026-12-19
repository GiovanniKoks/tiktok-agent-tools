from __future__ import annotations
import os, queue, shutil, subprocess, sys, threading, tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "scripts" / "run_zentryx.py"
CONFIG = ROOT / "config.yaml"
EXAMPLE = ROOT / "config.example.yaml"

class ZentryxApp:
    def __init__(self, root):
        self.root = root
        root.title("ZENTRYX AI")
        root.geometry("820x640")
        root.minsize(720, 560)
        self.events = queue.Queue()
        self.process = None
        self.worker = None
        self.video = tk.StringVar()
        model_default = ROOT / "models" / "face_detection_yunet_2023mar.onnx"
        self.face_model = tk.StringVar(value=str(model_default) if model_default.is_file() else "")
        self.output = tk.StringVar(value=str(ROOT / "output"))
        self.language = tk.StringVar(value="auto")
        self.count = tk.StringVar(value="15")
        self.minimum = tk.StringVar(value="20")
        self.maximum = tk.StringVar(value="60")
        self.overwrite = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Gotowy — wybierz film.")
        self._build()
        root.after(120, self._poll)
        root.protocol("WM_DELETE_WINDOW", self._close)

    def _build(self):
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="ZENTRYX AI", font=("Segoe UI", 22, "bold")).pack(anchor="w")
        ttk.Label(outer, text="Jeden długi film → gotowe klipy 9:16 z napisami").pack(anchor="w", pady=(0, 16))
        self._path_row(outer, "Plik wideo", self.video, self._choose_video)
        self._path_row(outer, "Folder wynikowy", self.output, self._choose_output)
        self._path_row(outer, "Model twarzy (opcjonalnie)", self.face_model, self._choose_face_model)
        settings = ttk.LabelFrame(outer, text="Ustawienia klipów", padding=10)
        settings.pack(fill="x", pady=12)
        row = ttk.Frame(settings); row.pack(fill="x")
        for label, var, width in [("Liczba klipów", self.count, 7), ("Min. sekundy", self.minimum, 7), ("Max. sekundy", self.maximum, 7)]:
            ttk.Label(row, text=label).pack(side="left", padx=(0, 4))
            ttk.Entry(row, textvariable=var, width=width).pack(side="left", padx=(0, 10))
        ttk.Label(row, text="Język").pack(side="left", padx=(2, 4))
        ttk.Combobox(row, textvariable=self.language, values=("auto","pl","en","es","de","fr"), width=7, state="readonly").pack(side="left")
        ttk.Checkbutton(settings, text="Nadpisz istniejące pliki", variable=self.overwrite).pack(anchor="w", pady=(10,0))
        actions = ttk.Frame(outer); actions.pack(fill="x", pady=(2,10))
        self.start_button = ttk.Button(actions, text="▶  ANALIZUJ I TWÓRZ KLIPY", command=self._start)
        self.start_button.pack(side="left")
        self.stop_button = ttk.Button(actions, text="Zatrzymaj", command=self._stop, state="disabled")
        self.stop_button.pack(side="left", padx=8)
        ttk.Button(actions, text="Otwórz wyniki", command=self._open_output).pack(side="right")
        self.progress = ttk.Progressbar(outer, mode="indeterminate"); self.progress.pack(fill="x", pady=(0,8))
        ttk.Label(outer, textvariable=self.status).pack(anchor="w", pady=(0,6))
        ttk.Label(outer, text="Dziennik pracy", font=("Segoe UI",10,"bold")).pack(anchor="w")
        self.log = tk.Text(outer, height=18, wrap="word", state="disabled", font=("Consolas",9))
        self.log.pack(fill="both", expand=True, pady=(4,0))
        self._append("Wybierz plik MP4/MOV/MKV i kliknij przycisk analizy.\\n")

    def _path_row(self, parent, label, variable, callback):
        row = ttk.Frame(parent); row.pack(fill="x", pady=4)
        ttk.Label(row, text=label, width=15).pack(side="left")
        ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(row, text="Wybierz…", command=callback).pack(side="left")

    def _append(self, value):
        self.log.configure(state="normal"); self.log.insert("end", value); self.log.see("end"); self.log.configure(state="disabled")

    def _choose_video(self):
        path = filedialog.askopenfilename(filetypes=[("Pliki wideo","*.mp4 *.mov *.mkv *.avi"),("Wszystkie","*.*")])
        if path: self.video.set(path)

    def _choose_output(self):
        path = filedialog.askdirectory()
        if path: self.output.set(path)

    def _choose_face_model(self):
        path = filedialog.askopenfilename(filetypes=[("Model YuNet ONNX", "*.onnx"), ("Wszystkie pliki", "*.*")])
        if path: self.face_model.set(path)

    def _start(self):
        source = Path(self.video.get().strip()).expanduser()
        if not source.is_file():
            messagebox.showerror("Brak filmu","Wybierz istniejący plik wideo."); return
        try:
            count, low, high = int(self.count.get()), float(self.minimum.get()), float(self.maximum.get())
        except ValueError:
            messagebox.showerror("Błędne ustawienia","Liczba klipów i długości muszą być liczbami."); return
        if not 1 <= count <= 100 or low <= 0 or high < low:
            messagebox.showerror("Błędne ustawienia","Ustaw 1–100 klipów i poprawny zakres długości."); return
        if self.worker and self.worker.is_alive(): return
        if not CONFIG.exists():
            if not EXAMPLE.exists():
                messagebox.showerror("Brak konfiguracji","Nie znaleziono config.example.yaml."); return
            shutil.copy2(EXAMPLE, CONFIG)
            self._append("Utworzono config.yaml z konfiguracji przykładowej.\\n")
        cmd = [sys.executable,str(PIPELINE),"--config",str(CONFIG),"--input",str(source),
               "--output-dir",self.output.get(),"--work-dir",str(ROOT/"work"),
               "--top-k",str(count),"--min-seconds",str(low),"--max-seconds",str(high)]
        if self.language.get() != "auto": cmd += ["--language",self.language.get()]
        if self.face_model.get().strip(): cmd += ["--face-model",self.face_model.get().strip()]
        if self.overwrite.get(): cmd.append("--overwrite")
        env = os.environ.copy(); env["PYTHONPATH"] = str(ROOT/"src") + os.pathsep + env.get("PYTHONPATH","")
        self._append("\\n" + "="*60 + "\\n")
        self._append(f"Film: {source}\\nUstawienia: {count} klipów, {low:g}–{high:g} s, język {self.language.get()}\\n")
        self._append("Start: transkrypcja → wybór fragmentów → render → kontrola jakości.\\n")
        if self.face_model.get().strip(): self._append("Kadrowanie: śledzenie twarzy (YuNet + optical flow).\\n")
        else: self._append("Kadrowanie: centralne (dodaj model YuNet ONNX, aby włączyć śledzenie twarzy).\\n")
        self.status.set("Pracuję — transkrypcja może potrwać kilka minut lub dłużej.")
        self.start_button.configure(state="disabled"); self.stop_button.configure(state="normal"); self.progress.start(12)
        self.worker = threading.Thread(target=self._run, args=(cmd,env), daemon=True); self.worker.start()

    def _run(self, cmd, env):
        try:
            self.process = subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                            text=True,encoding="utf-8",errors="replace",bufsize=1)
            for line in self.process.stdout: self.events.put(("line",line))
            self.events.put(("done",self.process.wait()))
        except Exception as exc: self.events.put(("error",str(exc)))

    def _poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "line": self._append(value)
                elif kind == "done": self._finish(value)
                else: self._append("BŁĄD: " + value + "\\n"); self._finish(1)
        except queue.Empty: pass
        self.root.after(120,self._poll)

    def _finish(self, code):
        self.progress.stop(); self.start_button.configure(state="normal"); self.stop_button.configure(state="disabled")
        if code == 0:
            self.status.set("Gotowe — pipeline zakończył się poprawnie.")
            self._append("\\nZakończono pomyślnie.\\n")
        elif code == 130:
            self.status.set("Proces zatrzymany."); self._append("\\nProces zatrzymany.\\n")
        else:
            self.status.set(f"Pipeline zakończył się błędem (kod {code}).")
            self._append(f"Pipeline zakończony kodem {code}. Sprawdź log powyżej.\\n")
        self.process = None

    def _stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate(); self.status.set("Zatrzymywanie…")

    def _open_output(self):
        folder = Path(self.output.get()).expanduser(); folder.mkdir(parents=True,exist_ok=True)
        if os.name == "nt": os.startfile(folder)
        elif sys.platform == "darwin": subprocess.Popen(["open",str(folder)])
        else: subprocess.Popen(["xdg-open",str(folder)])

    def _close(self):
        if self.process and self.process.poll() is None:
            if not messagebox.askyesno("Zamknąć ZENTRYX?","Proces nadal działa. Zatrzymać go?"): return
            self.process.terminate()
        self.root.destroy()

def main():
    root = tk.Tk(); ZentryxApp(root); root.mainloop()

if __name__ == "__main__": main()

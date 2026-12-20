from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QProcess, QPropertyAnimation, Qt
from PySide6.QtGui import QColor, QFont, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QGraphicsOpacityEffect,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QProgressBar, QVBoxLayout, QWidget, QTextEdit, QGridLayout,
    QScrollArea, QGraphicsDropShadowEffect,
)

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "scripts" / "run_zentryx.py"
CONFIG = ROOT / "config.yaml"
EXAMPLE = ROOT / "config.example.yaml"

COLORS = {
    "bg": "#0B1020", "sidebar": "#0E1629", "surface": "#141F35",
    "surface_alt": "#1B2943", "border": "#293956", "text": "#F2F6FF",
    "muted": "#9AAAC4", "accent": "#8B7CFF", "accent_hover": "#A397FF",
    "cyan": "#48D8D0", "success": "#55D6A3", "danger": "#FF7185",
}


class AnimatedButton(QPushButton):
    """Small opacity pulse on hover plus a clear pressed state."""
    def __init__(self, text: str, variant: str = "secondary", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName(f"{variant}Button")
        effect = QGraphicsOpacityEffect(self)
        effect.setOpacity(1.0)
        self.setGraphicsEffect(effect)
        self._hover_animation = QPropertyAnimation(effect, b"opacity", self)
        self._hover_animation.setDuration(180)
        self._hover_animation.setEasingCurve(QEasingCurve.OutCubic)

    def enterEvent(self, event):
        self._hover_animation.stop()
        self._hover_animation.setStartValue(self.graphicsEffect().opacity())
        self._hover_animation.setEndValue(0.94)
        self._hover_animation.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover_animation.stop()
        self._hover_animation.setStartValue(self.graphicsEffect().opacity())
        self._hover_animation.setEndValue(1.0)
        self._hover_animation.start()
        super().leaveEvent(event)


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setFrameShape(QFrame.NoFrame)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(26)
        shadow.setOffset(0, 5)
        shadow.setColor(QColor(0, 0, 0, 72))
        self.setGraphicsEffect(shadow)


class ZentryxWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ZENTRYX AI — Creative Studio")
        self.resize(1240, 850)
        self.setMinimumSize(980, 720)
        self.process = QProcess(self)
        self._was_stopped = False
        self.process.setWorkingDirectory(str(ROOT))
        self.process.readyReadStandardOutput.connect(self._read_output)
        self.process.readyReadStandardError.connect(self._read_error)
        self.process.finished.connect(self._process_finished)
        self.process.errorOccurred.connect(self._process_error)
        self._build_ui()
        self._set_running(False)

    def _build_ui(self):
        central = QWidget()
        central.setObjectName("appRoot")
        self.setCentralWidget(central)
        shell = QHBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(238)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(22, 28, 22, 22)
        side.setSpacing(0)

        brand_row = QHBoxLayout()
        logo = QLabel("Z")
        logo.setObjectName("logo")
        logo.setAlignment(Qt.AlignCenter)
        logo.setFixedSize(42, 42)
        brand_text = QVBoxLayout()
        brand = QLabel("ZENTRYX")
        brand.setObjectName("brand")
        subbrand = QLabel("AI VIDEO STUDIO")
        subbrand.setObjectName("microLabel")
        brand_text.addWidget(brand)
        brand_text.addWidget(subbrand)
        brand_row.addWidget(logo)
        brand_row.addSpacing(10)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        side.addLayout(brand_row)
        side.addSpacing(44)

        nav_title = QLabel("WORKSPACE")
        nav_title.setObjectName("microLabel")
        side.addWidget(nav_title)
        side.addSpacing(13)
        for number, title, detail, active in [
            ("01", "Import material", "Video source", True),
            ("02", "AI Clip Finder", "Find standout moments", False),
            ("03", "Smart framing", "Vertical 9:16 crop", False),
            ("04", "Render & QA", "Export and quality check", False),
        ]:
            side.addWidget(self._nav_item(number, title, detail, active))
            side.addSpacing(9)
        side.addStretch()
        separator = QFrame()
        separator.setObjectName("separator")
        separator.setFixedHeight(1)
        side.addWidget(separator)
        side.addSpacing(14)
        local = QLabel("●  LOCAL PROCESSING")
        local.setObjectName("localStatus")
        side.addWidget(local)
        note = QLabel("Twoje pliki pozostają na komputerze.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        side.addWidget(note)

        content = QWidget()
        content.setObjectName("content")
        main = QVBoxLayout(content)
        main.setContentsMargins(38, 30, 38, 32)
        main.setSpacing(19)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        eyebrow = QLabel("VIDEO WORKSPACE  /  DASHBOARD")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("Stwórz coś, co zatrzyma uwagę.")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Zamień długi materiał w krótkie klipy gotowe do publikacji.")
        subtitle.setObjectName("muted")
        titles.addWidget(eyebrow)
        titles.addSpacing(5)
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch()
        self.status_pill = QLabel("●  GOTOWY")
        self.status_pill.setObjectName("statusReady")
        self.status_pill.setAlignment(Qt.AlignCenter)
        self.status_pill.setFixedHeight(34)
        self.status_opacity = QGraphicsOpacityEffect(self.status_pill)
        self.status_pill.setGraphicsEffect(self.status_opacity)
        self.status_pulse = QPropertyAnimation(self.status_opacity, b"opacity", self)
        self.status_pulse.setDuration(1250)
        self.status_pulse.setStartValue(0.78)
        self.status_pulse.setEndValue(1.0)
        self.status_pulse.setEasingCurve(QEasingCurve.InOutSine)
        self.status_pulse.setLoopCount(-1)
        header.addWidget(self.status_pill, 0, Qt.AlignTop)
        main.addLayout(header)

        source = Card()
        source_layout = QVBoxLayout(source)
        source_layout.setContentsMargins(20, 17, 20, 17)
        source_layout.setSpacing(10)
        source_layout.addWidget(self._section_heading("01  /  MATERIAŁ ŹRÓDŁOWY", "Wybierz film i miejsce zapisu."))
        self.video_input = self._path_field(source_layout, "PLIK WIDEO", "Wybierz plik MP4, MOV lub MKV", self._choose_video)
        self.output_input = self._path_field(source_layout, "FOLDER WYNIKOWY", "Gdzie zapisać gotowe klipy", self._choose_output)
        main.addWidget(source)

        settings = Card()
        settings_layout = QVBoxLayout(settings)
        settings_layout.setContentsMargins(20, 17, 20, 17)
        settings_layout.setSpacing(12)
        settings_layout.addWidget(self._section_heading("02  /  USTAWIENIA KLIPÓW", "Dopasuj wynik do swojego formatu."))
        fields = QGridLayout()
        fields.setHorizontalSpacing(12)
        fields.setVerticalSpacing(6)
        self.count_input = self._number_field("LICZBA KLIPÓW", "15")
        self.minimum_input = self._number_field("MIN. DŁUGOŚĆ (S)", "20")
        self.maximum_input = self._number_field("MAX. DŁUGOŚĆ (S)", "60")
        self.language_input = QComboBox()
        self.language_input.addItems(["auto", "pl", "en", "es", "de", "fr"])
        for col, widget in enumerate((self.count_input, self.minimum_input, self.maximum_input, self.language_input)):
            cell = QVBoxLayout()
            label = QLabel(["LICZBA KLIPÓW", "MIN. DŁUGOŚĆ (S)", "MAX. DŁUGOŚĆ (S)", "JĘZYK"][col])
            label.setObjectName("fieldLabel")
            cell.addWidget(label)
            cell.addWidget(widget)
            fields.addLayout(cell, 0, col)
            fields.setColumnStretch(col, 1)
        settings_layout.addLayout(fields)
        self.overwrite_check = QCheckBox("Zezwól na nadpisanie istniejących plików")
        settings_layout.addWidget(self.overwrite_check)
        main.addWidget(settings)

        smart = Card()
        smart_layout = QVBoxLayout(smart)
        smart_layout.setContentsMargins(20, 17, 20, 17)
        smart_layout.setSpacing(10)
        smart_layout.addWidget(self._section_heading("03  /  INTELIGENTNE KADROWANIE", "Opcjonalne śledzenie twarzy przez YuNet."))
        self.model_input = self._path_field(smart_layout, "MODEL YUNET", "Opcjonalny model ONNX — bez niego użyjemy kadru centralnego", self._choose_model)
        default_model = ROOT / "models" / "face_detection_yunet_2023mar.onnx"
        if default_model.is_file():
            self.model_input.setText(str(default_model))
        main.addWidget(smart)

        actions = QHBoxLayout()
        self.start_button = AnimatedButton("URUCHOM ANALIZĘ  →", "primary")
        self.start_button.clicked.connect(self._start)
        self.stop_button = AnimatedButton("ZATRZYMAJ", "danger")
        self.stop_button.clicked.connect(self._stop)
        self.open_button = AnimatedButton("OTWÓRZ WYNIKI", "secondary")
        self.open_button.clicked.connect(self._open_output)
        actions.addWidget(self.start_button)
        actions.addWidget(self.stop_button)
        actions.addStretch()
        actions.addWidget(self.open_button)
        main.addLayout(actions)

        progress_card = Card()
        progress_layout = QVBoxLayout(progress_card)
        progress_layout.setContentsMargins(18, 12, 18, 12)
        self.status_text = QLabel("Gotowy do pracy")
        self.status_text.setObjectName("statusText")
        self.status_detail = QLabel("Wybierz materiał źródłowy, aby rozpocząć.")
        self.status_detail.setObjectName("muted")
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(7)
        progress_layout.addWidget(self.status_text)
        progress_layout.addWidget(self.status_detail)
        progress_layout.addWidget(self.progress)
        main.addWidget(progress_card)

        console = Card()
        console_layout = QVBoxLayout(console)
        console_layout.setContentsMargins(18, 13, 18, 13)
        console_header = QHBoxLayout()
        console_title = QLabel("LIVE CONSOLE")
        console_title.setObjectName("eyebrow")
        console_meta = QLabel("OUTPUT LOG")
        console_meta.setObjectName("microLabel")
        console_header.addWidget(console_title)
        console_header.addStretch()
        console_header.addWidget(console_meta)
        console_layout.addLayout(console_header)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setObjectName("console")
        self.log.setPlaceholderText("Log działania ZENTRYX pojawi się tutaj…")
        console_layout.addWidget(self.log, 1)
        main.addWidget(console, 1)

        scroll = QScrollArea()
        scroll.setObjectName("contentScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        shell.addWidget(sidebar)
        shell.addWidget(scroll, 1)
        self.log.append("ZENTRYX Studio gotowy. Wybierz materiał źródłowy, aby rozpocząć.")

    def _nav_item(self, number, title, detail, active):
        item = QFrame()
        item.setObjectName("navActive" if active else "navItem")
        row = QHBoxLayout(item)
        row.setContentsMargins(10, 10, 8, 10)
        row.setSpacing(10)
        chip = QLabel(number)
        chip.setObjectName("navChipActive" if active else "navChip")
        chip.setAlignment(Qt.AlignCenter)
        chip.setFixedSize(30, 30)
        labels = QVBoxLayout()
        name = QLabel(title)
        name.setObjectName("navTitle")
        desc = QLabel(detail)
        desc.setObjectName("navDetail")
        labels.addWidget(name)
        labels.addWidget(desc)
        row.addWidget(chip)
        row.addLayout(labels, 1)
        return item

    def _section_heading(self, eyebrow, subtitle):
        wrap = QWidget()
        layout = QVBoxLayout(wrap)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        first = QLabel(eyebrow)
        first.setObjectName("eyebrow")
        second = QLabel(subtitle)
        second.setObjectName("muted")
        layout.addWidget(first)
        layout.addWidget(second)
        return wrap

    def _path_field(self, layout, label, placeholder, callback):
        row = QHBoxLayout()
        field_label = QLabel(label)
        field_label.setObjectName("fieldLabel")
        field_label.setFixedWidth(145)
        edit = QLineEdit()
        edit.setPlaceholderText(placeholder)
        browse = AnimatedButton("PRZEGLĄDAJ", "secondary")
        browse.clicked.connect(callback)
        row.addWidget(field_label)
        row.addWidget(edit, 1)
        row.addWidget(browse)
        layout.addLayout(row)
        return edit

    def _number_field(self, label, value):
        edit = QLineEdit(value)
        edit.setObjectName("input")
        edit.setMinimumWidth(80)
        return edit

    def _choose_video(self):
        path, _ = QFileDialog.getOpenFileName(self, "Wybierz film", "", "Pliki wideo (*.mp4 *.mov *.mkv *.avi);;Wszystkie pliki (*.*)")
        if path:
            self.video_input.setText(path)
            self.status_text.setText("Materiał wybrany")
            self.status_detail.setText(Path(path).name)

    def _choose_output(self):
        path = QFileDialog.getExistingDirectory(self, "Wybierz folder wynikowy")
        if path:
            self.output_input.setText(path)

    def _choose_model(self):
        path, _ = QFileDialog.getOpenFileName(self, "Wybierz model YuNet", "", "Model ONNX (*.onnx);;Wszystkie pliki (*.*)")
        if path:
            self.model_input.setText(path)

    def _append(self, text):
        self.log.moveCursor(QTextCursor.MoveOperation.End)
        self.log.insertPlainText(text)
        self.log.ensureCursorVisible()

    def _start(self):
        source = Path(self.video_input.text().strip()).expanduser()
        if not source.is_file():
            QMessageBox.warning(self, "Brak filmu", "Wybierz istniejący plik wideo.")
            return
        try:
            count = int(self.count_input.text())
            low = float(self.minimum_input.text())
            high = float(self.maximum_input.text())
        except ValueError:
            QMessageBox.warning(self, "Błędne ustawienia", "Liczba klipów i długości muszą być liczbami.")
            return
        if not 1 <= count <= 100 or low <= 0 or high < low:
            QMessageBox.warning(self, "Błędne ustawienia", "Ustaw 1–100 klipów i poprawny zakres długości.")
            return
        if self.process.state() != QProcess.NotRunning:
            return
        self._was_stopped = False
        if not CONFIG.exists():
            if not EXAMPLE.exists():
                QMessageBox.critical(self, "Brak konfiguracji", "Nie znaleziono config.example.yaml.")
                return
            shutil.copy2(EXAMPLE, CONFIG)

        output = self.output_input.text().strip() or str(ROOT / "output")
        cmd = [
            sys.executable, str(PIPELINE), "--config", str(CONFIG), "--input", str(source),
            "--output-dir", output, "--work-dir", str(ROOT / "work"),
            "--top-k", str(count), "--min-seconds", str(low), "--max-seconds", str(high),
        ]
        language = self.language_input.currentText()
        if language != "auto":
            cmd += ["--language", language]
        model = self.model_input.text().strip()
        if model:
            cmd += ["--face-model", model]
        if self.overwrite_check.isChecked():
            cmd.append("--overwrite")

        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
        env["PYTHONUNBUFFERED"] = "1"
        self.process.setProgram(sys.executable)
        self.process.setArguments(cmd[1:])
        self.process.setProcessEnvironment(self._qt_environment(env))
        self._append("\n" + "─" * 58 + "\n")
        self._append(f"Źródło: {source}\nUstawienia: {count} klipów · {low:g}–{high:g} s · {language}\n")
        self._append("Pipeline: transkrypcja → wybór fragmentów → render → kontrola jakości.\n")
        self.status_text.setText("Analizuję materiał…")
        self.status_detail.setText("Transkrypcja może potrwać kilka minut lub dłużej.")
        self._set_running(True)
        self.process.start()

    def _qt_environment(self, values):
        from PySide6.QtCore import QProcessEnvironment
        env = QProcessEnvironment.systemEnvironment()
        for key, value in values.items():
            env.insert(key, value)
        return env

    def _read_output(self):
        data = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        if data:
            self._append(data)

    def _read_error(self):
        data = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
        if data:
            self._append("[ERROR] " + data)

    def _process_finished(self, code, _status):
        self._read_output()
        self._read_error()
        self._set_running(False)
        if code == 0:
            self.status_text.setText("Gotowe — pipeline zakończył się poprawnie.")
            self.status_detail.setText("Pliki wynikowe są dostępne w wybranym folderze.")
            self._append("\nZakończono pomyślnie.\n")
        elif code == 130 or self._was_stopped:
            self.status_text.setText("Proces zatrzymany.")
            self.status_detail.setText("Możesz zmienić ustawienia i uruchomić go ponownie.")
            self._append("\nProces zatrzymany.\n")
        else:
            self.status_text.setText(f"Pipeline zakończył się błędem (kod {code}).")
            details = self._read_manifest_errors()
            self.status_detail.setText(details[0][:180] if details else "Szczegóły błędu powinny być widoczne w konsoli.")
            if details:
                self._append("\nSZCZEGÓŁY Z MANIFESTU:\n" + "\n".join(f"• {item}" for item in details) + "\n")
            self._append(f"\nPipeline zakończony kodem {code}.\n")
        self._was_stopped = False

    def _read_manifest_errors(self):
        output = Path(self.output_input.text().strip() or ROOT / "output").expanduser()
        manifest_path = output / "zentryx_manifest.json"
        if not manifest_path.is_file():
            return []
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return [f"Nie można odczytać manifestu: {exc}"]
        messages = []
        for item in manifest.get("errors", [])[:3]:
            source = item.get("source", "materiał")
            error = item.get("error", "nieznany błąd")
            messages.append(f"{Path(source).name}: {error}")
        for item in manifest.get("qa_failures", [])[:2]:
            messages.append(f"Kontrola jakości nie powiodła się: {item.get('video', 'klip')}")
        return messages

    def _process_error(self, _error):
        if self.process.state() == QProcess.NotRunning:
            self._append(f"\nBłąd uruchomienia: {self.process.errorString()}\n")
            self._set_running(False)

    def _set_running(self, running):
        self.start_button.setEnabled(not running)
        self.stop_button.setEnabled(running)
        self.status_pill.setText("●  PRACUJE" if running else "●  GOTOWY")
        self.status_pill.setObjectName("statusWorking" if running else "statusReady")
        self.status_pill.style().unpolish(self.status_pill)
        self.status_pill.style().polish(self.status_pill)
        self.progress.setVisible(running)
        if running:
            self.status_pulse.start()
        else:
            self.status_pulse.stop()
            self.status_opacity.setOpacity(1.0)

    def _stop(self):
        if self.process.state() != QProcess.NotRunning:
            self._was_stopped = True
            self.status_text.setText("Zatrzymywanie…")
            self.status_detail.setText("Kończę proces.")
            self.process.terminate()
            from PySide6.QtCore import QTimer
            QTimer.singleShot(4000, self._force_stop)

    def _force_stop(self):
        if self.process.state() != QProcess.NotRunning:
            self.process.kill()

    def _open_output(self):
        folder = Path(self.output_input.text().strip() or ROOT / "output").expanduser()
        folder.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            os.startfile(folder)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(folder)])
        else:
            subprocess.Popen(["xdg-open", str(folder)])

    def closeEvent(self, event):
        if self.process.state() != QProcess.NotRunning:
            answer = QMessageBox.question(self, "Zamknąć ZENTRYX?", "Proces nadal działa. Zatrzymać go i zamknąć aplikację?")
            if answer != QMessageBox.Yes:
                event.ignore()
                return
            self.process.terminate()
            self.process.waitForFinished(2500)
            if self.process.state() != QProcess.NotRunning:
                self.process.kill()
        event.accept()


def apply_theme(app):
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 9))
    app.setStyleSheet("""
        QWidget#appRoot, QWidget#content { background: #0B1020; color: #F2F6FF; }
        QFrame#sidebar { background: #0E1629; border: none; }
        QFrame#card { background: #151F34; border: 1px solid #263653; border-radius: 22px; }
        QLabel { color: #F2F6FF; background: transparent; }
        QLabel#brand { font-size: 15px; font-weight: 700; letter-spacing: 1px; }
        QLabel#logo { background: #8B7CFF; color: white; border-radius: 13px; font-size: 20px; font-weight: 800; }
        QLabel#microLabel, QLabel#fieldLabel { color: #8293B2; font-size: 9px; font-weight: 700; letter-spacing: 1px; }
        QLabel#eyebrow { color: #48D8D0; font-size: 9px; font-weight: 700; letter-spacing: 1px; }
        QLabel#pageTitle { font-size: 27px; font-weight: 700; letter-spacing: -0.4px; }
        QLabel#muted, QLabel#navDetail { color: #9AAAC4; font-size: 10px; }
        QLabel#navTitle { color: #DCE5F7; font-size: 11px; font-weight: 600; }
        QLabel#navActive { color: #FFFFFF; }
        QFrame#navActive { background: #1B2943; border: 1px solid #34466A; border-radius: 12px; }
        QFrame#navItem { background: transparent; border: 1px solid transparent; border-radius: 12px; }
        QLabel#navChip, QLabel#navChipActive { border-radius: 9px; font-size: 9px; font-weight: 700; }
        QLabel#navChip { background: #1B2943; color: #9AAAC4; }
        QLabel#navChipActive { background: #342F61; color: #B7AEFF; }
        QLabel#localStatus { color: #55D6A3; font-size: 9px; font-weight: 700; }
        QFrame#separator { background: #293956; border: none; }
        QLineEdit, QComboBox { background: #192740; color: #F2F6FF; border: 1px solid #2B3B59; border-radius: 12px; padding: 11px 13px; selection-background-color: #5146A2; }
        QLineEdit:focus, QComboBox:focus { border: 1px solid #8B7CFF; }
        QComboBox::drop-down { border: none; width: 25px; }
        QComboBox QAbstractItemView { background: #1B2943; color: #F2F6FF; selection-background-color: #5146A2; border: 1px solid #293956; }
        QCheckBox { color: #B5C2D9; spacing: 9px; }
        QCheckBox::indicator { width: 17px; height: 17px; border-radius: 6px; border: 1px solid #52617D; background: #1B2943; }
        QCheckBox::indicator:checked { background: #8B7CFF; border-color: #8B7CFF; }
        QPushButton { border-radius: 13px; padding: 11px 17px; font-weight: 700; font-size: 9px; }
        QPushButton#primaryButton { background: #7868F5; color: white; border: none; padding: 14px 22px; }
        QPushButton#primaryButton:hover { background: #9588FF; }
        QPushButton#primaryButton:pressed { background: #6658D8; padding-top: 14px; }
        QPushButton#secondaryButton { background: #1B2943; color: #DCE5F7; border: 1px solid #344766; }
        QPushButton#secondaryButton:hover { background: #263858; border-color: #596B91; }
        QPushButton#secondaryButton:pressed { background: #111B2E; }
        QPushButton#dangerButton { background: #3A2030; color: #FFB2BE; border: 1px solid #593044; }
        QPushButton#dangerButton:hover { background: #51283D; }
        QPushButton:disabled { background: #343C52; color: #7F8BA5; border-color: #343C52; }
        QLabel#statusReady { background: #173B37; color: #55D6A3; border-radius: 11px; padding: 0 12px; font-size: 9px; font-weight: 700; }
        QLabel#statusWorking { background: #3B3020; color: #FFD18A; border-radius: 11px; padding: 0 12px; font-size: 9px; font-weight: 700; }
        QLabel#statusText { font-size: 11px; font-weight: 700; }
        QProgressBar { background: #1B2943; border: none; border-radius: 5px; }
        QProgressBar::chunk { background: #48D8D0; border-radius: 5px; }
        QScrollArea#contentScroll { background: transparent; border: none; }
        QScrollBar:vertical { background: transparent; width: 9px; margin: 4px 2px; }
        QScrollBar::handle:vertical { background: #344563; border-radius: 4px; min-height: 34px; }
        QScrollBar::handle:vertical:hover { background: #53658A; }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        QTextEdit#console { background: #0A1222; color: #B9C9E3; border: 1px solid #1D2B43; border-radius: 13px; padding: 10px; font-family: Consolas, monospace; font-size: 9px; }
    """)


def main():
    app = QApplication(sys.argv)
    apply_theme(app)
    window = ZentryxWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

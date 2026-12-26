"""The desktop window: paste a link or pick a file, press analyze, read the result.

The window is deliberately plain: one source box, three options, one button.
The analysis runs in a worker thread so the window keeps drawing while whisper
works, and every step the pipeline reports lands in the log under the button.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from . import export as export_mod
from . import gui as model
from . import paths
from .analyze import analyze
from .bank import Bank

STYLE = """
QWidget { background: #14161a; color: #e9ecf1; font-size: 14px; }
QLabel { background: transparent; }
QLabel#title { font-size: 28px; font-weight: 700; color: #ffffff; }
QLabel#subtitle { color: #98a2b0; font-size: 13px; }
QLabel#version { color: #6d7683; font-size: 12px; }
QLabel#fieldLabel { color: #98a2b0; font-size: 13px; }
QLabel#headline { font-size: 22px; font-weight: 700; color: #f2b544; }
QLabel#scores { color: #cfd6df; }
QLabel#hooktext { font-size: 17px; color: #ffffff; padding: 6px 0; }
QLabel#muted { color: #98a2b0; font-size: 13px; }
QLabel#placeholder { color: #6d7683; font-size: 14px; }
QLineEdit, QComboBox, QPlainTextEdit {
    background: #1b1f26; border: 1px solid #2b313b; border-radius: 8px; padding: 8px 10px;
    selection-background-color: #f2b544; selection-color: #14161a;
}
QLineEdit:focus { border-color: #f2b544; }
QPlainTextEdit { font-size: 13px; }
QComboBox::drop-down { border: none; width: 18px; }
QComboBox QAbstractItemView { background: #1b1f26; border: 1px solid #2b313b; selection-background-color: #f2b544; selection-color: #14161a; }
QPushButton { background: #232932; border: 1px solid #333b47; border-radius: 8px; padding: 8px 16px; }
QPushButton:hover { border-color: #f2b544; }
QPushButton:disabled { color: #6d7683; border-color: #2b313b; }
QPushButton#primary { background: #f2b544; color: #14161a; font-weight: 700; font-size: 17px; border: none; padding: 13px 26px; }
QPushButton#primary:hover { background: #ffc65c; }
QPushButton#primary:disabled { background: #4a4536; color: #8d8873; }
QProgressBar { background: #1b1f26; border: 1px solid #2b313b; border-radius: 6px; height: 8px; text-align: center; color: transparent; }
QProgressBar::chunk { background: #f2b544; border-radius: 5px; }
QGroupBox { border: 1px solid #2b313b; border-radius: 10px; margin-top: 16px; padding: 16px 14px 12px 14px; background: #191d23; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; color: #98a2b0; font-size: 13px; }
QCheckBox { color: #cfd6df; }
"""


class AnalyzeWorker(QThread):
    """Runs one analysis off the UI thread."""

    progress = Signal(str)
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, source: str, out_dir: str, bank: Bank, whisper: str, language: str,
                 save_to_bank: bool) -> None:
        super().__init__()
        self._source = source
        self._out_dir = out_dir
        self._bank = bank
        self._whisper = whisper
        self._language = language
        self._save_to_bank = save_to_bank

    def run(self) -> None:  # pragma: no cover - needs a running event loop
        try:
            result = analyze(
                self._source,
                out_dir=self._out_dir,
                bank=self._bank,
                model=self._whisper,
                language=self._language,
                save_to_bank=self._save_to_bank,
                progress=self.progress.emit,
            )
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        self.finished_ok.emit(result)


class HookLabWindow(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{model.APP_NAME} {__version__}")
        self.setMinimumSize(980, 780)
        self.setAcceptDrops(True)
        self.bank = Bank()
        self.worker: Optional[AnalyzeWorker] = None
        self.result = None
        self.out_dir = self._default_out()
        self._build()
        self._refresh_bank_line()

    # -- layout ---------------------------------------------------------
    def _default_out(self) -> str:
        if paths.frozen():
            return str(paths.user_dir() / "out")
        return str(Path("out").resolve())

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        title = QLabel(model.APP_NAME)
        title.setObjectName("title")
        subtitle = QLabel("محلل الهوك العربي — أول ٣ ثواني من الريل")
        subtitle.setObjectName("subtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch(1)
        version = QLabel(f"v{__version__}")
        version.setObjectName("version")
        header.addWidget(version, 0, Qt.AlignTop)
        root.addLayout(header)

        source_row = QHBoxLayout()
        self.source = QLineEdit()
        self.source.setPlaceholderText("الصق لينك ريل / تيك توك / شورت… أو اختار ملف فيديو")
        self.source.returnPressed.connect(self.start)
        pick = QPushButton("اختار ملف…")
        pick.clicked.connect(self.choose_file)
        source_row.addWidget(self.source, 1)
        source_row.addWidget(pick)
        root.addLayout(source_row)

        options = QHBoxLayout()
        options.setSpacing(10)
        model_caption = QLabel("الموديل")
        model_caption.setObjectName("fieldLabel")
        self.model_box = QComboBox()
        for name, _label, _mb in model.MODEL_CHOICES:
            self.model_box.addItem(model.model_label(name), name)
        sizes = [name for name, _label, _mb in model.MODEL_CHOICES]
        self.model_box.setCurrentIndex(
            sizes.index(model.DEFAULT_MODEL) if model.DEFAULT_MODEL in sizes else 0)
        language_caption = QLabel("اللغة")
        language_caption.setObjectName("fieldLabel")
        self.language_box = QComboBox()
        for code, label in model.LANGUAGE_CHOICES:
            self.language_box.addItem(label, code)
        self.save_box = QCheckBox("أضف الهوك للبنك")
        self.save_box.setChecked(True)
        options.addWidget(model_caption)
        options.addWidget(self.model_box)
        options.addSpacing(8)
        options.addWidget(language_caption)
        options.addWidget(self.language_box)
        options.addSpacing(8)
        options.addWidget(self.save_box)
        options.addStretch(1)
        root.addLayout(options)

        action_row = QHBoxLayout()
        self.go = QPushButton("تحليل")
        self.go.setObjectName("primary")
        self.go.setMinimumWidth(190)
        self.go.clicked.connect(self.start)
        self.status = QLabel("جاهز")
        self.status.setObjectName("muted")
        action_row.addWidget(self.go)
        action_row.addWidget(self.status, 1)
        root.addLayout(action_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        root.addWidget(self.progress)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(96)
        self.log.setLayoutDirection(Qt.LeftToRight)
        self.log.setPlaceholderText("خطوات التشغيل تظهر هنا")
        root.addWidget(self.log)

        self.card = QGroupBox("النتيجة")
        card_layout = QVBoxLayout(self.card)
        card_layout.setSpacing(6)
        self.placeholder = QLabel("لسه مفيش تحليل — الصق لينك واضغط تحليل.")
        self.placeholder.setObjectName("placeholder")
        card_layout.addWidget(self.placeholder)
        self.headline = QLabel("")
        self.headline.setObjectName("headline")
        card_layout.addWidget(self.headline)
        self.scores = QLabel("")
        self.scores.setObjectName("scores")
        card_layout.addWidget(self.scores)
        self.hook_text = QLabel("")
        self.hook_text.setObjectName("hooktext")
        self.hook_text.setWordWrap(True)
        self.hook_text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        card_layout.addWidget(self.hook_text)
        self.evidence = QLabel("")
        self.evidence.setObjectName("muted")
        self.evidence.setWordWrap(True)
        card_layout.addWidget(self.evidence)
        self.details = QLabel("")
        self.details.setObjectName("muted")
        self.details.setWordWrap(True)
        card_layout.addWidget(self.details)
        buttons = QHBoxLayout()
        self.open_report = QPushButton("افتح التقرير")
        self.open_report.clicked.connect(self._open_report)
        self.open_folder = QPushButton("افتح المجلد")
        self.open_folder.clicked.connect(self._open_folder)
        self.copy_hook = QPushButton("انسخ الهوك")
        self.copy_hook.clicked.connect(self._copy_hook)
        for button in (self.open_report, self.open_folder, self.copy_hook):
            button.setEnabled(False)
            buttons.addWidget(button)
        buttons.addStretch(1)
        card_layout.addLayout(buttons)
        for widget in (self.headline, self.scores, self.hook_text, self.evidence, self.details):
            widget.setVisible(False)
        root.addWidget(self.card)

        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setPlaceholderText("التقرير الكامل يظهر هنا بعد التحليل")
        root.addWidget(self.report, 1)

        footer = QHBoxLayout()
        self.bank_label = QLabel("")
        self.bank_label.setObjectName("muted")
        stats_button = QPushButton("إحصائيات البنك")
        stats_button.clicked.connect(self.show_bank_stats)
        export_button = QPushButton("صدّر البنك")
        export_button.clicked.connect(self.export_bank)
        footer.addWidget(self.bank_label)
        footer.addStretch(1)
        footer.addWidget(stats_button)
        footer.addWidget(export_button)
        root.addLayout(footer)

    # -- actions --------------------------------------------------------
    def choose_file(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, "اختار فيديو", "", "فيديو (*.mp4 *.mov *.mkv *.webm *.m4v);;كل الملفات (*)")
        if path:
            self.source.setText(path)

    def start(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        text = self.source.text().strip()
        kind = model.source_kind(text)
        if kind not in ("url", "file"):
            self.status.setText(model.source_problem(kind))
            return
        whisper = self.model_box.currentData()
        language = self.language_box.currentData()
        self.log.clear()
        self.progress.setRange(0, 0)
        self.go.setEnabled(False)
        self.status.setText("شغال…")
        note = model.first_run_note(whisper)
        if note:
            self._log(note)
        self.worker = AnalyzeWorker(text, self.out_dir, self.bank, whisper, language,
                                    self.save_box.isChecked())
        self.worker.progress.connect(self._log)
        self.worker.finished_ok.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.worker.start()

    def _log(self, message: str) -> None:
        self.log.appendPlainText(message)
        self.status.setText(message)

    def _done(self, result) -> None:
        self.result = result
        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        self.go.setEnabled(True)
        facts = model.summary(result.entry)
        self.placeholder.setVisible(False)
        self.headline.setText(f"{facts['type_ar']} · {facts['dialect_ar']}")
        self.headline.setVisible(True)
        self.scores.setText(model.score_line(result.entry))
        self.scores.setVisible(True)
        self.hook_text.setText(f"«{facts['hook_text']}»")
        self.hook_text.setVisible(True)
        self.evidence.setText(model.evidence_line(result.entry))
        self.evidence.setVisible(True)
        self.details.setText("  ·  ".join(model.detail_lines(result.entry)[1:]))
        self.details.setVisible(True)
        for button in (self.open_report, self.open_folder, self.copy_hook):
            button.setEnabled(True)
        try:
            self.report.setPlainText(Path(result.report_path).read_text(encoding="utf-8"))
        except OSError as exc:
            self.report.setPlainText(f"مش قادر أقرا التقرير: {exc}")
        added = "اتضاف للبنك" if result.added_to_bank else f"مالوش داعي يضاف ({result.bank_reason})"
        self.status.setText(f"خلص — {facts['id']} · {added}")
        self._refresh_bank_line()

    def _failed(self, message: str) -> None:
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.go.setEnabled(True)
        self.status.setText("وقف على مشكلة")
        self._log(f"خطأ: {message}")
        QMessageBox.warning(self, model.APP_NAME, message)

    def _open_report(self) -> None:
        if self.result is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.result.report_path))

    def _open_folder(self) -> None:
        folder = self.result.json_path if self.result is not None else self.out_dir
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(folder).parent)))

    def _copy_hook(self) -> None:
        if self.result is not None:
            QGuiApplication.clipboard().setText(model.summary(self.result.entry)["hook_text"])
            self.status.setText("الهوك اتنسخ")

    def _refresh_bank_line(self) -> None:
        self.bank_label.setText(model.bank_line(len(self.bank.entries)))

    def show_bank_stats(self) -> None:
        stats = self.bank.stats()
        lines = [
            f"عدد الهوكات: {stats['count']}",
            "الأنواع: " + (", ".join(f"{k} {v}" for k, v in stats["by_type"].items()) or "—"),
            "اللهجات: " + (", ".join(f"{k} {v}" for k, v in stats["by_dialect"].items()) or "—"),
            "اللغات: " + (", ".join(f"{k} {v}" for k, v in stats["by_language"].items()) or "—"),
        ]
        QMessageBox.information(self, "البنك", "\n".join(lines))

    def export_bank(self) -> None:
        try:
            written = export_mod.write(self.bank, out_dir=self.out_dir, formats=["csv", "md"])
        except Exception as exc:
            QMessageBox.warning(self, model.APP_NAME, str(exc))
            return
        self._log("اتصدّر: " + " · ".join(str(p) for p in written.values()))
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.out_dir))

    # -- drag and drop --------------------------------------------------
    def dragEnterEvent(self, event) -> None:  # pragma: no cover - needs a drag
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # pragma: no cover - needs a drag
        urls = event.mimeData().urls()
        if urls:
            self.source.setText(urls[0].toLocalFile() or urls[0].toString())
            event.acceptProposedAction()


def main(argv: Optional[Sequence[str]] = None) -> int:
    QApplication.setApplicationName(model.APP_NAME)
    QApplication.setApplicationVersion(__version__)
    app = QApplication(list(argv or [model.APP_NAME]))
    app.setLayoutDirection(Qt.RightToLeft)
    app.setStyleSheet(STYLE)
    window = HookLabWindow()
    window.show()
    return app.exec()

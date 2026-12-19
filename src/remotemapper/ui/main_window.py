"""Native Qt main window for Fire TV Remote Mapper."""
from __future__ import annotations

import copy
import json
import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..buttons import BUTTONS, BUTTON_BY_ID, KEY_INFO
from ..config import ACTION_TYPES, PRESETS, macro_lines, parse_macro_line
from ..controller import Controller
from ..platform_actions import DESTRUCTIVE_SYSTEM_ACTIONS, SYSTEM_ACTIONS
from .remote_widget import RemoteWidget

OS_LABELS = {"default": "Default", "linux": "Linux", "windows": "Windows", "macos": "macOS"}
ACTION_DEFAULTS = {
    "none": {},
    "passthrough": {},
    "key": {"keys": ""},
    "text": {"text": ""},
    "app": {"target": ""},
    "url": {"url": ""},
    "command": {"command": ""},
    "system": {"action": "lock"},
    "clipboard": {"text": ""},
    "macro": {"steps": []},
}

STYLE = """
QMainWindow { background-color: #0a0c11; color: #e8edf6; }
QWidget#central { background-color: #0a0c11; }
QLabel { color: #e8edf6; background: transparent; }
QLabel#title { font-size: 20px; font-weight: 600; }
QLabel#subtitle { color: #8892a6; font-size: 12px; }
QLabel#eyebrow { color: #8892a6; font-size: 10px; letter-spacing: 1.4px; }
QLabel#editTitle { font-size: 21px; font-weight: 600; }
QLabel#keyinfo { color: #8892a6; font-family: "DejaVu Sans Mono", monospace; font-size: 11px; }
QLabel#note { color: #8892a6; font-size: 11px; }
QLabel#hint { color: #6b768a; font-size: 11px; }
QLabel#badge { border: 1px solid #202836; border-radius: 12px; padding: 5px 11px; background: #0e121a; font-size: 12px; color: #8892a6; }
QFrame#card { background-color: #121720; border: 1px solid #202836; border-radius: 14px; }
QFrame#inherit { border: 1px dashed #33404f; border-radius: 10px; background-color: #0c1118; }
QPushButton { background-color: #11161f; border: 1px solid #202836; border-radius: 8px; padding: 6px 12px; color: #e8edf6; }
QPushButton:hover { border-color: #3a4557; }
QPushButton:pressed { background-color: #0d2029; }
QPushButton#primary { background-color: #0f2c37; border-color: #2b6675; color: #dff8ff; }
QPushButton#primary:hover { border-color: #38e1ff; }
QPushButton#danger { color: #ff9aa4; }
QPushButton#osTab { border-radius: 13px; padding: 5px 11px; color: #8892a6; background-color: #0d121a; }
QPushButton#osTab:checked { border-color: #2b6675; background-color: #0d2029; color: #dff8ff; }
QComboBox, QLineEdit, QPlainTextEdit { background-color: #0b0f15; border: 1px solid #222b38; border-radius: 8px; padding: 6px 8px; color: #e8edf6; selection-background-color: #2b6675; }
QComboBox:focus, QLineEdit:focus, QPlainTextEdit:focus { border-color: #2b6675; }
QComboBox::drop-down { border: 0; width: 18px; }
QComboBox QAbstractItemView { background-color: #10141c; color: #e8edf6; selection-background-color: #14323d; border: 1px solid #222b38; }
QCheckBox { color: #8892a6; spacing: 7px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #2c3543; background: #1a202b; }
QCheckBox::indicator:checked { background: #38e1ff; border-color: #38e1ff; }
QListWidget { background-color: #0b0f15; border: 1px solid #1a222d; border-radius: 10px; padding: 4px; }
QListWidget::item { padding: 3px 4px; border-radius: 5px; }
QListWidget::item:selected { background-color: #14323d; }
QScrollArea { border: 0; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QMenuBar { background-color: #0a0c11; color: #8892a6; }
QMenuBar::item:selected { background-color: #14323d; color: #e8edf6; }
QMenu { background-color: #10141c; border: 1px solid #222b38; color: #e8edf6; }
QMenu::item:selected { background-color: #14323d; }
QStatusBar { color: #8892a6; }
QScrollBar:vertical { background: #0a0c11; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #26303d; border-radius: 5px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


class MainWindow(QMainWindow):
    key_event = Signal(str, bool)
    log_event = Signal(str, str)
    action_event = Signal(str, object)

    def __init__(self, config_path: str | None = None):
        super().__init__()
        self.setWindowTitle("Fire TV Remote Mapper")
        self.resize(1180, 860)
        self.setMinimumSize(980, 700)
        self.setWindowIcon(self._make_icon())
        self.setStyleSheet(STYLE)

        self.controller = Controller(
            config_path,
            on_key=lambda b, p: self.key_event.emit(b, p),
            on_log=lambda l, m: self.log_event.emit(l, m),
            on_action=lambda b, r: self.action_event.emit(b, r),
        )
        self.config = self.controller.config
        self.platform = self.controller.platform
        self.button = "prime"
        self.tab = "default"

        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(350)
        self.save_timer.timeout.connect(self._do_save)

        self.preview_timer = QTimer(self)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.setInterval(200)
        self.preview_timer.timeout.connect(self.refresh_preview)

        self._build_menu()
        self._build_ui()

        self.key_event.connect(self._on_key)
        self.log_event.connect(self._on_log)
        self.action_event.connect(self._on_action)

        self.status_timer = QTimer(self)
        self.status_timer.setInterval(1500)
        self.status_timer.timeout.connect(lambda: self.update_status(self.controller.status()))
        self.status_timer.start()

        self.update_status(self.controller.status())
        self.render_editor()
        self.refresh_preview()

    # ------------------------------------------------------------------- icon
    @staticmethod
    def _make_icon() -> QIcon:
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setBrush(QColor("#10202c"))
        painter.setPen(QColor("#2b4b60"))
        painter.drawRoundedRect(2, 2, 60, 60, 16, 16)
        painter.setBrush(QColor("#38e1ff"))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(20, 20, 24, 24)
        painter.end()
        return QIcon(pixmap)

    # ------------------------------------------------------------------- menu
    def _build_menu(self) -> None:
        menubar = self.menuBar()
        file_menu = menubar.addMenu("&File")

        import_action = QAction("&Import configuration…", self)
        import_action.triggered.connect(self.import_config)
        file_menu.addAction(import_action)

        export_action = QAction("&Export configuration…", self)
        export_action.triggered.connect(self.export_config)
        file_menu.addAction(export_action)

        file_menu.addSeparator()
        quit_action = QAction("&Quit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        help_menu = menubar.addMenu("&Help")
        about_action = QAction("&About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            "Fire TV Remote Mapper",
            f"<b>Fire TV Remote Mapper {__version__}</b><br><br>"
            "Map all 21 buttons of the Amazon Fire TV remote to keys, applications, URLs, "
            "commands, system actions and macros, with per-OS overrides.<br><br>"
            "Config: <code>" + self.controller.config_path + "</code>",
        )

    # --------------------------------------------------------------------- ui
    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(22, 18, 22, 14)
        outer.setSpacing(14)

        outer.addLayout(self._build_header())

        content = QHBoxLayout()
        content.setSpacing(22)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        self.remote = RemoteWidget()
        self.remote.clicked.connect(self.select_button)
        left_layout.addWidget(self.remote, 0, Qt.AlignTop | Qt.AlignHCenter)
        left_layout.addStretch(1)
        content.addWidget(left, 0)

        right = QVBoxLayout()
        right.setSpacing(14)
        right.addWidget(self._build_editor(), 3)
        right.addWidget(self._build_logs(), 2)
        content.addLayout(right, 1)

        outer.addLayout(content, 1)

        self.footer = QLabel()
        self.footer.setObjectName("note")
        self.footer.setWordWrap(True)
        self.footer.setText(
            "Capture intercepts the remote's input devices while this app runs, so buttons do exactly what you map "
            "and nothing else. Turn Capture off or quit the app to restore normal behaviour."
        )
        outer.addWidget(self.footer)

        self.statusBar().showMessage("Ready")

    def _build_header(self) -> QVBoxLayout:
        header = QVBoxLayout()
        header.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(10)
        brand = QVBoxLayout()
        brand.setSpacing(2)
        title = QLabel("Fire TV Remote Mapper")
        title.setObjectName("title")
        subtitle = QLabel("Every button, every platform. Click a button on the remote, then choose what it does.")
        subtitle.setObjectName("subtitle")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        row1.addLayout(brand)
        row1.addStretch(1)

        self.platform_badge = QLabel()
        self.platform_badge.setObjectName("badge")
        row1.addWidget(self.platform_badge)

        self.device_badge = QLabel()
        self.device_badge.setObjectName("badge")
        row1.addWidget(self.device_badge)

        self.capture_check = QCheckBox("Capture")
        self.capture_check.setToolTip("While on, the remote's buttons are intercepted and your mappings run instead")
        self.capture_check.toggled.connect(self._on_capture_toggled)
        row1.addWidget(self.capture_check)
        header.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(9)
        preset_label = QLabel("Preset")
        preset_label.setObjectName("note")
        row2.addWidget(preset_label)
        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(250)
        for preset in PRESETS:
            self.preset_combo.addItem(preset["label"], preset["id"])
        row2.addWidget(self.preset_combo)
        self.apply_preset_btn = QPushButton("Apply")
        self.apply_preset_btn.clicked.connect(self.apply_preset)
        row2.addWidget(self.apply_preset_btn)
        row2.addStretch(1)
        self.import_btn = QPushButton("Import")
        self.import_btn.clicked.connect(self.import_config)
        row2.addWidget(self.import_btn)
        self.export_btn = QPushButton("Export")
        self.export_btn.clicked.connect(self.export_config)
        row2.addWidget(self.export_btn)
        header.addLayout(row2)

        return header

    def _build_editor(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(16)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        eyebrow = QLabel("EDITING BUTTON")
        eyebrow.setObjectName("eyebrow")
        self.edit_title = QLabel()
        self.edit_title.setObjectName("editTitle")
        self.edit_key = QLabel()
        self.edit_key.setObjectName("keyinfo")
        titles.addWidget(eyebrow)
        titles.addWidget(self.edit_title)
        titles.addWidget(self.edit_key)
        top.addLayout(titles)
        top.addStretch(1)

        tabs = QHBoxLayout()
        tabs.setSpacing(6)
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self.tab_buttons: dict[str, QPushButton] = {}
        for key in ("default", "linux", "windows", "macos"):
            button = QPushButton(OS_LABELS[key])
            button.setObjectName("osTab")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, tab=key: self.select_tab(tab))
            self.tab_group.addButton(button)
            tabs.addWidget(button)
            self.tab_buttons[key] = button
        top.addLayout(tabs)
        layout.addLayout(top)

        self.inherit_frame = QFrame()
        self.inherit_frame.setObjectName("inherit")
        inherit_layout = QHBoxLayout(self.inherit_frame)
        inherit_layout.setContentsMargins(14, 10, 14, 10)
        self.inherit_label = QLabel()
        self.inherit_label.setWordWrap(True)
        inherit_layout.addWidget(self.inherit_label, 1)
        self.override_btn = QPushButton("Customize")
        self.override_btn.setObjectName("primary")
        self.override_btn.clicked.connect(self._create_override)
        inherit_layout.addWidget(self.override_btn)
        self.use_default_btn = QPushButton("Use default")
        self.use_default_btn.clicked.connect(self._remove_override)
        inherit_layout.addWidget(self.use_default_btn)
        layout.addWidget(self.inherit_frame)

        self.action_box = QWidget()
        self.action_layout = QVBoxLayout(self.action_box)
        self.action_layout.setContentsMargins(0, 0, 0, 0)
        self.action_layout.setSpacing(10)
        layout.addWidget(self.action_box)

        preview = QVBoxLayout()
        preview.setSpacing(7)
        self.preview_label = QLabel("RESOLVED ACTION")
        self.preview_label.setObjectName("eyebrow")
        preview.addWidget(self.preview_label)
        self.preview_edit = QPlainTextEdit()
        self.preview_edit.setReadOnly(True)
        self.preview_edit.setFixedHeight(96)
        self.preview_edit.setFont(QFont("DejaVu Sans Mono", 9))
        preview.addWidget(self.preview_edit)
        preview_buttons = QHBoxLayout()
        preview_buttons.setSpacing(9)
        self.preview_btn = QPushButton("Preview")
        self.preview_btn.clicked.connect(self.refresh_preview)
        self.run_now_btn = QPushButton("Run now")
        self.run_now_btn.setObjectName("primary")
        self.run_now_btn.clicked.connect(self.run_now)
        self.run_note = QLabel()
        self.run_note.setObjectName("note")
        preview_buttons.addWidget(self.preview_btn)
        preview_buttons.addWidget(self.run_now_btn)
        preview_buttons.addWidget(self.run_note, 1)
        preview.addLayout(preview_buttons)
        layout.addLayout(preview)
        layout.addStretch(1)

        scroll.setWidget(card)
        return scroll

    def _build_logs(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(8)
        head = QHBoxLayout()
        eyebrow = QLabel("LIVE ACTIVITY")
        eyebrow.setObjectName("eyebrow")
        head.addWidget(eyebrow)
        head.addStretch(1)
        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self.clear_log)
        head.addWidget(clear_btn)
        layout.addLayout(head)
        self.log_list = QListWidget()
        layout.addWidget(self.log_list, 1)
        return card

    # ------------------------------------------------------------------ start
    def start(self) -> None:
        self.controller.start()
        self.update_status(self.controller.status())
        QTimer.singleShot(700, lambda: self.update_status(self.controller.status()))

    def closeEvent(self, event):
        try:
            self.controller.stop()
        finally:
            super().closeEvent(event)

    # --------------------------------------------------------------- status
    def update_status(self, status: dict) -> None:
        self.platform_badge.setText(f"Platform: {OS_LABELS.get(self.platform, self.platform)}")
        connected = bool(status.get("connected"))
        note = status.get("note") or ""
        devices = status.get("devices") or []
        if connected:
            text = f"remote connected ({len(devices)})" if devices else "remote connected"
            color, border = "#3ce38b", "#1f4438"
            self.device_badge.setToolTip(", ".join(devices))
        else:
            text = "remote not found"
            color, border = "#ff5d6c", "#4a2530"
            self.device_badge.setToolTip(note)
        if "permission" in note.lower():
            text = "remote needs permissions"
            color, border = "#ffb648", "#4a3a1c"
        self.device_badge.setText(f'<span style="color:{color}">●</span> {text}')
        self.device_badge.setStyleSheet(
            f"QLabel {{ border:1px solid {border}; border-radius:12px; padding:5px 11px; background:#0e121a; font-size:12px; }}"
        )
        self.capture_check.blockSignals(True)
        self.capture_check.setChecked(bool(status.get("capture")))
        self.capture_check.blockSignals(False)
        self.footer.setText(
            "Capture intercepts the remote's input devices while this app runs, so buttons do exactly what you map "
            "and nothing else. Turn Capture off or quit the app to restore normal behaviour."
        )
        self.footer.setToolTip(f"Config: {self.controller.config_path}")

    # ----------------------------------------------------------------- events
    def _on_key(self, button: str, pressed: bool) -> None:
        self.remote.set_pressed(button, pressed)
        if pressed:
            meta = BUTTON_BY_ID.get(button)
            self._append_log("key", f"Pressed: {meta['label'] if meta else button}")

    def _on_log(self, level: str, message: str) -> None:
        self._append_log(level, message)

    def _on_action(self, button, result: dict) -> None:
        label = BUTTON_BY_ID.get(button, {}).get("label", button or "Action")
        lines = "; ".join(result.get("lines") or [])
        if result.get("ok"):
            self._append_log("action", f"{label} → {lines or 'done'}")
            self.statusBar().showMessage(f"{label}: done", 2500)
        else:
            self._append_log("error", f"{label} failed: {result.get('error') or 'error'}")
            self.statusBar().showMessage(f"{label}: failed", 4000)

    def _append_log(self, level: str, message: str) -> None:
        colors = {
            "error": "#ff8b95",
            "warn": "#ffb648",
            "info": "#8892a6",
            "action": "#3ce38b",
            "key": "#38e1ff",
        }
        item = QListWidgetItem(f"{time.strftime('%H:%M:%S')}   {message}")
        item.setForeground(QColor(colors.get(level, "#e8edf6")))
        self.log_list.insertItem(0, item)
        while self.log_list.count() > 200:
            self.log_list.takeItem(self.log_list.count() - 1)

    def clear_log(self) -> None:
        self.log_list.clear()

    # ---------------------------------------------------------------- mapping
    def _entry(self) -> dict:
        entry = self.config["mappings"].get(self.button)
        if not entry:
            entry = {"default": {"type": "none"}}
            self.config["mappings"][self.button] = entry
        if "default" not in entry:
            entry["default"] = {"type": "none"}
        return entry

    def _current_action(self):
        entry = self._entry()
        if self.tab == "default":
            return entry["default"]
        return entry.get(self.tab)

    def _set_action(self, action: dict) -> None:
        entry = self._entry()
        if self.tab == "default":
            entry["default"] = action
        else:
            entry[self.tab] = action
        self.save_timer.start()
        self.preview_timer.start()
        self._refresh_tab_labels()

    def _refresh_tab_labels(self) -> None:
        entry = self._entry()
        for key, button in self.tab_buttons.items():
            label = OS_LABELS[key]
            if key != "default" and key == self.platform:
                label += " (this PC)"
            if key != "default" and entry.get(key):
                label += " •"
            button.setText(label)

    def select_button(self, button: str) -> None:
        self.button = button
        self.remote.set_selected(button)
        self.render_editor()
        self.refresh_preview()

    def select_tab(self, tab: str) -> None:
        self.tab = tab
        self.render_editor()
        self.refresh_preview()

    # ----------------------------------------------------------------- editor
    def render_editor(self) -> None:
        meta = BUTTON_BY_ID.get(self.button, {"label": self.button})
        self.edit_title.setText(meta["label"])
        self.edit_key.setText(KEY_INFO.get(self.button, ""))
        self.remote.set_selected(self.button)

        entry = self._entry()
        action = self._current_action()
        self._refresh_tab_labels()

        if self.tab != "default" and action is None:
            self.inherit_frame.show()
            self.inherit_label.setText(
                f"No {OS_LABELS[self.tab]} override — this button uses the Default action on {OS_LABELS[self.tab]}."
            )
            self.override_btn.setText(f"Customize for {OS_LABELS[self.tab]}")
            self.override_btn.show()
            self.use_default_btn.hide()
            self.action_box.hide()
            return

        if self.tab != "default":
            self.inherit_frame.show()
            self.inherit_label.setText(f"Custom {OS_LABELS[self.tab]} override for this button.")
            self.override_btn.hide()
            self.use_default_btn.show()
        else:
            self.inherit_frame.hide()
        self.action_box.show()
        self._render_action(action if action is not None else entry["default"])

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                # Widgets scheduled with deleteLater() are still alive until the
                # event loop runs, so make sure they cannot write to an action
                # that has already been replaced.
                widget.blockSignals(True)
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

    def _render_action(self, action: dict) -> None:
        self._clear_layout(self.action_layout)

        type_row = QHBoxLayout()
        type_label = QLabel("What should this button do?")
        type_row.addWidget(type_label)
        combo = QComboBox()
        for spec in ACTION_TYPES:
            combo.addItem(spec["label"], spec["type"])
        index = combo.findData(action.get("type", "none"))
        if index >= 0:
            combo.setCurrentIndex(index)
        combo.currentIndexChanged.connect(
            lambda _index, action=action, combo=combo: self._on_type_changed(action, combo)
        )
        type_row.addWidget(combo, 1)
        self.action_layout.addLayout(type_row)

        spec = next((s for s in ACTION_TYPES if s["type"] == action.get("type")), None)
        if spec is None:
            return
        for field in spec.get("fields", []):
            name = field["name"]
            label = QLabel(field.get("label", name))
            label.setObjectName("note")
            self.action_layout.addWidget(label)
            widget = self._make_field_widget(field, action)
            self.action_layout.addWidget(widget)
            hint = field.get("hint")
            if hint:
                hint_label = QLabel(hint)
                hint_label.setObjectName("hint")
                hint_label.setWordWrap(True)
                self.action_layout.addWidget(hint_label)

    def _make_field_widget(self, field: dict, action: dict) -> QWidget:
        name = field["name"]
        kind = field.get("type", "text")

        if kind == "select":
            widget = QComboBox()
            for value, text in field.get("options", []):
                widget.addItem(text, value)
            index = widget.findData(action.get(name, ""))
            if index >= 0:
                widget.setCurrentIndex(index)
            widget.currentIndexChanged.connect(
                lambda _index, widget=widget, name=name, action=action: self._field_changed(
                    action, name, widget.currentData()
                )
            )
            return widget

        if kind == "textarea":
            widget = QPlainTextEdit()
            widget.setPlainText(action.get(name, "") or "")
            widget.setFixedHeight(76)
            if field.get("placeholder"):
                widget.setPlaceholderText(field["placeholder"])
            widget.textChanged.connect(
                lambda widget=widget, name=name, action=action: self._field_changed(
                    action, name, widget.toPlainText()
                )
            )
            return widget

        if kind == "lines":
            widget = QPlainTextEdit()
            widget.setPlainText(macro_lines(action.get(name, [])))
            widget.setFixedHeight(112)
            widget.setFont(QFont("DejaVu Sans Mono", 9))
            if field.get("placeholder"):
                widget.setPlaceholderText(field["placeholder"])
            widget.textChanged.connect(
                lambda widget=widget, name=name, action=action: self._lines_changed(
                    action, name, widget.toPlainText()
                )
            )
            return widget

        widget = QLineEdit(action.get(name, "") or "")
        if field.get("placeholder"):
            widget.setPlaceholderText(field["placeholder"])
        widget.textChanged.connect(
            lambda text, name=name, action=action: self._field_changed(action, name, text)
        )
        return widget

    def _field_changed(self, action: dict, name: str, value) -> None:
        action[name] = value
        self._set_action(action)

    def _lines_changed(self, action: dict, name: str, text: str) -> None:
        steps = []
        for line in text.splitlines():
            try:
                step = parse_macro_line(line)
            except ValueError:
                continue
            if step is not None:
                steps.append(step)
        action[name] = steps
        self._set_action(action)

    def _on_type_changed(self, action: dict, combo: QComboBox) -> None:
        new_type = combo.currentData()
        if new_type == action.get("type"):
            return
        fresh = {"type": new_type}
        fresh.update(copy.deepcopy(ACTION_DEFAULTS.get(new_type, {})))
        self._set_action(fresh)
        self._render_action(fresh)
        self.refresh_preview()

    def _create_override(self) -> None:
        entry = self._entry()
        entry[self.tab] = copy.deepcopy(entry["default"])
        self.save_timer.start()
        self.render_editor()
        self.refresh_preview()

    def _remove_override(self) -> None:
        entry = self._entry()
        entry.pop(self.tab, None)
        self.save_timer.start()
        self.render_editor()
        self.refresh_preview()

    # ------------------------------------------------------------------ save
    def _do_save(self) -> None:
        try:
            self.controller.save()
            self.statusBar().showMessage("Saved", 1500)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Save failed", str(exc))

    # --------------------------------------------------------------- preview
    def refresh_preview(self) -> None:
        entry = self._entry()
        action = self._current_action()
        platform = self.platform if self.tab == "default" else self.tab
        inherited = False
        if action is None:
            action = entry["default"]
            inherited = True
        result = self.controller.preview(action, self.button, platform)
        label = f"RESOLVED ACTION — {OS_LABELS.get(platform, platform).upper()}"
        if inherited:
            label += " · INHERITED DEFAULT"
        self.preview_label.setText(label)
        self.preview_edit.setPlainText("\n".join(result.get("lines") or ["Do nothing"]))
        if platform == self.platform:
            self.run_note.setText(f"Run executes on this {OS_LABELS.get(self.platform, self.platform)} machine")
        else:
            self.run_note.setText(
                f"Previewing {OS_LABELS.get(platform, platform)} — Run still executes on this "
                f"{OS_LABELS.get(self.platform, self.platform)} machine"
            )

    def run_now(self) -> None:
        action = self._current_action()
        if action is None:
            QMessageBox.information(self, "No override", "Edit the Default tab or customize this OS first.")
            return
        if action.get("type") == "none":
            QMessageBox.information(self, "Nothing to run", "This button is set to do nothing.")
            return
        if action.get("type") == "system" and action.get("action") in DESTRUCTIVE_SYSTEM_ACTIONS:
            answer = QMessageBox.question(
                self,
                "Run destructive action",
                f'Really run "{action.get("action")}" on this computer?',
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        self.controller.run_action(action, self.button)

    # ---------------------------------------------------------- header actions
    def _on_capture_toggled(self, checked: bool) -> None:
        try:
            status = self.controller.set_capture(checked)
            self.update_status(status)
            self.statusBar().showMessage(
                "Capture on — mappings active" if checked else "Capture off — system gets the remote keys", 3000
            )
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Capture failed", str(exc))

    def apply_preset(self) -> None:
        preset_id = self.preset_combo.currentData()
        answer = QMessageBox.question(
            self,
            "Apply preset",
            "Replace all button mappings with this preset?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self.controller.apply_preset(preset_id)
        self.config = self.controller.config
        self.tab = "default"
        self._refresh_tab_labels()
        self.render_editor()
        self.refresh_preview()
        self.statusBar().showMessage("Preset applied", 2500)

    def import_config(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import configuration", "", "JSON files (*.json)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            self.controller.set_config(data)
            self.config = self.controller.config
            self.tab = "default"
            self.render_editor()
            self.refresh_preview()
            self.statusBar().showMessage("Configuration imported", 3000)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Import failed", str(exc))

    def export_config(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export configuration", "firetv-remote-mapper-config.json", "JSON files (*.json)"
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(self.config, handle, indent=2)
                handle.write("\n")
            self.statusBar().showMessage(f"Exported to {path}", 3000)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Export failed", str(exc))
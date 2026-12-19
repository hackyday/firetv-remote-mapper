"""Main window for Fire TV Remote Mapper."""
from __future__ import annotations

import copy
import json
import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStyle,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..buttons import BUTTON_BY_ID, KEY_INFO
from ..config import ACTION_TYPES, PRESETS, macro_lines, parse_macro_line
from ..controller import Controller
from ..platform_actions import DESTRUCTIVE_SYSTEM_ACTIONS
from .remote_widget import RemoteWidget

OS_KEYS = ("default", "linux", "windows", "macos")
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
TOOLTIPS = {
    "prime": "Prime Video",
    "netflix": "Netflix",
    "disney": "Disney+",
    "amazonmusic": "Amazon Music",
}


class MainWindow(QMainWindow):
    key_event = Signal(str, bool)
    log_event = Signal(str, str)
    action_event = Signal(str, object)

    def __init__(self, config_path: str | None = None):
        super().__init__()
        self.setWindowTitle("Fire TV Remote Mapper")
        self.resize(1140, 860)
        self.setMinimumSize(980, 760)
        self.setWindowIcon(self._make_icon())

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

        self._build_actions()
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

    # ------------------------------------------------------------------ icons
    @staticmethod
    def _make_icon() -> QIcon:
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setBrush(QColor("#25272b"))
        painter.setPen(QColor("#40444a"))
        painter.drawRoundedRect(2, 2, 60, 60, 14, 14)
        painter.setBrush(QColor("#d3d7dc"))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(22, 14, 20, 20)
        painter.drawEllipse(28, 38, 8, 8)
        painter.end()
        return QIcon(pixmap)

    @staticmethod
    def _dot_icon() -> QIcon:
        pixmap = QPixmap(16, 16)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setBrush(QColor("#3daee9"))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(4, 4, 8, 8)
        painter.end()
        return QIcon(pixmap)

    # ---------------------------------------------------------------- actions
    def _build_actions(self) -> None:
        style = self.style()

        self.capture_action = QAction(self._dot_icon(), "Capture", self)
        self.capture_action.setCheckable(True)
        self.capture_action.setToolTip(
            "While enabled the remote's buttons are intercepted and your mappings run instead"
        )
        self.capture_action.toggled.connect(self._on_capture_toggled)

        self.import_action = QAction(style.standardIcon(QStyle.SP_DialogOpenButton), "Import Configuration…", self)
        self.import_action.setShortcut("Ctrl+O")
        self.import_action.triggered.connect(self.import_config)

        self.export_action = QAction(style.standardIcon(QStyle.SP_DialogSaveButton), "Export Configuration…", self)
        self.export_action.setShortcut("Ctrl+E")
        self.export_action.triggered.connect(self.export_config)

        self.quit_action = QAction("Quit", self)
        self.quit_action.setShortcut("Ctrl+Q")
        self.quit_action.triggered.connect(self.close)

        self.apply_preset_action = QAction("Apply", self)
        self.apply_preset_action.triggered.connect(self.apply_preset)

        self.toolbar_import_action = QAction(self.import_action.icon(), "Import…", self)
        self.toolbar_import_action.triggered.connect(self.import_config)
        self.toolbar_export_action = QAction(self.export_action.icon(), "Export…", self)
        self.toolbar_export_action.triggered.connect(self.export_config)

        # menu bar
        mb = self.menuBar()
        file_menu = mb.addMenu("&File")
        file_menu.addAction(self.import_action)
        file_menu.addAction(self.export_action)
        file_menu.addSeparator()
        file_menu.addAction(self.quit_action)

        device_menu = mb.addMenu("&Device")
        device_menu.addAction(self.capture_action)
        device_menu.addSeparator()
        presets_menu = device_menu.addMenu("Preset")
        for preset in PRESETS:
            action = QAction(preset["label"], self)
            action.triggered.connect(lambda _checked=False, pid=preset["id"]: self.apply_preset(pid))
            presets_menu.addAction(action)

        help_menu = mb.addMenu("&Help")
        about_action = QAction("About Fire TV Remote Mapper", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

        # toolbar
        toolbar = QToolBar("Main", self)
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.addToolBar(Qt.TopToolBarArea, toolbar)
        toolbar.addAction(self.capture_action)
        toolbar.addSeparator()
        preset_label = QLabel(" Preset: ")
        toolbar.addWidget(preset_label)
        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(230)
        for preset in PRESETS:
            self.preset_combo.addItem(preset["label"], preset["id"])
        toolbar.addWidget(self.preset_combo)
        toolbar.addAction(self.apply_preset_action)
        toolbar.addSeparator()
        toolbar.addAction(self.toolbar_import_action)
        toolbar.addAction(self.toolbar_export_action)

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            "About Fire TV Remote Mapper",
            f"<b>Fire TV Remote Mapper {__version__}</b><br><br>"
            "Maps the 21 buttons of the Amazon Fire TV remote to keyboard shortcuts, applications, "
            "URLs, shell commands, system actions and macros, with separate mappings per operating system."
            f"<br><br>Configuration: <code>{self.controller.config_path}</code>",
        )

    # --------------------------------------------------------------------- ui
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_device_panel())

        right_splitter = QSplitter(Qt.Vertical)
        right_splitter.setChildrenCollapsible(False)
        right_splitter.addWidget(self._build_editor_panel())
        right_splitter.addWidget(self._build_activity_panel())
        right_splitter.setStretchFactor(0, 3)
        right_splitter.setStretchFactor(1, 2)
        right_splitter.setSizes([430, 340])
        splitter.addWidget(right_splitter)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([330, 810])
        layout.addWidget(splitter)

        sb = self.statusBar()
        self.status_device = QLabel()
        self.status_capture = QLabel()
        self.status_capture.setContentsMargins(0, 0, 16, 0)
        sb.addPermanentWidget(self.status_capture)
        sb.addPermanentWidget(self.status_device)

    def _build_device_panel(self) -> QWidget:
        panel = QWidget()
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(8)

        caption = QLabel("Amazon Fire TV Remote")
        font = caption.font()
        font.setBold(True)
        caption.setFont(font)
        caption.setAlignment(Qt.AlignHCenter)
        outer.addWidget(caption)

        self.remote = RemoteWidget()
        self.remote.clicked.connect(self.select_button)
        outer.addWidget(self.remote, 0, Qt.AlignHCenter)

        hint = QLabel("Click a button to configure it.")
        hint.setAlignment(Qt.AlignHCenter)
        hint.setForegroundRole(QPalette.PlaceholderText)
        outer.addWidget(hint)
        outer.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(panel)
        scroll.setMinimumWidth(330)
        return scroll

    def _build_editor_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 14, 20, 10)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(16)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.edit_title = QLabel()
        title_font = self.edit_title.font()
        title_font.setPointSizeF(title_font.pointSizeF() + 4)
        title_font.setBold(True)
        self.edit_title.setFont(title_font)
        self.edit_key = QLabel()
        key_font = QFont("DejaVu Sans Mono")
        key_font.setPointSizeF(max(7.5, self.edit_key.font().pointSizeF() - 1.5))
        self.edit_key.setFont(key_font)
        self.edit_key.setForegroundRole(QPalette.PlaceholderText)
        titles.addWidget(self.edit_title)
        titles.addWidget(self.edit_key)
        header.addLayout(titles)
        header.addStretch(1)

        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(True)
        for key in OS_KEYS:
            self.tabs.addTab(OS_LABELS[key])
        self.tabs.currentChanged.connect(self._on_tab_changed)
        header.addWidget(self.tabs, 0, Qt.AlignBottom)
        layout.addLayout(header)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        layout.addWidget(line)

        self.inherit_row = QWidget()
        inherit_layout = QHBoxLayout(self.inherit_row)
        inherit_layout.setContentsMargins(0, 2, 0, 2)
        self.inherit_label = QLabel()
        self.inherit_label.setWordWrap(True)
        inherit_layout.addWidget(self.inherit_label, 1)
        self.override_btn = QPushButton()
        self.override_btn.clicked.connect(self._create_override)
        inherit_layout.addWidget(self.override_btn)
        layout.addWidget(self.inherit_row)

        self.form_host = QWidget()
        self.form_layout = QFormLayout(self.form_host)
        self.form_layout.setContentsMargins(0, 4, 6, 4)
        self.form_layout.setHorizontalSpacing(16)
        self.form_layout.setVerticalSpacing(10)
        self.form_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.form_layout.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.form_layout.setRowWrapPolicy(QFormLayout.DontWrapRows)

        self.form_scroll = QScrollArea()
        self.form_scroll.setWidgetResizable(True)
        self.form_scroll.setFrameShape(QFrame.NoFrame)
        self.form_scroll.setWidget(self.form_host)
        self.form_scroll.viewport().setAutoFillBackground(False)
        layout.addWidget(self.form_scroll, 1)

        line2 = QFrame()
        line2.setFrameShape(QFrame.HLine)
        line2.setFrameShadow(QFrame.Sunken)
        layout.addWidget(line2)

        self.preview_label = QLabel("Result")
        preview_font = self.preview_label.font()
        preview_font.setBold(True)
        self.preview_label.setFont(preview_font)
        layout.addWidget(self.preview_label)

        self.preview_edit = QPlainTextEdit()
        self.preview_edit.setReadOnly(True)
        self.preview_edit.setFixedHeight(62)
        self.preview_edit.setFont(key_font)
        layout.addWidget(self.preview_edit)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.preview_btn = QPushButton("Preview")
        self.preview_btn.clicked.connect(self.refresh_preview)
        self.run_now_btn = QPushButton("Run Now")
        self.run_now_btn.clicked.connect(self.run_now)
        self.run_note = QLabel()
        self.run_note.setForegroundRole(QPalette.PlaceholderText)
        buttons.addWidget(self.preview_btn)
        buttons.addWidget(self.run_now_btn)
        buttons.addSpacing(6)
        buttons.addWidget(self.run_note, 1)
        layout.addLayout(buttons)

        return panel

    def _build_activity_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 6, 20, 12)
        layout.setSpacing(6)

        head = QHBoxLayout()
        title = QLabel("Activity")
        head_font = title.font()
        head_font.setBold(True)
        title.setFont(head_font)
        head.addWidget(title)
        head.addStretch(1)
        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self.clear_log)
        head.addWidget(clear_btn)
        layout.addLayout(head)

        self.log_table = QTableWidget(0, 3)
        self.log_table.setHorizontalHeaderLabels(["Time", "Type", "Message"])
        self.log_table.verticalHeader().setVisible(False)
        self.log_table.verticalHeader().setDefaultSectionSize(22)
        self.log_table.setShowGrid(False)
        self.log_table.setAlternatingRowColors(True)
        self.log_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.log_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.log_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.log_table.setFocusPolicy(Qt.NoFocus)
        header_view = self.log_table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.Fixed)
        header_view.setSectionResizeMode(1, QHeaderView.Fixed)
        header_view.setSectionResizeMode(2, QHeaderView.Stretch)
        self.log_table.setColumnWidth(0, 72)
        self.log_table.setColumnWidth(1, 76)
        layout.addWidget(self.log_table, 1)
        return panel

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

    # ---------------------------------------------------------------- status
    def update_status(self, status: dict) -> None:
        connected = bool(status.get("connected"))
        note = status.get("note") or ""
        devices = status.get("devices") or []
        if connected:
            device_text = "Connected"
            if devices:
                device_text += f" ({', '.join(devices)})"
            self.status_device.setToolTip(note or "Remote connected")
        else:
            device_text = "Remote not found"
            self.status_device.setToolTip(note or "Pair and connect the remote over Bluetooth")
        if "permission" in note.lower():
            device_text = "Remote needs permissions"
            self.status_device.setToolTip(note)
        self.status_device.setText(device_text)

        capture = bool(status.get("capture"))
        self.status_capture.setText("Capture: on" if capture else "Capture: off")
        self.status_capture.setToolTip(
            "Remote buttons are intercepted and your mappings run" if capture
            else "Remote buttons behave normally"
        )
        self.capture_action.blockSignals(True)
        self.capture_action.setChecked(capture)
        self.capture_action.blockSignals(False)

    # ------------------------------------------------------------------ events
    def _on_key(self, button: str, pressed: bool) -> None:
        self.remote.set_pressed(button, pressed)
        if pressed:
            self._append_log("key", f"Pressed {self._button_label(button)}")

    def _on_log(self, level: str, message: str) -> None:
        self._append_log(level, message)

    def _on_action(self, button, result: dict) -> None:
        label = self._button_label(button) if button else "Action"
        lines = "; ".join(result.get("lines") or [])
        if result.get("ok"):
            self._append_log("action", f"{label}: {lines or 'done'}")
            self.statusBar().showMessage(f"{label}: done", 2500)
        else:
            self._append_log("error", f"{label} failed: {result.get('error') or 'error'}")
            self.statusBar().showMessage(f"{label}: failed", 4000)

    @staticmethod
    def _button_label(button: str | None) -> str:
        if button is None:
            return "Action"
        meta = BUTTON_BY_ID.get(button)
        return meta["label"] if meta else str(button)

    def _append_log(self, level: str, message: str) -> None:
        type_names = {
            "key": "Button",
            "action": "Action",
            "info": "Info",
            "warn": "Warning",
            "error": "Error",
        }
        row = 0
        self.log_table.insertRow(row)
        items = [
            time.strftime("%H:%M:%S"),
            type_names.get(level, level),
            message,
        ]
        for column, text in enumerate(items):
            item = QTableWidgetItem(text)
            item.setToolTip(message)
            self.log_table.setItem(row, column, item)
        while self.log_table.rowCount() > 200:
            self.log_table.removeRow(self.log_table.rowCount() - 1)

    def clear_log(self) -> None:
        self.log_table.setRowCount(0)

    # ----------------------------------------------------------------- mapping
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

    def _refresh_tabs(self) -> None:
        entry = self._entry()
        for index, key in enumerate(OS_KEYS):
            label = OS_LABELS[key]
            if key == self.platform:
                label += " (this PC)"
            if key != "default" and entry.get(key):
                label += " •"
            self.tabs.setTabText(index, label)
            if key == self.platform:
                self.tabs.setTabToolTip(index, f"{OS_LABELS[key]} — this computer")
            elif key == "default":
                self.tabs.setTabToolTip(index, "Default action, inherited by every system without an override")
            else:
                self.tabs.setTabToolTip(index, f"{OS_LABELS[key]} override")
        if self.tabs.currentIndex() != OS_KEYS.index(self.tab):
            self.tabs.blockSignals(True)
            self.tabs.setCurrentIndex(OS_KEYS.index(self.tab))
            self.tabs.blockSignals(False)

    def _on_tab_changed(self, index: int) -> None:
        if index < 0:
            return
        self.tab = OS_KEYS[index]
        self.render_editor()
        self.refresh_preview()

    def select_button(self, button: str) -> None:
        self.button = button
        self.remote.set_selected(button)
        self.render_editor()
        self.refresh_preview()

    # ------------------------------------------------------------------ editor
    def render_editor(self) -> None:
        self.edit_title.setText(self._button_label(self.button))
        self.edit_key.setText(KEY_INFO.get(self.button, ""))
        self.remote.set_selected(self.button)

        entry = self._entry()
        action = self._current_action()
        self._refresh_tabs()

        if self.tab != "default" and action is None:
            self.inherit_row.show()
            self.inherit_label.setText(
                f"This button uses the Default action on {OS_LABELS[self.tab]}."
            )
            self.override_btn.setText(f"Customize for {OS_LABELS[self.tab]}…")
            self.override_btn.show()
            self.form_scroll.hide()
            return

        self.inherit_row.hide()
        self.form_scroll.show()
        self._render_action(action if action is not None else entry["default"])

    def _clear_form(self) -> None:
        while self.form_layout.count():
            item = self.form_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.blockSignals(True)
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
            elif item.layout() is not None:
                self._clear_sub_layout(item.layout())

    def _clear_sub_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.blockSignals(True)
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _render_action(self, action: dict) -> None:
        self._clear_form()

        type_combo = QComboBox()
        for spec in ACTION_TYPES:
            type_combo.addItem(spec["label"], spec["type"])
        index = type_combo.findData(action.get("type", "none"))
        if index >= 0:
            type_combo.setCurrentIndex(index)
        type_combo.currentIndexChanged.connect(
            lambda _index, action=action, combo=type_combo: self._on_type_changed(action, combo)
        )
        self.form_layout.addRow("Action", type_combo)

        spec = next((s for s in ACTION_TYPES if s["type"] == action.get("type")), None)
        if spec is None:
            return
        for field in spec.get("fields", []):
            widget = self._make_field_widget(field, action)
            if field.get("hint"):
                widget.setToolTip(field["hint"])
            self.form_layout.addRow(field.get("label", field["name"]), widget)

        note = QLabel(
            "Changes are saved automatically. Use the tabs above to give each operating system its own action."
        )
        note.setWordWrap(True)
        note.setForegroundRole(QPalette.PlaceholderText)
        self.form_layout.addRow(note)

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
            widget.setFixedHeight(72)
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
            widget.setFixedHeight(104)
            mono = QFont("DejaVu Sans Mono")
            mono.setPointSizeF(max(7.5, widget.font().pointSizeF() - 1.0))
            widget.setFont(mono)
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

    # -------------------------------------------------------------------- save
    def _do_save(self) -> None:
        try:
            self.controller.save()
            self.statusBar().showMessage("Saved", 1500)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Save failed", str(exc))

    # ----------------------------------------------------------------- preview
    def refresh_preview(self) -> None:
        entry = self._entry()
        action = self._current_action()
        platform = self.platform if self.tab == "default" else self.tab
        inherited = False
        if action is None:
            action = entry["default"]
            inherited = True
        result = self.controller.preview(action, self.button, platform)
        label = f"Result — {OS_LABELS.get(platform, platform)}"
        if inherited:
            label += " (default action)"
        self.preview_label.setText(label)
        self.preview_edit.setPlainText("\n".join(result.get("lines") or ["Do nothing"]))
        if platform == self.platform:
            self.run_note.setText(f"Runs on this {OS_LABELS.get(self.platform, self.platform)} computer")
        else:
            self.run_note.setText(
                f"Preview for {OS_LABELS.get(platform, platform)}; Run Now executes on this "
                f"{OS_LABELS.get(self.platform, self.platform)} computer"
            )

    def run_now(self) -> None:
        action = self._current_action()
        if action is None:
            QMessageBox.information(self, "No override", "Edit the Default tab or customize this system first.")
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
                "Capture on — mappings active" if checked else "Capture off — remote behaves normally", 3000
            )
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Capture failed", str(exc))

    def apply_preset(self, preset_id: str | None = None) -> None:
        if not isinstance(preset_id, str):
            preset_id = self.preset_combo.currentData()
        answer = QMessageBox.question(
            self,
            "Apply Preset",
            "Replace all button mappings with this preset?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self.controller.apply_preset(preset_id)
        self.config = self.controller.config
        self.tab = "default"
        self.render_editor()
        self.refresh_preview()
        self.statusBar().showMessage("Preset applied", 2500)

    def import_config(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Configuration", "", "JSON files (*.json)")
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
            self, "Export Configuration", "firetv-remote-mapper-config.json", "JSON files (*.json)"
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
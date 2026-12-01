"""Add / edit one DWG map (name and path)."""

from pathlib import Path

from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QLabel
from qfluentwidgets import LineEdit, PushButton

from xaydungso.domain.maps import clean_name, clean_path
from xaydungso.presentation.card_dialog import CardDialog
from xaydungso.presentation.icons import Icon
from xaydungso.presentation.theme import COLORS


class MapDialog(CardDialog):
    def __init__(self, item=None, parent=None):
        super().__init__(
            "Sửa bản đồ" if item else "Thêm bản đồ",
            Icon.EDIT if item else Icon.ADD,
            subtitle="Ứng dụng chỉ lưu đường dẫn, không sao chép file DWG",
            size=(640, 340),
            sheet='QLabel[role="field"] { font-weight: 600; }',
            parent=parent,
        )
        self.body.addWidget(self._field("File bản đồ DWG"))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.path = LineEdit(self)
        self.path.setMinimumHeight(34)
        self.path.setPlaceholderText(r"VD: D:\BanDo\To_ban_do_12.dwg")
        self.browse_button = PushButton(Icon.FOLDER, "Chọn file", self)
        row.addWidget(self.path, 1)
        row.addWidget(self.browse_button)
        self.body.addLayout(row)
        self.body.addWidget(self._field("Tên bản đồ"))
        self.name = LineEdit(self)
        self.name.setMinimumHeight(34)
        self.name.setPlaceholderText("Mặc định lấy theo tên file")
        self.body.addWidget(self.name)
        self.body.addStretch()
        self.suggested = ""
        if item:
            # A moved file keeps the name the user gave the map.
            self.path.setText(item.path)
            self.name.setText(item.name)
        else:
            self.path.textChanged.connect(self._suggest_name)
        self.browse_button.clicked.connect(self._browse)

    @staticmethod
    def _field(text):
        label = QLabel(f"{text} <span style='color:{COLORS['error']}'>*</span>")
        label.setProperty("role", "field")
        return label

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn file bản đồ", self.path.text(), "Bản vẽ AutoCAD (*.dwg)"
        )
        if path:
            self.path.setText(str(Path(path)))  # Windows separators.

    def _suggest_name(self, text):
        # Replace only our own suggestion, never a name the user typed.
        if self.name.text() in ("", self.suggested):
            self.suggested = Path(text.strip().strip('"')).stem
            self.name.setText(self.suggested)

    def value(self):
        path = clean_path(self.path.text())
        return clean_name(self.name.text()), path

"""User preferences and validation, independent of UI and storage details."""

import os
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Protocol

from xaydungso.domain.records import ValidationError

LEGACY_TEMPLATE = Path("docs/modules/excel/templates/so_theo_doi.xlsx")


@dataclass(frozen=True)
class Preferences:
    excel_file: str = ""
    telegram_token: str = field(default="", repr=False)
    telegram_chat_id: str = ""
    excel_policy: str = "merge"
    # X hides the window to the tray (True) or quits the app (False).
    close_to_tray: bool = True


class PreferencesStore(Protocol):
    def load(self) -> Preferences: ...
    def save(self, value: Preferences) -> None: ...


class Settings:
    def __init__(
        self,
        store: PreferencesStore,
        directory: Path,
        template: Path,
        telegram_checker=None,
        telegram_tester=None,
        telegram_finder=None,
    ):
        self.store = store
        self.directory = directory.resolve()
        self.template = template.resolve()
        self.telegram_checker = telegram_checker
        self.telegram_tester = telegram_tester
        self.telegram_finder = telegram_finder

    def test_telegram(self, token, chat_id):
        if self.telegram_tester is None:
            raise ValidationError("Không có kết nối gửi thử Telegram.")
        self.telegram_tester(token.strip(), chat_id.strip())
        return "Telegram đã chấp nhận tin nhắn kiểm tra. Hãy kiểm tra cuộc trò chuyện nhận tin. Cài đặt chưa được lưu tự động."

    def find_telegram_chat(self, token):
        """Chat ID to fill in from the bot's recent messages; nothing is saved."""
        if self.telegram_finder is None:
            raise ValidationError("Không có kết nối Telegram để lấy Chat ID.")
        if not token.strip():
            raise ValidationError("Nhập Bot Token trước khi lấy Chat ID.")
        return self.telegram_finder(token.strip())

    def check_telegram(self, token, chat_id):
        if self.telegram_checker is None:
            raise ValidationError("Không có kết nối kiểm tra Telegram.")
        return self.telegram_checker(token.strip(), chat_id.strip())

    def load(self) -> Preferences:
        value = self.store.load()
        # The default workbook moved out of docs/modules/excel/templates/ on
        # 02/12/2026; follow it when settings still name its old place.
        moved = self.template.parents[1] / LEGACY_TEMPLATE
        stored = value.excel_file
        if (
            stored
            and os.path.normcase(os.path.abspath(stored)) == os.path.normcase(moved)
            and not Path(stored).exists()
        ):
            value = replace(value, excel_file=str(self.template))
        return replace(value, excel_policy="merge")

    def export_path(self, value: Preferences) -> Path:
        return Path(value.excel_file) if value.excel_file else self.template

    def save(self, value: Preferences) -> Preferences:
        token, chat = value.telegram_token.strip(), value.telegram_chat_id.strip()
        if bool(token) != bool(chat):
            raise ValidationError("Nhập đủ Bot Token và Chat ID, hoặc để trống cả hai.")
        filename = value.excel_file.strip() or str(self.template)
        if filename:
            path = Path(filename).expanduser()
            if (
                not path.is_absolute()
                or not path.is_file()
                or path.suffix.lower() != ".xlsx"
            ):
                raise ValidationError(
                    "Chọn một file Excel .xlsx có sẵn, có đường dẫn đầy đủ."
                )
            if path.is_symlink():
                raise ValidationError(
                    "Chọn đường dẫn file Excel trực tiếp, không dùng liên kết."
                )
            filename = str(path.resolve())
        value = Preferences(filename, token, chat, "merge", value.close_to_tray)
        self.store.save(value)
        return value

    def set_close_to_tray(self, enabled: bool) -> Preferences:
        """Only this switch, applied at once (no "Lưu")."""
        value = replace(self.store.load(), close_to_tray=bool(enabled))
        self.store.save(value)
        return value

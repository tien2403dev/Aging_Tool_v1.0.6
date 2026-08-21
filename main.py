import os
import sys

from pathlib import Path

from PyQt5.QtWidgets import QApplication

from database.schema import initialize_database
from ui.main_window import MainWindow


PROJECT_ROOT = Path(__file__).resolve().parent


def get_database_path() -> Path:
    """
    Khi triển khai thật, launcher sẽ truyền AGING_DB_PATH
    là đường dẫn database dùng chung trên ổ mạng.

    Khi development, database nằm trong folder database.
    """

    configured_path = os.environ.get(
        "AGING_DB_PATH"
    )

    if configured_path:
        return Path(configured_path)

    return (
        PROJECT_ROOT
        / "database"
        / "aging_monitoring.db"
    )


def main() -> None:
    database_path = get_database_path()

    # Chạy nhanh, chỉ tạo/kiểm tra table nếu cần.
    # Không import openpyxl hoặc đọc dữ liệu tại đây.
    initialize_database(database_path)

    app = QApplication(sys.argv)

    window = MainWindow(
        database_path=database_path
    )

    # window.show()
    window.showMaximized()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
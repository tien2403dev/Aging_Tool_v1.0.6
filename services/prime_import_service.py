from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Union

from repositories.import_lock_repository import (
    ImportLockRepository,
)
from repositories.prime_repository import PrimeRepository
from services.import_lock_heartbeat import (
    ImportLockHeartbeat,
)
from services.prime_excel_reader import PrimeExcelReader


@dataclass
class PrimeImportResult:
    file_name: str
    imported_row_count: int
    deleted_row_count: int
    imported_dates: list[str]


class PrimeImportService:
    """
    Điều phối toàn bộ import PRIME.

    Không chứa PyQt UI code.
    Không truy vấn SQL trực tiếp.
    """

    def __init__(
        self,
        database_path: Union[str, Path],
    ):
        self.database_path = Path(database_path)

        self.lock_repository = ImportLockRepository(
            self.database_path
        )

        self.prime_repository = PrimeRepository(
            self.database_path
        )

        self.excel_reader = PrimeExcelReader()

    def import_file(
        self,
        excel_path: Union[str, Path],
    ) -> PrimeImportResult:
        """
        Import PRIME an toàn theo thứ tự:

        1. Chiếm global import lock.
        2. Đọc và validate toàn bộ Excel vào staging local.
        3. Transaction: xóa DATE cũ và insert dữ liệu mới.
        4. Dọn staging và release lock trong mọi trường hợp.
        """

        excel_path = Path(excel_path)

        lock_info = None
        heartbeat = None
        stage_result = None

        try:
            lock_info = self.lock_repository.acquire_lock(
                import_type="PRIME",
                file_name=excel_path.name,
            )

            heartbeat = ImportLockHeartbeat(
                lock_repository=self.lock_repository,
                batch_id=lock_info.batch_id,
            )

            heartbeat.start()

            # Nếu có dòng lỗi, hàm này raise exception.
            # Database chính chưa bị sửa.
            stage_result = self.excel_reader.stage_file(
                excel_path
            )

            replace_result = (
                self.prime_repository.replace_from_staging(
                    staging_database_path=(
                        stage_result.staging_database_path
                    ),
                    business_dates=(
                        stage_result.business_dates
                    ),
                )
            )

            return PrimeImportResult(
                file_name=excel_path.name,
                imported_row_count=(
                    replace_result.inserted_row_count
                ),
                deleted_row_count=(
                    replace_result.deleted_row_count
                ),
                imported_dates=(
                    replace_result.replaced_dates
                ),
            )

        finally:
            # Dù import thành công hay lỗi vẫn phải dọn file staging.
            if stage_result is not None:
                self.excel_reader.delete_staging_database(
                    stage_result.staging_database_path
                )

            # Dừng heartbeat trước khi release lock.
            if heartbeat is not None:
                heartbeat.stop()

            # Chỉ release đúng lock của batch hiện tại.
            if lock_info is not None:
                self.lock_repository.release_lock(
                    lock_info.batch_id
                )
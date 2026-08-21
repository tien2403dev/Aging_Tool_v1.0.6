from __future__ import annotations

import sqlite3

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Union

from database.connection import create_connection
from repositories.filter_option_cache_repository import (
    FilterOptionCacheRepository,
)

INSERT_BATCH_SIZE = 5_000
DELETE_DATE_BATCH_SIZE = 500


@dataclass
class PrimeReplaceResult:
    deleted_row_count: int
    inserted_row_count: int
    replaced_dates: list[str]


class PrimeRepository:
    """
    Chỉ phụ trách thao tác với bảng prime_data.

    Không đọc Excel.
    Không chứa logic UI.
    """

    def __init__(
        self,
        database_path: Union[str, Path],
    ):
        self.database_path = database_path

    def replace_from_staging(
        self,
        staging_database_path: Union[str, Path],
        business_dates: Iterable[str],
    ) -> PrimeReplaceResult:
        """
        Xóa dữ liệu PRIME cũ của các DATE trong file,
        sau đó insert toàn bộ dữ liệu đã validate từ staging database.

        Toàn bộ thao tác chạy trong một transaction.
        Có lỗi ở bất kỳ bước nào thì rollback.
        """

        replaced_dates = sorted(set(business_dates))

        if not replaced_dates:
            raise ValueError(
                "Không có DATE nào để import"
            )

        main_connection = create_connection(
            self.database_path
        )

        staging_connection = sqlite3.connect(
            str(staging_database_path)
        )

        try:
            main_connection.execute("BEGIN IMMEDIATE")

            filter_cache_repository = (
                FilterOptionCacheRepository()
            )

            filter_cache_repository.remove_prime_for_dates(
                main_connection=main_connection,
                business_dates=replaced_dates,
            )

            deleted_row_count = self._delete_existing_dates(
                connection=main_connection,
                business_dates=replaced_dates,
            )

            inserted_row_count = self._insert_staging_data(
                main_connection=main_connection,
                staging_connection=staging_connection,
            )

            self._sync_tiers_from_existing_cum(
                connection=main_connection,
                business_dates=replaced_dates,
            )
            filter_cache_repository.add_prime_from_staging(
                main_connection=main_connection,
                staging_connection=staging_connection,
            )

            filter_cache_repository.finalize(
                main_connection=main_connection
            )

            main_connection.commit()

            return PrimeReplaceResult(
                deleted_row_count=deleted_row_count,
                inserted_row_count=inserted_row_count,
                replaced_dates=replaced_dates,
            )

        except Exception:
            if main_connection.in_transaction:
                main_connection.rollback()

            raise

        finally:
            staging_connection.close()
            main_connection.close()

    def _delete_existing_dates(
        self,
        connection: sqlite3.Connection,
        business_dates: list[str],
    ) -> int:
        """
        SQLite có giới hạn số parameter trong một câu SQL.

        Vì vậy DATE được chia thành từng batch nhỏ,
        nhưng vẫn nằm trong cùng một transaction.
        """

        deleted_row_count = 0

        for date_batch in self._chunks(
            business_dates,
            DELETE_DATE_BATCH_SIZE,
        ):
            placeholders = ", ".join(
                "?"
                for _ in date_batch
            )

            cursor = connection.execute(
                f"""
                DELETE FROM prime_data
                WHERE DATE IN ({placeholders})
                """,
                date_batch,
            )

            deleted_row_count += cursor.rowcount

        return deleted_row_count

    def _insert_staging_data(
        self,
        main_connection: sqlite3.Connection,
        staging_connection: sqlite3.Connection,
    ) -> int:
        """
        Đọc staging từng batch và insert vào database chính.

        Không load toàn bộ staging data vào RAM.
        Không truyền QTY vì prime_data tự dùng DEFAULT 1.
        """

        staging_cursor = staging_connection.execute(
            """
            SELECT
                DATE,
                TIME,
                PARTNO,
                LOTNO,
                INTERFACE,
                RESULT,
                SCRAPCODE,
                EQP,
                Chamber,
                Slot,
                MODEL
            FROM staging_prime_data
            """
        )

        inserted_row_count = 0

        while True:
            rows = staging_cursor.fetchmany(
                INSERT_BATCH_SIZE
            )

            if not rows:
                break

            main_connection.executemany(
                """
                INSERT INTO prime_data (
                    DATE,
                    TIME,
                    PARTNO,
                    LOTNO,
                    INTERFACE,
                    RESULT,
                    SCRAPCODE,
                    EQP,
                    Chamber,
                    Slot,
                    MODEL
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )

            inserted_row_count += len(rows)

        return inserted_row_count

    def _sync_tiers_from_existing_cum(
        self,
        connection: sqlite3.Connection,
        business_dates: list[str],
    ) -> None:
        """Khôi phục Tier nếu PRIME được import lại sau CUM cùng ngày."""

        for date_batch in self._chunks(
            business_dates,
            DELETE_DATE_BATCH_SIZE,
        ):
            placeholders = ", ".join("?" for _ in date_batch)

            connection.execute(
                f"""
                UPDATE prime_data AS prime
                SET TIER = (
                    SELECT cum.TIER
                    FROM cum_data AS cum
                    WHERE cum.DATE = prime.DATE
                      AND cum.LOTID = prime.LOTNO
                    LIMIT 1
                )
                WHERE prime.DATE IN ({placeholders})
                """,
                date_batch,
            )

    @staticmethod
    def _chunks(
        values: list[str],
        chunk_size: int,
    ):
        for start_index in range(
            0,
            len(values),
            chunk_size,
        ):
            yield values[
                start_index:
                start_index + chunk_size
            ]

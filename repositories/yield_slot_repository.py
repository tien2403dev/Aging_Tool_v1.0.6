from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Union

from database.connection import create_connection


@dataclass
class YieldSlotDayRow:
    """Một dòng PRIME theo ngày và 120 slot của chamber."""

    date: str
    in_qty: int
    pass_qty: int
    fail_qty: int
    yield_percent: float | None
    fail_qty_by_slot: dict[int, int]


@dataclass
class YieldSlotResult:
    """Kết quả tổng hợp của tab Yield Slot."""

    date_from: str
    date_to: str
    eqp: str
    chamber: int
    slots: list[int]
    rows: list[YieldSlotDayRow]

@dataclass
class YieldSlotScrapRow:
    """Một dòng tổng hợp PRIME của một Slot."""

    slot: int
    in_qty: int
    pass_qty: int
    fail_qty: int
    yield_percent: float | None
    scrap_qty_by_code: dict[str, int]


@dataclass
class YieldSlotScrapResult:
    """Kết quả bảng PRIME Yield Slot theo Scrapcode."""

    date_from: str
    date_to: str
    eqp: str
    chamber: int
    scrap_codes: list[str]
    rows: list[YieldSlotScrapRow]


@dataclass
class YieldSlotPageResult:
    """Toàn bộ dữ liệu cần hiển thị trong tab Yield Slot."""

    daily: YieldSlotResult
    scrap: YieldSlotScrapResult

class YieldSlotRepository:
    """Truy vấn PRIME đã tổng hợp cho tab Yield Slot."""

    def __init__(
        self,
        database_path: Union[str, Path],
    ):
        self.database_path = Path(database_path)

    def get_yield_slot_page(
            self,
            date_from: str,
            date_to: str,
            eqp: str,
            chamber: int,
            tiers: list[str | None],
    ) -> YieldSlotPageResult:
        """
        Tải đồng thời bảng Daily và bảng Slot by Scrapcode.

        Chỉ thực hiện một lượt quét dữ liệu PRIME đã lọc.
        Bộ lọc Scrap code không được sử dụng trong truy vấn này.
        """

        if not eqp:
            raise ValueError("Vui lòng chọn EQP.")

        if chamber not in (1, 2):
            raise ValueError(
                "Vui lòng chọn Chamber 1 hoặc 2."
            )

        dates = self._build_date_range(
            date_from,
            date_to,
        )

        slots = list(
            range(1, 121)
            if chamber == 1
            else range(121, 241)
        )

        tier_sql, tier_params = (
            self._build_tier_filter(
                column_name="TIER",
                tiers=tiers,
            )
        )

        connection = create_connection(
            self.database_path
        )

        try:
            grouped_rows = connection.execute(
                f"""
                SELECT
                    DATE AS data_date,
                    Slot AS slot_no,

                    CASE
                        WHEN RESULT = 'FAIL'
                         AND NULLIF(
                             TRIM(SCRAPCODE),
                             ''
                         ) IS NOT NULL
                        THEN TRIM(SCRAPCODE)
                        ELSE NULL
                    END AS scrap_code,

                    COUNT(*) AS in_qty,

                    SUM(
                        CASE
                            WHEN RESULT = 'PASS'
                            THEN 1
                            ELSE 0
                        END
                    ) AS pass_qty,

                    SUM(
                        CASE
                            WHEN RESULT = 'FAIL'
                            THEN 1
                            ELSE 0
                        END
                    ) AS fail_qty

                FROM prime_data

                WHERE EQP = ?
                  AND Chamber = ?
                  AND DATE BETWEEN ? AND ?
                  {tier_sql}

                GROUP BY
                    DATE,
                    Slot,
                    scrap_code

                ORDER BY
                    DATE,
                    Slot,
                    scrap_code
                """,
                [
                    eqp,
                    chamber,
                    date_from,
                    date_to,
                    *tier_params,
                ],
            ).fetchall()

        finally:
            connection.close()

        # Dữ liệu cho bảng Daily Prime Yield by Slot.
        by_date = {
            data_date: {
                "in_qty": 0,
                "pass_qty": 0,
                "fail_qty": 0,
                "fail_qty_by_slot": {},
            }
            for data_date in dates
        }

        # Dữ liệu cho bảng Prime Yield Slot by Scrapcode.
        by_slot = {
            slot_no: {
                "in_qty": 0,
                "pass_qty": 0,
                "fail_qty": 0,
                "scrap_qty_by_code": {},
            }
            for slot_no in slots
        }

        scrap_code_set: set[str] = set()

        for grouped_row in grouped_rows:
            data_date = str(
                grouped_row["data_date"]
            )

            slot_no = int(
                grouped_row["slot_no"]
            )

            scrap_code = (
                str(grouped_row["scrap_code"])
                if grouped_row["scrap_code"]
                   is not None
                else None
            )

            in_qty = int(
                grouped_row["in_qty"] or 0
            )

            pass_qty = int(
                grouped_row["pass_qty"] or 0
            )

            fail_qty = int(
                grouped_row["fail_qty"] or 0
            )

            # Tổng hợp bảng Daily.
            day_summary = by_date[data_date]

            day_summary["in_qty"] += in_qty
            day_summary["pass_qty"] += pass_qty
            day_summary["fail_qty"] += fail_qty

            if fail_qty > 0:
                current_slot_fail = (
                    day_summary[
                        "fail_qty_by_slot"
                    ].get(slot_no, 0)
                )

                day_summary[
                    "fail_qty_by_slot"
                ][slot_no] = (
                        current_slot_fail
                        + fail_qty
                )

            # Tổng hợp bảng theo Slot.
            slot_summary = by_slot[slot_no]

            slot_summary["in_qty"] += in_qty
            slot_summary["pass_qty"] += pass_qty
            slot_summary["fail_qty"] += fail_qty

            if (
                    scrap_code is not None
                    and fail_qty > 0
            ):
                scrap_code_set.add(
                    scrap_code
                )

                current_scrap_qty = (
                    slot_summary[
                        "scrap_qty_by_code"
                    ].get(scrap_code, 0)
                )

                slot_summary[
                    "scrap_qty_by_code"
                ][scrap_code] = (
                        current_scrap_qty
                        + fail_qty
                )

        daily_rows = []

        for data_date in dates:
            day_summary = by_date[data_date]

            in_qty = int(
                day_summary["in_qty"]
            )

            pass_qty = int(
                day_summary["pass_qty"]
            )

            yield_percent = (
                pass_qty / in_qty * 100
                if in_qty > 0
                else None
            )

            daily_rows.append(
                YieldSlotDayRow(
                    date=data_date,
                    in_qty=in_qty,
                    pass_qty=pass_qty,
                    fail_qty=int(
                        day_summary["fail_qty"]
                    ),
                    yield_percent=yield_percent,
                    fail_qty_by_slot=dict(
                        day_summary[
                            "fail_qty_by_slot"
                        ]
                    ),
                )
            )

        def scrap_sort_key(
                scrap_code: str,
        ) -> tuple:
            """Sắp xếp mã số trước, mã chữ sau."""

            if scrap_code.isdigit():
                return (
                    0,
                    int(scrap_code),
                )

            return (
                1,
                scrap_code.casefold(),
            )

        scrap_codes = sorted(
            scrap_code_set,
            key=scrap_sort_key,
        )

        scrap_rows = []

        for slot_no in slots:
            slot_summary = by_slot[slot_no]

            in_qty = int(
                slot_summary["in_qty"]
            )

            pass_qty = int(
                slot_summary["pass_qty"]
            )

            yield_percent = (
                pass_qty / in_qty * 100
                if in_qty > 0
                else None
            )

            scrap_rows.append(
                YieldSlotScrapRow(
                    slot=slot_no,
                    in_qty=in_qty,
                    pass_qty=pass_qty,
                    fail_qty=int(
                        slot_summary["fail_qty"]
                    ),
                    yield_percent=yield_percent,
                    scrap_qty_by_code=dict(
                        slot_summary[
                            "scrap_qty_by_code"
                        ]
                    ),
                )
            )

        daily_result = YieldSlotResult(
            date_from=date_from,
            date_to=date_to,
            eqp=eqp,
            chamber=chamber,
            slots=slots,
            rows=daily_rows,
        )

        scrap_result = YieldSlotScrapResult(
            date_from=date_from,
            date_to=date_to,
            eqp=eqp,
            chamber=chamber,
            scrap_codes=scrap_codes,
            rows=scrap_rows,
        )

        return YieldSlotPageResult(
            daily=daily_result,
            scrap=scrap_result,
        )

    @staticmethod
    def _build_date_range(
        date_from: str,
        date_to: str,
    ) -> list[str]:
        """Tạo đủ mọi ngày trong khoảng lọc."""

        try:
            start_date = datetime.strptime(
                date_from,
                "%Y%m%d",
            ).date()

            end_date = datetime.strptime(
                date_to,
                "%Y%m%d",
            ).date()

        except ValueError as error:
            raise ValueError(
                "Ngày lọc phải có định dạng yyyyMMdd."
            ) from error

        if start_date > end_date:
            raise ValueError(
                "Date From không được lớn hơn Date To."
            )

        day_count = (
            end_date - start_date
        ).days + 1

        return [
            (
                start_date
                + timedelta(days=offset)
            ).strftime("%Y%m%d")
            for offset in range(day_count)
        ]

    @staticmethod
    def _build_tier_filter(
        column_name: str,
        tiers: list[str | None],
    ) -> tuple[str, list[str]]:
        """Tạo điều kiện Tier, hỗ trợ cả Tier NULL."""

        normal_tiers = [
            str(tier)
            for tier in tiers
            if tier is not None
        ]

        include_null = any(
            tier is None
            for tier in tiers
        )

        conditions = []
        parameters: list[str] = []

        if normal_tiers:
            placeholders = ", ".join(
                "?"
                for _ in normal_tiers
            )

            conditions.append(
                f"{column_name} IN ({placeholders})"
            )

            parameters.extend(
                normal_tiers
            )

        if include_null:
            conditions.append(
                f"{column_name} IS NULL"
            )

        # Không chọn Tier nào thì không trả dữ liệu.
        if not conditions:
            return "AND 0 = 1", []

        return (
            f"AND ({' OR '.join(conditions)})",
            parameters,
        )
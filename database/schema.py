from datetime import datetime
from pathlib import Path
from typing import Union

from database.connection import create_connection


SCHEMA_VERSION = 4


CREATE_SCHEMA_VERSION_TABLE = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL,
    description TEXT NOT NULL
)
"""


CREATE_PRIME_DATA_TABLE = """
CREATE TABLE IF NOT EXISTS prime_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    DATE TEXT NOT NULL
        CHECK (
            length(DATE) = 8
            AND DATE NOT GLOB '*[^0-9]*'
        ),

    TIME TEXT NOT NULL
        CHECK (
            length(TIME) = 8
            AND TIME GLOB '[0-2][0-9]:[0-5][0-9]:[0-5][0-9]'
            AND CAST(substr(TIME, 1, 2) AS INTEGER) BETWEEN 0 AND 23
        ),

    PARTNO TEXT NOT NULL,

    LOTNO TEXT,

    INTERFACE TEXT,

    RESULT TEXT NOT NULL
        CHECK (RESULT IN ('PASS', 'FAIL')),

    SCRAPCODE TEXT,

    QTY INTEGER NOT NULL DEFAULT 1
        CHECK (
            typeof(QTY) = 'integer'
            AND QTY = 1
        ),

    EQP TEXT NOT NULL
        CHECK (length(EQP) = 7),

    Chamber INTEGER NOT NULL
        CHECK (Chamber IN (1, 2)),

    Slot INTEGER NOT NULL
        CHECK (
            typeof(Slot) = 'integer'
            AND Slot BETWEEN 1 AND 240
        ),

    MODEL TEXT NOT NULL
        CHECK (length(MODEL) = 5),

     TIER TEXT,

    CHECK (
        (
            Slot BETWEEN 1 AND 120
            AND Chamber = 1
        )
        OR
        (
            Slot BETWEEN 121 AND 240
            AND Chamber = 2
        )
    )
)
"""


CREATE_CUM_DATA_TABLE = """
CREATE TABLE IF NOT EXISTS cum_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    DATE TEXT NOT NULL
        CHECK (
            length(DATE) = 8
            AND DATE NOT GLOB '*[^0-9]*'
        ),

    TIME TEXT NOT NULL
        CHECK (
            length(TIME) = 8
            AND TIME GLOB '[0-2][0-9]:[0-5][0-9]:[0-5][0-9]'
            AND CAST(substr(TIME, 1, 2) AS INTEGER) BETWEEN 0 AND 23
        ),

    LOTID TEXT,

    PRODUCT TEXT NOT NULL,

    EQPID TEXT NOT NULL,

    INQTY INTEGER NOT NULL
        CHECK (
            typeof(INQTY) = 'integer'
            AND INQTY >= 0
        ),

    OUTQTY INTEGER NOT NULL
        CHECK (
            typeof(OUTQTY) = 'integer'
            AND OUTQTY >= 0
        ),

    FAILQTY INTEGER NOT NULL
        CHECK (
            typeof(FAILQTY) = 'integer'
            AND FAILQTY >= 0
        ),

    YIELD REAL NOT NULL
        CHECK (
            typeof(YIELD) IN ('integer', 'real')
        ),

    SCRAP TEXT NOT NULL DEFAULT '',

    MODEL TEXT NOT NULL
        CHECK (length(MODEL) = 5),

    TIER TEXT NOT NULL
)
"""


CREATE_CUM_SCRAP_DETAIL_TABLE = """
CREATE TABLE IF NOT EXISTS cum_scrap_detail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    cum_data_id INTEGER NOT NULL,

    scrap_code TEXT NOT NULL
        CHECK (
            length(scrap_code) = 4
            AND scrap_code NOT GLOB '*[^0-9]*'
        ),

    qty INTEGER NOT NULL
        CHECK (
            typeof(qty) = 'integer'
            AND qty BETWEEN 1 AND 99
        ),

    FOREIGN KEY (cum_data_id)
        REFERENCES cum_data(id)
        ON DELETE CASCADE,

    UNIQUE (
        cum_data_id,
        scrap_code
    )
)
"""
CREATE_IMPORT_LOCK_TABLE = """
CREATE TABLE IF NOT EXISTS import_lock (
    lock_name TEXT PRIMARY KEY
        CHECK (lock_name = 'GLOBAL_IMPORT_LOCK'),

    batch_id TEXT NOT NULL,

    import_type TEXT NOT NULL
        CHECK (import_type IN ('PRIME', 'CUM')),

    file_name TEXT NOT NULL,

    machine_name TEXT NOT NULL,

    windows_user TEXT NOT NULL,

    process_id INTEGER NOT NULL,

    acquired_at TEXT NOT NULL,

    heartbeat_at TEXT NOT NULL,

    expires_at TEXT NOT NULL
)
"""
CREATE_FILTER_EQP_OPTION_TABLE = """
CREATE TABLE IF NOT EXISTS filter_eqp_option (
    eqp TEXT PRIMARY KEY,
    row_count INTEGER NOT NULL
        CHECK (row_count >= 0)
)
"""


CREATE_FILTER_CHAMBER_OPTION_TABLE = """
CREATE TABLE IF NOT EXISTS filter_chamber_option (
    chamber INTEGER PRIMARY KEY
        CHECK (chamber IN (1, 2)),

    row_count INTEGER NOT NULL
        CHECK (row_count >= 0)
)
"""


CREATE_FILTER_SCRAP_CODE_OPTION_TABLE = """
CREATE TABLE IF NOT EXISTS filter_scrap_code_option (
    scrap_code TEXT PRIMARY KEY,

    prime_row_count INTEGER NOT NULL DEFAULT 0
        CHECK (prime_row_count >= 0),

    cum_row_count INTEGER NOT NULL DEFAULT 0
        CHECK (cum_row_count >= 0)
)
"""
CREATE_FILTER_MODEL_OPTION_TABLE = """
CREATE TABLE IF NOT EXISTS filter_model_option (
    model TEXT PRIMARY KEY,

    row_count INTEGER NOT NULL
        CHECK (row_count >= 0)
)
"""
CREATE_INDEXES = (
    """
    CREATE INDEX IF NOT EXISTS idx_prime_data_date
    ON prime_data (DATE)
    """,

    """
    CREATE INDEX IF NOT EXISTS idx_cum_data_date
    ON cum_data (DATE)
    """,

    """
    CREATE INDEX IF NOT EXISTS idx_cum_scrap_detail_code
    ON cum_scrap_detail (
        scrap_code,
        cum_data_id
    )
    """,

    """
    CREATE INDEX IF NOT EXISTS idx_prime_data_date_tier
    ON prime_data (DATE, TIER)
    """,

    """
    CREATE INDEX IF NOT EXISTS idx_prime_data_date_lotno
    ON prime_data (DATE, LOTNO)
    """,

    """
    CREATE INDEX IF NOT EXISTS idx_cum_data_date_tier
    ON cum_data (DATE, TIER)
    """,

    """
    CREATE INDEX IF NOT EXISTS idx_cum_data_date_lotid_tier
    ON cum_data (DATE, LOTID, TIER)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_cum_data_eqpid_date_tier
    ON cum_data (
        EQPID,
        DATE,
        TIER
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_prime_data_eqp_date_tier
    ON prime_data (
        EQP,
        DATE,
        TIER
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_prime_data_tier_date_eqp_result
    ON prime_data (
        TIER,
        DATE,
        EQP,
        RESULT
    )
    """,

    """
    CREATE INDEX IF NOT EXISTS idx_prime_data_tier_date_eqp_scrap_fail
    ON prime_data (
        TIER,
        DATE,
        EQP,
        SCRAPCODE
    )
    WHERE RESULT = 'FAIL'
      AND SCRAPCODE <> ''
    """,

    """
    CREATE INDEX IF NOT EXISTS idx_cum_data_tier_date_eqpid_qty
    ON cum_data (
        TIER,
        DATE,
        EQPID,
        INQTY,
        OUTQTY
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_prime_yield_slot_scrap_cover
    ON prime_data (
        EQP,
        Chamber,
        TIER,
        DATE,
        Slot,
        RESULT,
        SCRAPCODE
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_prime_data_tier_date_eqp_model_result
    ON prime_data (
        TIER,
        DATE,
        EQP,
        MODEL,
        RESULT
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_prime_model_scrap_cover
    ON prime_data (
        TIER,
        DATE,
        MODEL,
        SCRAPCODE,
        RESULT
    )
    """,
)


def initialize_database(
    database_path: Union[str, Path],
) -> None:
    """
    Tạo database và các bảng nếu chưa tồn tại.

    Hàm có thể được gọi lại nhiều lần mà không xóa dữ liệu cũ.
    """

    connection = create_connection(database_path)

    try:
        # Khóa ghi trước khi thay đổi schema.
        connection.execute("BEGIN IMMEDIATE")

        connection.execute(
            CREATE_SCHEMA_VERSION_TABLE
        )

        connection.execute(
            CREATE_PRIME_DATA_TABLE
        )

        connection.execute(
            CREATE_CUM_DATA_TABLE
        )

        connection.execute(
            CREATE_CUM_SCRAP_DETAIL_TABLE
        )
        connection.execute(
            CREATE_IMPORT_LOCK_TABLE
        )
        connection.execute(
            CREATE_FILTER_EQP_OPTION_TABLE
        )

        connection.execute(
            CREATE_FILTER_CHAMBER_OPTION_TABLE
        )

        connection.execute(
            CREATE_FILTER_SCRAP_CODE_OPTION_TABLE
        )
        connection.execute(
            CREATE_FILTER_MODEL_OPTION_TABLE
        )

        for sql in CREATE_INDEXES:
            connection.execute(sql)

        _apply_filter_option_cache_migration(
            connection
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

def _apply_filter_option_cache_migration(
    connection,
) -> None:
    """
    Migration version 3.

    Chỉ rebuild cache một lần khi nâng từ schema cũ.
    Các lần mở app sau không quét lại bảng dữ liệu lớn.
    """

    row = connection.execute(
        """
        SELECT COALESCE(MAX(version), 0)
        FROM schema_version
        """
    ).fetchone()

    current_version = row[0]

    if current_version >= SCHEMA_VERSION:
        return

    _rebuild_filter_option_cache(
        connection
    )

    connection.execute(
        """
        INSERT INTO schema_version (
            version,
            applied_at,
            description
        )
        VALUES (?, ?, ?)
        """,
        (
            SCHEMA_VERSION,
            datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            ),
            (
                "Add filter option cache tables "
                "and rebuild existing options"
            ),
        ),
    )

def _rebuild_filter_option_cache(
    connection,
) -> None:
    """
    Chạy duy nhất khi nâng schema lần đầu.

    Sau migration, cache sẽ được duy trì incremental
    trong transaction PRIME/CUM import.
    """

    connection.execute(
        "DELETE FROM filter_eqp_option"
    )

    connection.execute(
        "DELETE FROM filter_chamber_option"
    )

    connection.execute(
        "DELETE FROM filter_scrap_code_option"
    )
    connection.execute(
        "DELETE FROM filter_model_option"
    )

    connection.execute(
        """
        INSERT INTO filter_eqp_option (
            eqp,
            row_count
        )
        SELECT
            EQP,
            COUNT(*)
        FROM prime_data
        GROUP BY EQP
        """
    )

    connection.execute(
        """
        INSERT INTO filter_chamber_option (
            chamber,
            row_count
        )
        SELECT
            Chamber,
            COUNT(*)
        FROM prime_data
        GROUP BY Chamber
        """
    )

    connection.execute(
        """
        INSERT INTO filter_scrap_code_option (
            scrap_code,
            prime_row_count,
            cum_row_count
        )
        SELECT
            SCRAPCODE,
            COUNT(*),
            0
        FROM prime_data
        WHERE TRIM(
            COALESCE(SCRAPCODE, '')
        ) != ''
        GROUP BY SCRAPCODE
        """
    )

    connection.execute(
        """
        INSERT INTO filter_scrap_code_option (
            scrap_code,
            prime_row_count,
            cum_row_count
        )
        SELECT
            detail.scrap_code,
            0,
            COUNT(*)
        FROM cum_scrap_detail AS detail
        GROUP BY detail.scrap_code

        ON CONFLICT(scrap_code)
        DO UPDATE SET
            cum_row_count = excluded.cum_row_count
        """
    )
    connection.execute(
        """
        INSERT INTO filter_model_option (
            model,
            row_count
        )
        SELECT
            MODEL,
            COUNT(*)
        FROM prime_data
        GROUP BY MODEL
        """
    )

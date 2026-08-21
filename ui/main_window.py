from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Union

from PyQt5.QtCore import (
    QThread,
    Qt,
    pyqtSignal,
)
from PyQt5.QtGui import QCloseEvent
from PyQt5.QtWidgets import (
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtWidgets import QTabWidget


from workers.cum_import_worker import (
    CumImportWorker,
)
from workers.filter_option_worker import (
    FilterOptionWorker,
)
from workers.prime_import_worker import (
    PrimeImportWorker,
)
from ui.widgets.filter_panel import (
    FilterPanel,
)
from ui.tabs.sum_tab import SumTab
from workers.sum_worker import SumWorker
from ui.tabs.yield_eqp_tab import YieldEqpTab
from workers.yield_eqp_worker import YieldEqpWorker
from ui.tabs.yield_slot_tab import (
    YieldSlotTab,
)
from workers.yield_slot_worker import (
    YieldSlotWorker,
)
@dataclass
class FilterCriteria:
    """
    Lưu điều kiện filter chung để các tab sử dụng sau này.
    """

    date_from: str
    date_to: str
    selected_date: str | None
    eqp: str | None
    chamber: int | None
    scrap_codes: list[str]
    tiers: list[str | None]
    models: list[str]


class MainWindow(QMainWindow):
    """
    Cửa sổ chính của ứng dụng Aging Performance Monitoring.
    """

    filter_applied = pyqtSignal(object)

    def __init__(
        self,
        database_path: Union[str, Path],
    ):
        """Khởi tạo cửa sổ, filter chung và các worker cần thiết."""

        super().__init__()

        self.database_path = Path(database_path)

        self.import_thread = None
        self.import_worker = None

        self.filter_option_thread = None
        self.filter_option_worker = None
        self.sum_thread = None
        self.sum_worker = None
        self.yield_eqp_thread = None
        self.yield_eqp_worker = None
        self.yield_slot_thread = None
        self.yield_slot_worker = None
        self.loading_dialog = None
        # Chỉ cập nhật các key này sau khi
        # SumWorker tải dữ liệu thành công.
        self._last_summary_key = None
        self._last_daily_key = None
        self._last_prime_daily_key = None
        self._last_missing_dates_key = None
        self._last_scrap_key = None
        self._last_yield_eqp_model_key = None

        self._pending_sum_keys = None
        self._last_yield_eqp_data_key = None
        self._last_yield_eqp_scrap_key = None
        self._last_yield_slot_key = None
        self._pending_yield_slot_key = None
        # Dùng để bỏ kết quả cũ nếu người dùng thay filter khi query đang chạy.
        self._reload_yield_slot_after_finish = False

        self._pending_yield_eqp_keys = None
        self._latest_filter_criteria = None

        self.setWindowTitle(
            "Aging Performance Monitoring"
        )

        self.resize(1_100, 650)
        self._build_ui()

        # Tải option từ cache table khi app vừa mở.
        self._reload_filter_options()

    def _build_ui(self) -> None:
        """Tạo cửa sổ chính và gắn FilterPanel vào phía trên."""

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QVBoxLayout(central_widget)

        self.filter_panel = FilterPanel(self)

        self.filter_panel.import_prime_clicked.connect(
            self._choose_prime_excel_file
        )

        self.filter_panel.import_cum_clicked.connect(
            self._choose_cum_excel_file
        )

        self.filter_panel.filter_applied.connect(
            self._on_filter_applied
        )

        main_layout.addWidget(self.filter_panel)

        self.tab_widget = QTabWidget()

        self.tab_widget.setStyleSheet(
            """
            QTabWidget::pane {
                border: 1px solid #D8DEE6;
                border-radius: 6px;
                background-color: #FFFFFF;
                top: -1px;
            }

            QTabBar::tab {
                min-width: 110px;
                height: 28px;

                padding-left: 20px;
                padding-right: 20px;

                margin-right: 4px;

                background-color: #F1F5F9;
                color: #475569;

                border: 1px solid #D8DEE6;
                border-bottom: 2px solid transparent;

                border-top-left-radius: 6px;
                border-top-right-radius: 6px;

                font-family: "Segoe UI";
                font-size: 16px;
                font-weight: 400;
            }

            QTabBar::tab:hover {
                background-color: #E8EEF5;
                color: #1E293B;
            }

            QTabBar::tab:selected {
                background-color: #FFFFFF;
                color: #1976D2;

                border-bottom: 3px solid #1976D2;

                font-weight: 600;
            }
            """
        )

        self.sum_tab = SumTab(self)

        self.tab_widget.addTab(
            self.sum_tab,
            "📊 Summary",
        )
        self.yield_eqp_tab = YieldEqpTab(
            self
        )

        self.tab_widget.addTab(
            self.yield_eqp_tab,
            "📈 Yield EQP",
        )
        self.yield_slot_tab = YieldSlotTab(
            self
        )

        self.tab_widget.addTab(
            self.yield_slot_tab,
            "📋 Yield Slot",
        )

        self.tab_widget.currentChanged.connect(
            self._on_tab_changed
        )

        main_layout.addWidget(
            self.tab_widget,
            1,
        )

    def _handle_sum_filter(
            self,
            criteria,
    ) -> None:
        """
        Chỉ tải lại các phần bị ảnh hưởng
        bởi bộ lọc vừa thay đổi.
        """

        tier_key = tuple(
            criteria.tiers
        )

        # Summary không phụ thuộc EQP hoặc Scrap Code.
        summary_key = (
            criteria.date_from,
            criteria.date_to,
            tier_key,
        )

        # Daily phụ thuộc Date, EQP và Tier.
        daily_key = (
            criteria.date_from,
            criteria.date_to,
            criteria.eqp,
            tier_key,
        )

        # Cảnh báo thiếu CUM chỉ phụ thuộc ngày.
        missing_dates_key = (
            criteria.date_from,
            criteria.date_to,
        )

        # Thứ tự người dùng tick không làm thay đổi kết quả.
        scrap_key = tuple(
            sorted(criteria.scrap_codes)
        )

        load_eqp_summary = (
                summary_key
                != self._last_summary_key
        )

        load_daily_summary = (
                daily_key
                != self._last_daily_key
        )
        load_prime_daily_summary = (
                daily_key
                != self._last_prime_daily_key
        )

        load_missing_dates = (
                missing_dates_key
                != self._last_missing_dates_key
        )

        scrap_changed = (
                scrap_key
                != self._last_scrap_key
        )

        # Date, EQP và Tier không đổi:
        # chỉ cập nhật series Scrap Code của chart.
        if not any((
                load_eqp_summary,
                load_daily_summary,
                load_prime_daily_summary,
                load_missing_dates,
        )):
            if scrap_changed:
                self.sum_tab.update_daily_chart_scraps(
                    criteria.scrap_codes
                )

                self._last_scrap_key = (
                    scrap_key
                )

            return

        if (
                self.sum_thread is not None
                and self.sum_thread.isRunning()
        ):
            return

        # Lưu tạm; chỉ commit sau khi worker thành công.
        self._pending_sum_keys = {
            "summary": summary_key,
            "daily": daily_key,
            "missing_dates": missing_dates_key,
            "scrap": scrap_key,
            "load_eqp_summary": load_eqp_summary,
            "load_daily_summary": load_daily_summary,
            "load_prime_daily_summary": (
                load_prime_daily_summary
            ),
            "load_missing_dates": load_missing_dates,
        }

        self._load_sum_data(
            date_from=criteria.date_from,
            date_to=criteria.date_to,
            eqpid=criteria.eqp,
            tiers=criteria.tiers,
            selected_scrap_codes=(
                criteria.scrap_codes
            ),
            load_eqp_summary=load_eqp_summary,
            load_daily_summary=load_daily_summary,
            load_prime_daily_summary=(
                load_prime_daily_summary
            ),
            load_missing_dates=load_missing_dates,
        )
    def _on_filter_applied(
        self,
        criteria,
    ) -> None:
        """Lưu filter mới và chỉ tải tab đang mở."""

        self.filter_applied.emit(
            criteria
        )

        self._latest_filter_criteria = (
            criteria
        )

        self._load_active_tab(
            criteria
        )

    def _on_tab_changed(
        self,
        tab_index: int,
    ) -> None:
        """Lazy-load tab vừa được mở."""

        if self._latest_filter_criteria is None:
            return

        self._load_active_tab(
            self._latest_filter_criteria
        )

    def _load_active_tab(
        self,
        criteria,
    ) -> None:
        """Không query hoặc render tab đang ẩn."""

        current_widget = (
            self.tab_widget.currentWidget()
        )

        if current_widget is self.sum_tab:
            self._handle_sum_filter(
                criteria
            )
            return

        # if current_widget is self.yield_eqp_tab:
        #     tier_key = tuple(
        #         criteria.tiers
        #     )
        #
        #     data_key = (
        #         criteria.date_from,
        #         criteria.date_to,
        #         tier_key,
        #     )
        #
        #     scrap_key = tuple(
        #         sorted(
        #             criteria.scrap_codes
        #         )
        #     )
        #
        #     self._handle_yield_eqp_filter(
        #         criteria=criteria,
        #         data_key=data_key,
        #         scrap_key=scrap_key,
        #     )
        if current_widget is self.yield_eqp_tab:
            tier_key = tuple(
                criteria.tiers
            )

            data_key = (
                criteria.date_from,
                criteria.date_to,
                tier_key,
            )

            scrap_key = tuple(
                sorted(
                    criteria.scrap_codes
                )
            )

            model_key = tuple(
                sorted(criteria.models)
            )

            self._handle_yield_eqp_filter(
                criteria=criteria,
                data_key=data_key,
                scrap_key=scrap_key,
                model_key=model_key,
            )

            return
        if current_widget is self.yield_slot_tab:
            self._handle_yield_slot_filter(
                criteria
            )
    def _load_sum_data(
            self,
            date_from: str,
            date_to: str,
            eqpid: str | None,
            tiers: list[str | None],
            selected_scrap_codes: list[str],
            load_eqp_summary: bool,
            load_daily_summary: bool,
            load_prime_daily_summary: bool,
            load_missing_dates: bool,
    ) -> None:
        """Chạy truy vấn CUM theo EQPID trong QThread."""

        if (
                self.sum_thread is not None
                and self.sum_thread.isRunning()
        ):
            return

        self.sum_tab.set_loading(
            date_from=date_from,
            date_to=date_to,
        )

        self.sum_thread = QThread(self)

        self.sum_worker = SumWorker(
            database_path=self.database_path,
            date_from=date_from,
            date_to=date_to,
            eqpid=eqpid,
            tiers=tiers,
            selected_scrap_codes=(
                selected_scrap_codes
            ),
            load_eqp_summary=load_eqp_summary,
            load_daily_summary=load_daily_summary,
            load_prime_daily_summary=(
                load_prime_daily_summary
            ),
            load_missing_dates=load_missing_dates,
        )

        self.sum_worker.moveToThread(
            self.sum_thread
        )

        self.sum_thread.started.connect(
            self.sum_worker.run
        )

        self.sum_worker.succeeded.connect(
            self._on_sum_data_loaded
        )

        self.sum_worker.failed.connect(
            self._on_sum_data_failed
        )

        self.sum_worker.succeeded.connect(
            self.sum_thread.quit
        )

        self.sum_worker.failed.connect(
            self.sum_thread.quit
        )

        self.sum_thread.finished.connect(
            self.sum_worker.deleteLater
        )

        self.sum_thread.finished.connect(
            self._on_sum_thread_finished
        )

        self.sum_thread.start()

    def _on_sum_data_loaded(
            self,
            result,
    ) -> None:
        """
        Hiển thị phần dữ liệu vừa tải và
        ghi nhận filter đã tải thành công.
        """

        self.sum_tab.load_sum_data(
            result
        )

        pending = self._pending_sum_keys

        if pending is None:
            return

        if result.eqp_summary is not None:
            self._last_summary_key = pending[
                "summary"
            ]

        if result.daily_summary is not None:
            self._last_daily_key = pending[
                "daily"
            ]
        if result.prime_daily_summary is not None:
            self._last_prime_daily_key = pending[
                "daily"
            ]

        if result.missing_cum_dates is not None:
            self._last_missing_dates_key = pending[
                "missing_dates"
            ]

        self._last_scrap_key = pending[
            "scrap"
        ]

        self._pending_sum_keys = None

    def _on_sum_data_failed(
            self,
            error_message: str,
    ) -> None:
        """Chỉ báo lỗi ở phần vừa được query."""

        pending = (
                self._pending_sum_keys
                or {}
        )

        self.sum_tab.show_error(
            error_message,
            clear_summary=pending.get(
                "load_eqp_summary",
                True,
            ),
            clear_daily=pending.get(
                "load_daily_summary",
                True,
            ),
            clear_missing_dates=pending.get(
                "load_missing_dates",
                True,
            ),
            clear_prime_daily=pending.get(
                "load_prime_daily_summary",
                True,
            ),
        )

        # Không cập nhật last key khi query lỗi.
        self._pending_sum_keys = None

    def _on_sum_thread_finished(
            self,
    ) -> None:
        """Dọn worker sau khi tải Tab Sum xong."""

        if self.sum_thread is not None:
            self.sum_thread.deleteLater()

        self.sum_thread = None
        self.sum_worker = None

    def _handle_yield_eqp_filter(
            self,
            criteria,
            data_key: tuple,
            scrap_key: tuple,
            model_key: tuple,
    ) -> None:
        data_changed = (
                data_key
                != self._last_yield_eqp_data_key
        )

        scrap_changed = (
                scrap_key
                != self._last_yield_eqp_scrap_key
        )

        model_changed = (
                model_key
                != self._last_yield_eqp_model_key
        )

        if not data_changed:
            if scrap_changed:
                self.yield_eqp_tab.update_chart_scraps(
                    criteria.scrap_codes
                )

                self._last_yield_eqp_scrap_key = (
                    scrap_key
                )

            if model_changed:
                self.yield_eqp_tab.update_product_chart_models(
                    criteria.models
                )

                self._last_yield_eqp_model_key = (
                    model_key
                )

            return

        if (
                self.yield_eqp_thread is not None
                and self.yield_eqp_thread.isRunning()
        ):
            return

        self._pending_yield_eqp_keys = {
            "data": data_key,
            "scrap": scrap_key,
            "model": model_key,
        }

        self._load_yield_eqp_data(
            date_from=criteria.date_from,
            date_to=criteria.date_to,
            tiers=criteria.tiers,
            selected_scrap_codes=(
                criteria.scrap_codes
            ),
            selected_models=criteria.models,
        )

    def _load_yield_eqp_data(
        self,
        date_from: str,
        date_to: str,
        tiers: list[str | None],
        selected_scrap_codes: list[str],
        selected_models: list[str],
    ) -> None:
        """Chạy truy vấn Yield EQP trong QThread."""

        self.yield_eqp_tab.set_loading(
            date_from=date_from,
            date_to=date_to,
        )

        self.yield_eqp_thread = QThread(
            self
        )

        self.yield_eqp_worker = YieldEqpWorker(
            database_path=self.database_path,
            date_from=date_from,
            date_to=date_to,
            tiers=tiers,
            selected_scrap_codes=(
                selected_scrap_codes
            ),
            selected_models=selected_models,
        )

        self.yield_eqp_worker.moveToThread(
            self.yield_eqp_thread
        )

        self.yield_eqp_thread.started.connect(
            self.yield_eqp_worker.run
        )

        self.yield_eqp_worker.succeeded.connect(
            self._on_yield_eqp_data_loaded
        )

        self.yield_eqp_worker.failed.connect(
            self._on_yield_eqp_data_failed
        )

        self.yield_eqp_worker.succeeded.connect(
            self.yield_eqp_thread.quit
        )

        self.yield_eqp_worker.failed.connect(
            self.yield_eqp_thread.quit
        )

        self.yield_eqp_thread.finished.connect(
            self.yield_eqp_worker.deleteLater
        )

        self.yield_eqp_thread.finished.connect(
            self._on_yield_eqp_thread_finished
        )

        self.yield_eqp_thread.start()

    def _on_yield_eqp_data_loaded(
        self,
        result,
    ) -> None:
        """Hiển thị và commit cache key."""

        self.yield_eqp_tab.load_data(
            result
        )

        pending = (
            self._pending_yield_eqp_keys
        )

        if pending is not None:
            self._last_yield_eqp_data_key = (
                pending["data"]
            )

            self._last_yield_eqp_scrap_key = (
                pending["scrap"]
            )
            self._last_yield_eqp_model_key = (
                pending["model"]
            )

        self._pending_yield_eqp_keys = None

    def _on_yield_eqp_data_failed(
        self,
        error_message: str,
    ) -> None:
        """Không commit cache nếu query lỗi."""

        self.yield_eqp_tab.show_error(
            error_message
        )

        self._pending_yield_eqp_keys = None

    def _on_yield_eqp_thread_finished(
        self,
    ) -> None:
        """Dọn worker và QThread."""

        if self.yield_eqp_thread is not None:
            self.yield_eqp_thread.deleteLater()

        self.yield_eqp_thread = None
        self.yield_eqp_worker = None

    def _handle_yield_slot_filter(
            self,
            criteria,
    ) -> None:
        """
        Query lại khi Date, Tier, EQP
        hoặc Chamber thay đổi.
        """

        if (
                criteria.eqp is None
                or criteria.chamber is None
        ):
            self._last_yield_slot_key = None
            self._pending_yield_slot_key = None

            self.yield_slot_tab.show_selection_required(
                criteria.eqp,
                criteria.chamber,
            )

            return

        data_key = self._build_yield_slot_key(
            criteria
        )

        # Filter không đổi thì dùng dữ liệu hiện có.
        if data_key == self._last_yield_slot_key:
            return

        # Kết quả cũ sẽ được kiểm tra lại khi worker xong.
        if (
                self.yield_slot_thread is not None
                and self.yield_slot_thread.isRunning()
        ):
            return

        self._pending_yield_slot_key = (
            data_key
        )

        self.yield_slot_tab.set_loading(
            criteria.eqp,
            criteria.chamber,
        )

        self.yield_slot_thread = QThread(
            self
        )

        self.yield_slot_worker = (
            YieldSlotWorker(
                database_path=self.database_path,
                date_from=criteria.date_from,
                date_to=criteria.date_to,
                eqp=criteria.eqp,
                chamber=criteria.chamber,
                tiers=criteria.tiers,
            )
        )

        self.yield_slot_worker.moveToThread(
            self.yield_slot_thread
        )

        self.yield_slot_thread.started.connect(
            self.yield_slot_worker.run
        )

        self.yield_slot_worker.succeeded.connect(
            self._on_yield_slot_data_loaded
        )

        self.yield_slot_worker.failed.connect(
            self._on_yield_slot_data_failed
        )

        self.yield_slot_worker.succeeded.connect(
            self.yield_slot_thread.quit
        )

        self.yield_slot_worker.failed.connect(
            self.yield_slot_thread.quit
        )

        self.yield_slot_thread.finished.connect(
            self.yield_slot_worker.deleteLater
        )

        self.yield_slot_thread.finished.connect(
            self._on_yield_slot_thread_finished
        )

        self.yield_slot_thread.start()

    @staticmethod
    def _build_yield_slot_key(
            criteria,
    ) -> tuple | None:
        """Tạo cache key từ đúng các filter tab sử dụng."""

        if (
                criteria is None
                or criteria.eqp is None
                or criteria.chamber is None
        ):
            return None

        return (
            criteria.date_from,
            criteria.date_to,
            criteria.eqp,
            criteria.chamber,
            tuple(criteria.tiers),
        )

    def _on_yield_slot_data_loaded(
            self,
            result,
    ) -> None:
        """Hiển thị kết quả nếu filter vẫn còn đúng."""

        latest_key = (
            self._build_yield_slot_key(
                self._latest_filter_criteria
            )
        )

        # Người dùng đã thay filter trong khi query.
        if (
                self._pending_yield_slot_key is None
                or self._pending_yield_slot_key
                != latest_key
        ):
            self._pending_yield_slot_key = None

            self._reload_yield_slot_after_finish = (
                True
            )

            return

        self.yield_slot_tab.load_data(
            result
        )

        self._last_yield_slot_key = (
            self._pending_yield_slot_key
        )

        self._pending_yield_slot_key = None

    def _on_yield_slot_data_failed(
            self,
            error_message: str,
    ) -> None:
        """Hiển thị lỗi nếu request vẫn còn hiện hành."""

        latest_key = (
            self._build_yield_slot_key(
                self._latest_filter_criteria
            )
        )

        if (
                self._pending_yield_slot_key is None
                or self._pending_yield_slot_key
                != latest_key
        ):
            self._pending_yield_slot_key = None

            self._reload_yield_slot_after_finish = (
                True
            )

            return

        self.yield_slot_tab.show_error(
            error_message
        )

        self._pending_yield_slot_key = None

    def _on_yield_slot_thread_finished(
            self,
    ) -> None:
        """Dọn worker và tải filter mới nếu cần."""

        if self.yield_slot_thread is not None:
            self.yield_slot_thread.deleteLater()

        self.yield_slot_thread = None
        self.yield_slot_worker = None

        should_reload = (
            self._reload_yield_slot_after_finish
        )

        self._reload_yield_slot_after_finish = (
            False
        )

        if (
                should_reload
                and self._latest_filter_criteria
                is not None
                and self.tab_widget.currentWidget()
                is self.yield_slot_tab
        ):
            self._handle_yield_slot_filter(
                self._latest_filter_criteria
            )




    def _choose_prime_excel_file(
        self,
    ) -> None:
        """Mở hộp thoại để người dùng chọn file Excel PRIME."""

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn file PRIME",
            "",
            "Excel Files (*.xlsx)",
        )

        if not file_path:
            return

        self._start_prime_import(
            excel_path=Path(file_path)
        )

    def _choose_cum_excel_file(
        self,
    ) -> None:
        """Mở hộp thoại để người dùng chọn file Excel CUM."""

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn file CUM",
            "",
            "Excel Files (*.xlsx)",
        )

        if not file_path:
            return

        self._start_cum_import(
            excel_path=Path(file_path)
        )

    def _start_prime_import(
        self,
        excel_path: Path,
    ) -> None:
        """Khởi động worker Import PRIME trong QThread."""

        self._set_import_buttons_enabled(False)

        self._show_loading_dialog(
            import_type="PRIME"
        )

        self.import_thread = QThread(self)

        self.import_worker = PrimeImportWorker(
            database_path=self.database_path,
            excel_path=excel_path,
        )

        self.import_worker.moveToThread(
            self.import_thread
        )

        self.import_thread.started.connect(
            self.import_worker.run
        )

        self.import_worker.succeeded.connect(
            self._on_prime_import_success
        )

        self.import_worker.failed.connect(
            self._on_prime_import_failed
        )

        self.import_worker.succeeded.connect(
            self.import_thread.quit
        )

        self.import_worker.failed.connect(
            self.import_thread.quit
        )

        self.import_thread.finished.connect(
            self.import_worker.deleteLater
        )

        self.import_thread.finished.connect(
            self._on_import_thread_finished
        )

        self.import_thread.start()

    def _start_cum_import(
        self,
        excel_path: Path,
    ) -> None:
        """Khởi động worker Import CUM trong QThread."""

        self._set_import_buttons_enabled(False)

        self._show_loading_dialog(
            import_type="CUM"
        )

        self.import_thread = QThread(self)

        self.import_worker = CumImportWorker(
            database_path=self.database_path,
            excel_path=excel_path,
        )

        self.import_worker.moveToThread(
            self.import_thread
        )

        self.import_thread.started.connect(
            self.import_worker.run
        )

        self.import_worker.succeeded.connect(
            self._on_cum_import_success
        )

        self.import_worker.failed.connect(
            self._on_cum_import_failed
        )

        self.import_worker.succeeded.connect(
            self.import_thread.quit
        )

        self.import_worker.failed.connect(
            self.import_thread.quit
        )

        self.import_thread.finished.connect(
            self.import_worker.deleteLater
        )

        self.import_thread.finished.connect(
            self._on_import_thread_finished
        )

        self.import_thread.start()

    def _show_loading_dialog(
        self,
        import_type: str,
    ) -> None:
        """Hiển thị hộp thoại chờ trong khi import dữ liệu."""

        self.loading_dialog = QProgressDialog(
            f"Đang import dữ liệu {import_type}...\n"
            "Vui lòng không thao tác trong quá trình import.",
            None,
            0,
            0,
            self,
        )

        self.loading_dialog.setWindowTitle(
            f"Đang import {import_type}"
        )

        self.loading_dialog.setWindowModality(
            Qt.ApplicationModal
        )

        self.loading_dialog.setCancelButton(None)

        self.loading_dialog.setMinimumDuration(0)

        self.loading_dialog.setAutoClose(False)

        self.loading_dialog.show()

    def _on_prime_import_success(
        self,
        result,
    ) -> None:
        """Hiển thị kết quả Import PRIME và reload cache filter."""

        imported_dates = ", ".join(
            result.imported_dates
        )

        QMessageBox.information(
            self,
            "Import PRIME thành công",
            "Import PRIME thành công.\n\n"
        )

        # self._reload_filter_options()
        self._invalidate_prime_daily_cache()
        self._reload_filter_options()

    def _invalidate_yield_eqp_cache(
        self,
    ) -> None:
        """Xóa cache sau khi PRIME/CUM thay đổi."""

        self._last_yield_eqp_data_key = None
        self._last_yield_eqp_scrap_key = None
        self._pending_yield_eqp_keys = None
        self._last_yield_eqp_model_key = None

        self.yield_eqp_tab.invalidate_cache()
    def _on_prime_import_failed(
        self,
        error_message: str,
    ) -> None:
        """Hiển thị lỗi khi Import PRIME thất bại."""

        QMessageBox.critical(
            self,
            "Import PRIME thất bại",
            error_message,
        )

    def _on_cum_import_success(
        self,
        result,
    ) -> None:
        """Hiển thị kết quả Import CUM và reload cache filter."""

        imported_dates = ", ".join(
            result.imported_dates
        )

        QMessageBox.information(
            self,
            "Import CUM thành công",
            "Import CUM thành công.\n\n"
        )

        self._invalidate_sum_cache()
        self._reload_filter_options()

    def _invalidate_sum_cache(
            self,
    ) -> None:
        """Xóa cache Sum khi dữ liệu CUM thay đổi."""
        self._last_prime_daily_key = None
        self._last_summary_key = None
        self._last_daily_key = None
        self._last_missing_dates_key = None
        self._last_scrap_key = None
        self._pending_sum_keys = None

        self.sum_tab.invalidate_cache()
        self._invalidate_yield_eqp_cache()
        self._invalidate_yield_slot_cache()
    def _invalidate_prime_daily_cache(
            self,
    ) -> None:
        """Xóa cache Prime Daily sau Import PRIME."""

        self._last_prime_daily_key = None
        self._pending_sum_keys = None

        self.sum_tab.invalidate_prime_cache()
        self._invalidate_yield_eqp_cache()
        self._invalidate_yield_slot_cache()

    def _invalidate_yield_slot_cache(
            self,
    ) -> None:
        """Xóa cache Yield Slot khi PRIME/Tier đổi."""

        self._last_yield_slot_key = None
        self._pending_yield_slot_key = None

        self._reload_yield_slot_after_finish = (
            False
        )

        self.yield_slot_tab.invalidate_cache()
    def _on_cum_import_failed(
        self,
        error_message: str,
    ) -> None:
        """Hiển thị lỗi khi Import CUM thất bại."""

        QMessageBox.critical(
            self,
            "Import CUM thất bại",
            error_message,
        )

    def _reload_filter_options(
        self,
    ) -> None:
        """Chạy worker để tải lại EQP, Chamber và Scrap code từ cache."""

        if (
            self.filter_option_thread is not None
            and self.filter_option_thread.isRunning()
        ):
            return

        self.filter_option_thread = QThread(self)

        self.filter_option_worker = FilterOptionWorker(
            database_path=self.database_path
        )

        self.filter_option_worker.moveToThread(
            self.filter_option_thread
        )

        self.filter_option_thread.started.connect(
            self.filter_option_worker.run
        )

        self.filter_option_worker.succeeded.connect(
            self._on_filter_options_loaded
        )

        self.filter_option_worker.failed.connect(
            self._on_filter_options_failed
        )

        self.filter_option_worker.succeeded.connect(
            self.filter_option_thread.quit
        )

        self.filter_option_worker.failed.connect(
            self.filter_option_thread.quit
        )

        self.filter_option_thread.finished.connect(
            self.filter_option_worker.deleteLater
        )

        self.filter_option_thread.finished.connect(
            self._on_filter_option_thread_finished
        )

        self.filter_option_thread.start()

    def _on_filter_options_loaded(
            self,
            result,
    ) -> None:
        """Đổ dữ liệu cache vào FilterPanel."""

        self.filter_panel.load_options(result)

    def _on_filter_options_failed(
        self,
        error_message: str,
    ) -> None:
        """Hiển thị trạng thái lỗi khi không tải được option filter."""

        # self.filter_status_label.setText(
        #     f"Không thể tải bộ lọc: {error_message}"
        # )

    def _on_filter_option_thread_finished(
        self,
    ) -> None:
        """Dọn QThread và worker sau khi tải option filter xong."""

        if self.filter_option_thread is not None:
            self.filter_option_thread.deleteLater()

        self.filter_option_thread = None
        self.filter_option_worker = None

    def _set_import_buttons_enabled(
            self,
            is_enabled: bool,
    ) -> None:
        """Bật hoặc tắt nút import thông qua FilterPanel."""

        self.filter_panel.set_import_buttons_enabled(
            is_enabled
        )

    def _on_import_thread_finished(
        self,
    ) -> None:
        """Dọn QThread import, loading dialog và bật lại nút import."""

        if self.loading_dialog is not None:
            self.loading_dialog.close()

            self.loading_dialog.deleteLater()

            self.loading_dialog = None

        self._set_import_buttons_enabled(True)

        if self.import_thread is not None:
            self.import_thread.deleteLater()

        self.import_thread = None
        self.import_worker = None

    def closeEvent(
        self,
        event: QCloseEvent,
    ) -> None:
        """Ngăn đóng app khi đang import hoặc tải option filter."""

        is_import_running = (
            self.import_thread is not None
            and self.import_thread.isRunning()
        )

        is_filter_loading = (
            self.filter_option_thread is not None
            and self.filter_option_thread.isRunning()
        )
        is_sum_loading = (
                self.sum_thread is not None
                and self.sum_thread.isRunning()
        )
        is_yield_eqp_loading = (
            self.yield_eqp_thread is not None
            and self.yield_eqp_thread.isRunning()
        )
        is_yield_slot_loading = (
                self.yield_slot_thread is not None
                and self.yield_slot_thread.isRunning()
        )

        if (
                is_import_running
                or is_filter_loading
                or is_sum_loading
                or is_yield_eqp_loading
                or is_yield_slot_loading
        ):
            QMessageBox.warning(
                self,
                "Tác vụ đang chạy",
                "Không thể đóng ứng dụng khi tác vụ đang chạy.",
            )


            event.ignore()
            return

        event.accept()
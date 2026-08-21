from __future__ import annotations

from dataclasses import dataclass

from PyQt5.QtCore import (
    QDate,
    QSize,
    Qt,
    pyqtSignal,
)

from PyQt5.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)
class ComboBoxItemDelegate(QStyledItemDelegate):
    """Tăng chiều cao mỗi dòng trong dropdown thêm 16px."""

    def sizeHint(
        self,
        option,
        index,
    ) -> QSize:
        size = super().sizeHint(
            option,
            index,
        )

        size.setHeight(
            size.height() + 16
        )

        return size
@dataclass
class FilterCriteria:
    """
    Lưu điều kiện filter chung để các tab sử dụng.
    """

    date_from: str
    date_to: str
    selected_date: str | None
    eqp: str | None
    chamber: int | None
    scrap_codes: list[str]
    tiers: list[str | None]
    models: list[str]


class FilterPanel(QWidget):
    """
    Hiển thị và xử lý toàn bộ bộ lọc chung của ứng dụng.
    """

    import_prime_clicked = pyqtSignal()
    import_cum_clicked = pyqtSignal()
    filter_applied = pyqtSignal(object)

    def __init__(
        self,
        parent=None,
    ):
        """Khởi tạo bộ lọc với ngày mặc định là hôm nay."""

        super().__init__(parent)

        self._updating_scrap_selection = False
        self._updating_tier_selection = False
        self._updating_model_selection = False
        self._build_ui()

    def _build_ui(
            self,
    ) -> None:
        """Tạo khu vực bộ lọc nằm trong QFrame."""

        # Layout chính của FilterPanel.
        main_layout = QVBoxLayout(self)

        main_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )

        main_layout.setSpacing(0)

        # Frame bao quanh toàn bộ bộ lọc.
        filter_frame = QFrame(self)
        filter_frame.setObjectName("filterFrame")
        # Chiều rộng nội dung + padding trái/phải 16px.
        filter_frame.setFixedWidth(
            1116 + 16 + 16
        )
        frame_layout = QVBoxLayout(filter_frame)

        # Lấy 14px padding phía trên để dành cho
        # dòng "Chọn để vẽ biểu đồ".
        #
        # Tổng chiều cao filter không thay đổi vì
        # chart_filter_frame sẽ tăng thêm đúng 14px.
        frame_layout.setContentsMargins(
            16,
            2,
            16,
            16,
        )

        frame_layout.setSpacing(16)


        today = QDate.currentDate()

        self.from_date_edit = QDateEdit()
        self.from_date_edit.setCalendarPopup(True)
        # self.from_date_edit.setDisplayFormat(
        #     "dd/MM/yyyy"
        # )
        self.from_date_edit.setDisplayFormat(
            "yyyy-MM-dd"
        )
        self.from_date_edit.setDate(today)

        self.to_date_edit = QDateEdit()
        self.to_date_edit.setCalendarPopup(True)
        # self.to_date_edit.setDisplayFormat(
        #     "dd/MM/yyyy"
        # )
        self.to_date_edit.setDisplayFormat(
            "yyyy-MM-dd"
        )
        self.to_date_edit.setDate(today)

        self.eqp_combo = QComboBox()
        self.chamber_combo = QComboBox()

        self.scrap_code_list = QListWidget()
        self.model_list = QListWidget()

        self.model_list.setFixedSize(
            180,
            102,
        )
        self.tier_list = QListWidget()

        # Kích thước cố định của các ô filter.
        for widget in (
                self.from_date_edit,
                self.to_date_edit,
                self.eqp_combo,
                self.chamber_combo,
        ):
            widget.setFixedSize(
                180,
                32,
            )

        # Tăng chiều cao mỗi dòng dropdown thêm 16px.
        for combo_box in (
                self.eqp_combo,
                self.chamber_combo,
        ):
            dropdown_view = QListView(combo_box)

            dropdown_view.setItemDelegate(
                ComboBoxItemDelegate(
                    dropdown_view
                )
            )

            combo_box.setView(dropdown_view)

        # Scrap Code có chiều rộng 200px và cao bằng
        # tổng chiều cao của hai hàng filter bên trái.
        self.scrap_code_list.setFixedSize(
            180,
            102,
        )

        self.tier_list.setFixedSize(
            180,
            102,
        )

        def create_vertical_filter(
                label_text: str,
                widget: QWidget,
        ) -> QVBoxLayout:
            """Tạo filter có label nằm phía trên ô chọn."""

            group_layout = QVBoxLayout()

            group_layout.setContentsMargins(
                0,
                0,
                0,
                0,
            )

            group_layout.setSpacing(0)

            label = QLabel(label_text)

            group_layout.addWidget(label)
            group_layout.addWidget(widget)

            return group_layout

        # Widget compact chỉ chứa filter và các nút.
        # Chiều rộng:
        # 200 + 32 + 200 + 32 + 200 = 664px.
        compact_filter_widget = QWidget(filter_frame)
        compact_filter_widget.setFixedWidth(1116)

        compact_filter_layout = QVBoxLayout(
            compact_filter_widget
        )

        compact_filter_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )

        compact_filter_layout.setSpacing(16)

        # Khu vực chứa các filter.
        filters_row_layout = QHBoxLayout()

        filters_row_layout.setContentsMargins(
            0,
            0,
            0,
            0,
        )

        # Khoảng cách giữa nhóm Date/EQP,
        # nhóm Date To/Chamber và Scrap Code.
        filters_row_layout.setSpacing(0)

        # Hai hàng, hai cột filter bên trái.
        left_filter_layout = QGridLayout()

        # Giữ Date/EQP ở đúng vị trí cũ sau khi
        # giảm padding trên của filter_frame.
        left_filter_layout.setContentsMargins(
            0,
            14,
            0,
            0,
        )

        # Khoảng cách ngang giữa hai bộ lọc là 32px.
        left_filter_layout.setHorizontalSpacing(48)
        left_filter_layout.setVerticalSpacing(16)

        # Hàng 1.
        left_filter_layout.addLayout(
            create_vertical_filter(
                "From",
                self.from_date_edit,
            ),
            0,
            0,
        )

        left_filter_layout.addLayout(
            create_vertical_filter(
                "To",
                self.to_date_edit,
            ),
            0,
            1,
        )

        # Hàng 2.
        left_filter_layout.addLayout(
            create_vertical_filter(
                "EQP",
                self.eqp_combo,
            ),
            1,
            0,
        )

        left_filter_layout.addLayout(
            create_vertical_filter(
                "Chamber",
                self.chamber_combo,
            ),
            1,
            1,
        )

        # Tier là filter dữ liệu của bảng và biểu đồ.
        tier_filter_layout = QVBoxLayout()
        # Tier vẫn thẳng hàng với Date và
        # tiêu đề Scrap Code/Model.
        tier_filter_layout.setContentsMargins(
            0,
            14,
            0,
            0,
        )

        tier_filter_layout.setSpacing(2)
        tier_filter_layout.setAlignment(
            Qt.AlignTop
        )
        # tier_filter_layout.setSpacing(6)
        # tier_filter_layout.setAlignment(Qt.AlignTop)

        tier_filter_layout.addWidget(
            QLabel("Tier")
        )

        tier_filter_layout.addWidget(
            self.tier_list
        )

        # Scrap Code chỉ dùng để chọn series của
        # biểu đồ PRIME/CUM Yield by EQP.
        scrap_filter_layout = QVBoxLayout()
        scrap_filter_layout.setContentsMargins(0, 0, 0, 0)
        scrap_filter_layout.setSpacing(0)
        scrap_filter_layout.setAlignment(Qt.AlignTop)

        scrap_filter_layout.addWidget(
            QLabel("Scrap Code")
        )

        scrap_filter_layout.addWidget(
            self.scrap_code_list
        )

        # Model chỉ dùng để chọn series của
        # biểu đồ PRIME Yield by Product.
        model_filter_layout = QVBoxLayout()
        model_filter_layout.setContentsMargins(0, 0, 0, 0)
        model_filter_layout.setSpacing(0)
        model_filter_layout.setAlignment(Qt.AlignTop)

        model_filter_layout.addWidget(
            QLabel("Model")
        )

        model_filter_layout.addWidget(
            self.model_list
        )

        # Khung Scrap Code và Model không được làm
        # tăng chiều cao của khu vực filter.
        chart_filter_frame = QFrame()

        chart_filter_frame.setObjectName(
            "chartFilterFrame"
        )

        # Tier gồm:
        # label + khoảng cách 6px + list 102px
        # tổng chiều cao khoảng 124px.
        #
        # Khung cao 126px để border chỉ thấp hơn
        # mép dưới của Tier khoảng 2px.
        # Cũ: 126px.
        # Tăng thêm 14px dành cho dòng hướng dẫn.
        chart_filter_frame.setFixedSize(
            420,
            140,
        )

        chart_filter_layout = QHBoxLayout(
            chart_filter_frame
        )

        # Không tạo khoảng trống phía trên.
        # Chỉ chừa 2px phía dưới cho border.
        # 14px phía trên dành cho dòng hướng dẫn.
        # 2px phía dưới để border bao trọn list.
        chart_filter_layout.setContentsMargins(
            8,
            14,
            8,
            2,
        )

        chart_filter_layout.setSpacing(
            44
        )

        chart_filter_layout.addLayout(
            scrap_filter_layout
        )

        chart_filter_layout.addLayout(
            model_filter_layout
        )

        # Dòng hướng dẫn được đặt trong khoảng trống
        # giữa tiêu đề Scrap Code và Model.
        #
        # Label không được add vào layout nên không
        # làm thay đổi chiều cao của toàn bộ filter.
        chart_filter_hint = QLabel(
            "Chọn để vẽ biểu đồ",
            chart_filter_frame,
        )

        chart_filter_hint.setObjectName(
            "chartFilterHint"
        )

        chart_filter_hint.setAlignment(
            Qt.AlignCenter
        )

        # Scrap Code bắt đầu từ x=8, rộng 180px.
        # Model bắt đầu từ x=232.
        # Label nằm trong khoảng trống giữa hai tiêu đề.
        # Căn giữa theo chiều ngang của khung 420px:
        # (420 - 160) / 2 = 130.
        chart_filter_hint.setGeometry(
            130,
            0,
            160,
            14,
        )

        chart_filter_hint.raise_()


        # Thứ tự hiển thị chính xác:
        # Date/EQP -> Tier -> Scrap Code/Model.
        filters_row_layout.addLayout(
            left_filter_layout,
            0,
        )

        filters_row_layout.addSpacing(
            48
        )

        filters_row_layout.addLayout(
            tier_filter_layout,
            0,
        )

        filters_row_layout.addSpacing(
            48
        )

        filters_row_layout.addWidget(
            chart_filter_frame,
            0,
            Qt.AlignTop,
        )

        compact_filter_layout.addLayout(
            filters_row_layout
        )

        compact_filter_layout.addLayout(
            filters_row_layout
        )

        # Hàng chứa ba nút.
        button_layout = QHBoxLayout()

        # Căn mép nút Import PRIME với Date From/EQP
        # và mép nút Apply Filter với Scrap Code.
        button_layout.setContentsMargins(
            6,
            0,
            6,
            0,
        )

        button_layout.setSpacing(12)

        self.import_prime_button = QPushButton(
            "Import PRIME"
        )

        self.import_cum_button = QPushButton(
            "Import CUM"
        )

        self.apply_filter_button = QPushButton(
            "Apply Filter"
        )

        self.import_prime_button.setFixedSize(
            140,
            34,
        )

        self.import_cum_button.setFixedSize(
            140,
            34,
        )

        self.apply_filter_button.setFixedSize(
            140,
            34,
        )

        button_layout.addWidget(
            self.import_prime_button
        )

        button_layout.addWidget(
            self.import_cum_button
        )

        button_layout.addStretch()

        button_layout.addWidget(
            self.apply_filter_button
        )

        compact_filter_layout.addLayout(
            button_layout
        )

        # Toàn bộ cụm filter nằm bên trái QFrame.
        # Phần chiều ngang còn thừa bên phải được để trống.
        frame_layout.addWidget(
            compact_filter_widget,
            alignment=Qt.AlignLeft,
        )

        # Giữ QFrame nằm bên trái và không kéo rộng hết màn hình.
        main_layout.addWidget(
            filter_frame,
            alignment=Qt.AlignLeft | Qt.AlignTop,
        )

        # Phần còn lại của màn hình để trống.
        main_layout.addStretch()

        # Style chỉ áp dụng cho frame filter và widget bên trong.
        self.setStyleSheet(
            """
            QFrame#filterFrame {
                background-color: #F8FAFC;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
            }

            QFrame#filterFrame QLabel {
                color: #1E293B;
                background-color: transparent;
                border: none;
                font-size: 13px;
                font-weight: 400;
            }

            QFrame#filterFrame QDateEdit,
            QFrame#filterFrame QComboBox {
                color: #0F172A;
                background-color: white;
                border: 1px solid #CBD5E1;
                border-radius: 4px;
                padding-left: 8px;
                font-size: 13px;
            }

            QFrame#filterFrame QDateEdit:hover,
            QFrame#filterFrame QComboBox:hover {
                border-color: #94A3B8;
            }

            QFrame#filterFrame QDateEdit:focus,
            QFrame#filterFrame QComboBox:focus {
                border-color: #1976D2;
            }

            QFrame#filterFrame QComboBox QAbstractItemView {
                min-width: 200px;
                color: #0F172A;
                background-color: white;
                border: 1px solid #CBD5E1;
                font-size: 13px;
                outline: none;
                selection-color: white;
                selection-background-color: #1976D2;
            }

            QFrame#filterFrame QListWidget {
                color: #0F172A;
                background-color: white;
                border: 1px solid #CBD5E1;
                border-radius: 4px;
                font-size: 13px;
            }
            
            QFrame#chartFilterFrame {
                background-color: #EEF4FF;
                border: 1px solid #94A3B8;
                border-radius: 4px;
            }
            
            QFrame#chartFilterFrame QLabel {
                background-color: transparent;
                border: none;
            }
                        
            QFrame#chartFilterFrame QLabel#chartFilterHint {
                color: #475569;
                # background-color: #EEF4FF;
                border: none;
                font-size: 10px;
                font-weight: 400;
                padding: 0 0px;
            }
            QFrame#filterFrame QPushButton {
                color: white;
                background-color: #1976D2;
                border: 1px solid #1565C0;
                border-radius: 4px;
                font-size: 13px;
                font-weight: 600;
            }

            QFrame#filterFrame QPushButton:hover { 
                background-color: #42A5F5; 
                border-color: #1976D2; 
            }

            QFrame#filterFrame QPushButton:pressed {
                background-color: #0D47A1;
            }

            QFrame#filterFrame QPushButton:disabled {
                color: #E2E8F0;
                background-color: #90CAF9;
                border-color: #90CAF9;
            }
            """
        )

        self.from_date_edit.dateChanged.connect(
            self._on_date_range_changed
        )

        self.to_date_edit.dateChanged.connect(
            self._on_date_range_changed
        )

        self.scrap_code_list.itemChanged.connect(
            self._on_scrap_code_item_changed
        )

        self.tier_list.itemChanged.connect(
            self._on_tier_item_changed
        )
        self.model_list.itemChanged.connect(
            self._on_model_item_changed
        )

        self.import_prime_button.clicked.connect(
            self.import_prime_clicked
        )

        self.import_cum_button.clicked.connect(
            self.import_cum_clicked
        )

        self.apply_filter_button.clicked.connect(
            self._emit_filter_criteria
        )


    def _on_date_range_changed(
            self,
    ) -> None:
        """Đảm bảo ngày From không lớn hơn ngày To."""

        from_date = self.from_date_edit.date()
        to_date = self.to_date_edit.date()

        if from_date > to_date:
            if self.sender() is self.from_date_edit:
                self.to_date_edit.setDate(from_date)
            else:
                self.from_date_edit.setDate(to_date)

    def load_options(
        self,
        result,
    ) -> None:
        """Nạp EQP, Chamber, Scrap code và Tier từ worker."""

        self._load_eqp_options(
            result.eqps
        )

        self._load_chamber_options(
            result.chambers
        )

        self._load_scrap_code_options(
            result.scrap_codes
        )

        self._load_tier_options(
            result.tiers
        )
        self._load_model_options(
            result.models
        )

    def _load_eqp_options(
        self,
        eqps: list[str],
    ) -> None:
        """Nạp danh sách EQP và đặt mặc định ở trạng thái chưa chọn."""

        self.eqp_combo.blockSignals(True)

        try:
            self.eqp_combo.clear()

            self.eqp_combo.addItem(
                "Chọn EQP",
                None,
            )

            for eqp in eqps:
                self.eqp_combo.addItem(
                    eqp,
                    eqp,
                )

        finally:
            self.eqp_combo.blockSignals(False)

    def _load_chamber_options(
        self,
        chambers: list[int],
    ) -> None:
        """Nạp danh sách Chamber và đặt mặc định ở trạng thái chưa chọn."""

        self.chamber_combo.blockSignals(True)

        try:
            self.chamber_combo.clear()

            self.chamber_combo.addItem(
                "Chọn Chamber",
                None,
            )

            for chamber in chambers:
                self.chamber_combo.addItem(
                    f"Chamber {chamber}",
                    chamber,
                )

        finally:
            self.chamber_combo.blockSignals(False)

    def _load_scrap_code_options(
        self,
        scrap_codes: list[str],
    ) -> None:
        """Nạp Scrap code dạng checkbox kèm lựa chọn Select All."""

        self._updating_scrap_selection = True

        try:
            self.scrap_code_list.clear()

            select_all_item = QListWidgetItem(
                "Select All"
            )

            select_all_item.setFlags(
                select_all_item.flags()
                | Qt.ItemIsUserCheckable
            )

            select_all_item.setCheckState(
                Qt.Unchecked
            )

            self.scrap_code_list.addItem(
                select_all_item
            )

            for scrap_code in scrap_codes:
                item = QListWidgetItem(
                    scrap_code
                )

                item.setData(
                    Qt.UserRole,
                    scrap_code,
                )

                item.setFlags(
                    item.flags()
                    | Qt.ItemIsUserCheckable
                )

                item.setCheckState(
                    Qt.Unchecked
                )

                self.scrap_code_list.addItem(item)

        finally:
            self._updating_scrap_selection = False

    def _load_model_options(
            self,
            models: list[str],
    ) -> None:
        """Nạp Model dạng checkbox kèm Select All."""

        self._updating_model_selection = True

        try:
            self.model_list.clear()

            select_all_item = QListWidgetItem(
                "Select All"
            )

            select_all_item.setFlags(
                select_all_item.flags()
                | Qt.ItemIsUserCheckable
            )

            select_all_item.setCheckState(
                Qt.Unchecked
            )

            self.model_list.addItem(
                select_all_item
            )

            for model in models:
                item = QListWidgetItem(model)

                item.setData(
                    Qt.UserRole,
                    model,
                )

                item.setFlags(
                    item.flags()
                    | Qt.ItemIsUserCheckable
                )

                item.setCheckState(
                    Qt.Unchecked
                )

                self.model_list.addItem(item)

        finally:
            self._updating_model_selection = False

    def _on_model_item_changed(
            self,
            changed_item: QListWidgetItem,
    ) -> None:
        """Đồng bộ Select All và từng Model."""

        if self._updating_model_selection:
            return

        self._updating_model_selection = True

        try:
            changed_row = self.model_list.row(
                changed_item
            )

            if changed_row == 0:
                new_state = (
                    Qt.Checked
                    if changed_item.checkState()
                       == Qt.Checked
                    else Qt.Unchecked
                )

                for index in range(
                        1,
                        self.model_list.count(),
                ):
                    self.model_list.item(
                        index
                    ).setCheckState(
                        new_state
                    )

                return

            total_count = (
                    self.model_list.count() - 1
            )

            checked_count = sum(
                1
                for index in range(
                    1,
                    self.model_list.count(),
                )
                if self.model_list.item(
                    index
                ).checkState() == Qt.Checked
            )

            self.model_list.item(0).setCheckState(
                Qt.Checked
                if (
                        total_count > 0
                        and checked_count == total_count
                )
                else Qt.Unchecked
            )

        finally:
            self._updating_model_selection = False

    def _get_selected_models(
            self,
    ) -> list[str]:
        """Lấy danh sách Model đang được tick."""

        return [
            self.model_list.item(index).data(
                Qt.UserRole
            )
            for index in range(
                1,
                self.model_list.count(),
            )
            if self.model_list.item(
                index
            ).checkState() == Qt.Checked
        ]
    def _on_scrap_code_item_changed(
        self,
        changed_item: QListWidgetItem,
    ) -> None:
        """Đồng bộ trạng thái giữa Select All và từng Scrap code."""

        if self._updating_scrap_selection:
            return

        self._updating_scrap_selection = True

        try:
            changed_row = self.scrap_code_list.row(
                changed_item
            )

            if changed_row == 0:
                is_checked = (
                    changed_item.checkState()
                    == Qt.Checked
                )

                for index in range(
                    1,
                    self.scrap_code_list.count(),
                ):
                    self.scrap_code_list.item(
                        index
                    ).setCheckState(
                        Qt.Checked
                        if is_checked
                        else Qt.Unchecked
                    )

                return

            total_count = (
                self.scrap_code_list.count() - 1
            )

            checked_count = sum(
                1
                for index in range(
                    1,
                    self.scrap_code_list.count(),
                )
                if self.scrap_code_list.item(
                    index
                ).checkState() == Qt.Checked
            )

            select_all_item = self.scrap_code_list.item(0)

            select_all_item.setCheckState(
                Qt.Checked
                if (
                    total_count > 0
                    and checked_count == total_count
                )
                else Qt.Unchecked
            )

        finally:
            self._updating_scrap_selection = False

    def _load_tier_options(
            self,
            tiers: list[str | None],
    ) -> None:
        """Nạp Tier dạng checkbox và mặc định chọn tất cả."""

        self._updating_tier_selection = True

        try:
            self.tier_list.clear()

            select_all_item = QListWidgetItem(
                "Select All"
            )

            select_all_item.setFlags(
                select_all_item.flags()
                | Qt.ItemIsUserCheckable
            )

            select_all_item.setCheckState(
                Qt.Checked
            )

            self.tier_list.addItem(
                select_all_item
            )

            for tier in tiers:
                display_text = (
                    "NULL"
                    if tier is None
                    else str(tier)
                )

                item = QListWidgetItem(
                    display_text
                )

                item.setData(
                    Qt.UserRole,
                    tier,
                )

                item.setFlags(
                    item.flags()
                    | Qt.ItemIsUserCheckable
                )

                item.setCheckState(
                    Qt.Checked
                )

                self.tier_list.addItem(
                    item
                )

        finally:
            self._updating_tier_selection = False

    def _on_tier_item_changed(
        self,
        changed_item: QListWidgetItem,
    ) -> None:
        """Đồng bộ trạng thái Select All và từng Tier."""

        if self._updating_tier_selection:
            return

        self._updating_tier_selection = True

        try:
            changed_row = self.tier_list.row(changed_item)

            if changed_row == 0:
                new_state = (
                    Qt.Checked
                    if changed_item.checkState() == Qt.Checked
                    else Qt.Unchecked
                )

                for index in range(1, self.tier_list.count()):
                    self.tier_list.item(index).setCheckState(new_state)
                return

            total_count = self.tier_list.count() - 1
            checked_count = sum(
                1
                for index in range(1, self.tier_list.count())
                if self.tier_list.item(index).checkState() == Qt.Checked
            )

            self.tier_list.item(0).setCheckState(
                Qt.Checked
                if total_count > 0 and checked_count == total_count
                else Qt.Unchecked
            )

        finally:
            self._updating_tier_selection = False

    def _emit_filter_criteria(
        self,
    ) -> None:
        """Tạo FilterCriteria hiện tại và gửi ra MainWindow."""

        criteria = FilterCriteria(
            date_from=self.from_date_edit.date().toString(
                "yyyyMMdd"
            ),
            date_to=self.to_date_edit.date().toString(
                "yyyyMMdd"
            ),
            selected_date=None,
            eqp=self.eqp_combo.currentData(),
            chamber=self.chamber_combo.currentData(),
            scrap_codes=self._get_selected_scrap_codes(),
            tiers=self._get_selected_tiers(),
            models=self._get_selected_models(),
        )

        self.filter_applied.emit(criteria)

    def _get_selected_scrap_codes(
        self,
    ) -> list[str]:
        """Lấy danh sách Scrap code đang được người dùng tick."""

        selected_codes = []

        for index in range(
            1,
            self.scrap_code_list.count(),
        ):
            item = self.scrap_code_list.item(index)

            if item.checkState() == Qt.Checked:
                selected_codes.append(
                    item.data(Qt.UserRole)
                )

        return selected_codes

    def _get_selected_tiers(
            self,
    ) -> list[str | None]:
        """Lấy các Tier đang được tick, bao gồm NULL."""

        selected_tiers: list[str | None] = []

        for index in range(
                1,
                self.tier_list.count(),
        ):
            item = self.tier_list.item(index)

            if item.checkState() == Qt.Checked:
                selected_tiers.append(
                    item.data(Qt.UserRole)
                )

        return selected_tiers

    def set_import_buttons_enabled(
        self,
        is_enabled: bool,
    ) -> None:
        """Bật hoặc tắt đồng thời hai nút Import."""

        self.import_prime_button.setEnabled(
            is_enabled
        )

        self.import_cum_button.setEnabled(
            is_enabled
        )
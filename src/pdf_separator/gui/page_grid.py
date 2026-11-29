"""Virtualized visual page thumbnail grid with squarish glass cards & 1-click overrides."""

from __future__ import annotations

from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QPoint,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QListView,
    QMenu,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from pdf_separator.engine import ClassificationSummary, PageClassification, PageTelemetry
from pdf_separator.gui.theme import GlassPalette, parse_qcolor

ROLE_PAGE_INDEX = Qt.ItemDataRole.UserRole + 1
ROLE_CLASSIFICATION = Qt.ItemDataRole.UserRole + 2
ROLE_THUMBNAIL = Qt.ItemDataRole.UserRole + 3


class PageGridModel(QAbstractListModel):
    """Backing list model supporting instant filtering and lazy QPixmap thumbnail caching."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._telemetries: list[PageTelemetry] = []
        self._summary: ClassificationSummary | None = None
        self._filter_mode: str = "all"  # all, color, bw, paired, manual
        self._visible_indices: list[int] = []
        self._pixmap_cache: dict[int, QPixmap] = {}

    def set_document(
        self,
        telemetries: list[PageTelemetry],
        summary: ClassificationSummary,
    ) -> None:
        self.beginResetModel()
        self._telemetries = telemetries
        self._summary = summary
        self._pixmap_cache.clear()
        self._rebuild_visible()
        self.endResetModel()

    def update_summary(self, summary: ClassificationSummary) -> None:
        old_visible = list(self._visible_indices)
        self._summary = summary
        self._rebuild_visible()
        if self._visible_indices == old_visible and self._visible_indices:
            self.dataChanged.emit(
                self.index(0, 0),
                self.index(len(self._visible_indices) - 1, 0),
                [ROLE_CLASSIFICATION],
            )
        else:
            self.beginResetModel()
            self.endResetModel()

    def set_filter(self, filter_mode: str) -> None:
        if filter_mode == self._filter_mode:
            return
        self.beginResetModel()
        self._filter_mode = filter_mode
        self._rebuild_visible()
        self.endResetModel()

    @property
    def filter_mode(self) -> str:
        return self._filter_mode

    def _rebuild_visible(self) -> None:
        if self._summary is None:
            self._visible_indices = []
            return
        if self._filter_mode == "color":
            self._visible_indices = list(self._summary.color_pages)
        elif self._filter_mode == "bw":
            self._visible_indices = list(self._summary.bw_pages)
        elif self._filter_mode == "paired":
            self._visible_indices = list(self._summary.paired_pages)
        elif self._filter_mode == "manual":
            self._visible_indices = list(self._summary.manual_pages)
        else:
            self._visible_indices = list(range(self._summary.total_pages))

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802, B008
        if parent.isValid():
            return 0
        return len(self._visible_indices)

    def row_for_page(self, page_index: int) -> int:
        try:
            return self._visible_indices.index(page_index)
        except ValueError:
            return -1

    def page_at_row(self, row: int) -> int | None:
        if 0 <= row < len(self._visible_indices):
            return self._visible_indices[row]
        return None

    def _get_pixmap(self, page_index: int) -> QPixmap:
        pix = self._pixmap_cache.get(page_index)
        if pix is not None:
            return pix
        pix = QPixmap()
        if 0 <= page_index < len(self._telemetries):
            raw = self._telemetries[page_index].thumbnail_png
            if raw:
                pix.loadFromData(raw, "PNG")
        self._pixmap_cache[page_index] = pix
        return pix

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if not index.isValid() or self._summary is None:
            return None
        row = index.row()
        if row < 0 or row >= len(self._visible_indices):
            return None
        page_idx = self._visible_indices[row]
        if role == ROLE_PAGE_INDEX:
            return page_idx
        if role == ROLE_CLASSIFICATION:
            return self._summary.pages[page_idx]
        if role == ROLE_THUMBNAIL:
            return self._get_pixmap(page_idx)
        if role == Qt.ItemDataRole.DisplayRole:
            return f"Page {page_idx + 1}"
        if role == Qt.ItemDataRole.ToolTipRole:
            cls = self._summary.pages[page_idx]
            pct = cls.color_fraction * 100.0
            extra = ""
            if cls.paired_with is not None and not cls.raw_is_color:
                extra = f"\nPaired with Color page {cls.paired_with + 1} (2-sided sheet)"
            elif cls.override is not None:
                extra = "\nManually overridden (click badge or press Space to toggle)"
            return (
                f"Page {page_idx + 1}\n"
                f"Status: {'Color' if cls.final_is_color else 'B&W'}\n"
                f"Color area: {pct:.2f}% | Peak chroma: {cls.peak_chroma}/255"
                f"{extra}\n"
                "Double-click or press Space to toggle Color / B&W"
            )
        return None


class PageCardDelegate(QStyledItemDelegate):
    """Paints crisp squarish frosted glass thumbnail tiles with legible classification badges."""

    def __init__(self, palette: GlassPalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._card_size = QSize(164, 224)

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:  # noqa: N802
        return self._card_size

    def badge_rect_for_card(self, card_rect: QRectF) -> QRectF:
        return QRectF(card_rect.right() - 78, card_rect.bottom() - 28, 70, 20)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex,
    ) -> None:
        cls: PageClassification | None = index.data(ROLE_CLASSIFICATION)
        pix: QPixmap | None = index.data(ROLE_THUMBNAIL)
        if cls is None:
            return

        p = self._palette
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        is_hover = bool(option.state & QStyle.StateFlag.State_MouseOver)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        card = QRectF(option.rect).adjusted(6, 6, -6, -6)
        path = QPainterPath()
        path.addRoundedRect(card, 7.0, 7.0)

        # 1. Low-tint translucent Liquid Glass card surface
        card_fill = parse_qcolor(p.card_hover_tint if (is_hover or is_selected) else p.card_tint)
        painter.fillPath(path, card_fill)

        # 2. Dual inset specular rim (full edge + directional top-left catchlight)
        painter.setPen(QPen(parse_qcolor(p.glass_edge), 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        spec = QLinearGradient(card.topLeft(), card.bottomRight())
        spec.setColorAt(0.0, parse_qcolor(p.glass_specular))
        spec.setColorAt(0.30, QColor(255, 255, 255, 0))
        spec.setColorAt(0.75, QColor(255, 255, 255, 0))
        spec.setColorAt(1.0, parse_qcolor(p.glass_specular_bounce))
        painter.setPen(QPen(spec, 1.1))
        painter.drawRoundedRect(card.adjusted(0.8, 0.8, -0.8, -0.8), 6.2, 6.2)

        if is_selected:
            sel_pen = QPen(parse_qcolor(p.track_fill), 1.8)
            painter.setPen(sel_pen)
            painter.drawRoundedRect(card.adjusted(1.0, 1.0, -1.0, -1.0), 6.0, 6.0)

        # 3. Thumbnail frame (squarish 4px corners, clean paper sheet presentation)
        thumb_box = QRectF(card.left() + 8, card.top() + 8, card.width() - 16, card.height() - 50)
        sheet_bg = QColor("#D8D9DE" if p.mode == "light" else "#121215")
        sheet_bg.setAlpha(150)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(sheet_bg)
        painter.drawRoundedRect(thumb_box, 4.0, 4.0)

        if pix is not None and not pix.isNull():
            scaled = pix.scaled(
                int(thumb_box.width() - 4),
                int(thumb_box.height() - 4),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            tx = thumb_box.left() + (thumb_box.width() - scaled.width()) / 2
            ty = thumb_box.top() + (thumb_box.height() - scaled.height()) / 2
            paper_rect = QRectF(tx, ty, scaled.width(), scaled.height())
            painter.drawPixmap(int(tx), int(ty), scaled)
            painter.setPen(QPen(QColor(15, 23, 42, 48), 1.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(paper_rect)

        # Subtle top-left manual tag if overridden
        if cls.override is not None:
            tag_rect = QRectF(thumb_box.left() + 5, thumb_box.top() + 5, 52, 16)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(parse_qcolor(p.badge_manual_bg))
            painter.drawRoundedRect(tag_rect, 3.0, 3.0)
            tag_font = QFont(option.font)
            tag_font.setPointSize(7)
            tag_font.setWeight(QFont.Weight.Bold)
            painter.setFont(tag_font)
            painter.setPen(parse_qcolor(p.badge_manual_fg))
            painter.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, "MANUAL")

        # 4. Footer: Page number + Color Area % on left, crisp status badge on right
        footer_y = card.bottom() - 36
        title_font = QFont(option.font)
        title_font.setPointSize(9)
        title_font.setWeight(QFont.Weight.Bold)
        painter.setFont(title_font)
        painter.setPen(QColor(p.ink_primary))
        painter.drawText(
            QRectF(card.left() + 9, footer_y, 70, 17),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"Page {cls.page_index + 1}",
        )

        sub_font = QFont(option.font)
        sub_font.setPointSize(8)
        painter.setFont(sub_font)
        painter.setPen(QColor(p.ink_subtle))
        if cls.paired_with is not None and not cls.raw_is_color:
            sub_text = f"w/ p.{cls.paired_with + 1}"
        else:
            sub_text = f"{cls.color_fraction * 100:.2f}%"
        painter.drawText(
            QRectF(card.left() + 9, footer_y + 15, 70, 15),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            sub_text,
        )

        # Quiet frosted semantic micro-badge (dot + crisp text, zero screaming neon blocks)
        badge_rect = self.badge_rect_for_card(card)
        kind = cls.badge_kind
        if kind in ("color", "manual_color"):
            bg, fg, dot, label = p.badge_color_bg, p.badge_color_fg, p.badge_color_dot, "COLOR"
        elif kind == "paired":
            bg, fg, dot, label = p.badge_paired_bg, p.badge_paired_fg, p.badge_paired_dot, "PAIRED"
        else:
            bg, fg, dot, label = p.badge_bw_bg, p.badge_bw_fg, p.badge_bw_dot, "B&W"

        painter.setPen(QPen(parse_qcolor(p.divider), 0.9))
        painter.setBrush(parse_qcolor(bg))
        painter.drawRoundedRect(badge_rect, 4.0, 4.0)

        # Subtle 5px status dot on left of badge
        dot_x = badge_rect.left() + 7.5
        dot_y = badge_rect.center().y()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(parse_qcolor(dot))
        painter.drawEllipse(QRectF(dot_x - 2.6, dot_y - 2.6, 5.2, 5.2))

        b_font = QFont(option.font)
        b_font.setPointSize(7)
        b_font.setWeight(QFont.Weight.Bold)
        painter.setFont(b_font)
        painter.setPen(parse_qcolor(fg))
        text_rect = QRectF(badge_rect.left() + 14, badge_rect.top(), badge_rect.width() - 16, badge_rect.height())
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, label)

        painter.restore()


class PageGridView(QListView):
    """Interactive virtualized thumbnail grid supporting click-badge, Spacebar & context overrides."""

    pageSelected = Signal(int)
    pageToggleRequested = Signal(int)
    pageOverrideRequested = Signal(int, object)  # (page_index, True | False | None)
    resetAllOverridesRequested = Signal()

    def __init__(self, palette: GlassPalette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._palette = palette
        self._delegate = PageCardDelegate(palette, self)
        self.setItemDelegate(self._delegate)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setMovement(QListView.Movement.Static)
        self.setUniformItemSizes(True)
        self.setSpacing(4)
        self.setMouseTracking(True)
        self.setSelectionMode(QListView.SelectionMode.SingleSelection)
        self.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.verticalScrollBar().setSingleStep(24)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._open_context_menu)
        self.doubleClicked.connect(self._on_double_click)

    def set_palette_tokens(self, palette: GlassPalette) -> None:
        self._palette = palette
        self._delegate.set_palette_tokens(palette)
        self.viewport().update()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        model = self.model()
        if isinstance(model, PageGridModel) and model.rowCount() == 0:
            messages = {
                "manual": ("No manual overrides yet", "Double-click any page thumbnail, click its badge, or press Space to override."),
                "paired": ("No duplex-paired pages", "Enable 2-Sided Printing Mode to pair B&W back pages with Color fronts."),
                "color": ("No color pages detected", "Try switching sensitivity to High or lowering the thresholds on the right."),
                "bw": ("No B&W pages detected", "Try switching sensitivity to Strict or raising the thresholds on the right."),
            }
            title, subtitle = messages.get(
                model.filter_mode,
                ("No pages to display", "Open or drop a PDF document to inspect pages."),
            )
            p = QPainter(self.viewport())
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            rect = QRectF(self.viewport().rect())
            cy = rect.center().y() - 18

            t_font = QFont(self.font())
            t_font.setPointSize(12)
            t_font.setWeight(QFont.Weight.DemiBold)
            p.setFont(t_font)
            p.setPen(QColor(self._palette.ink_primary))
            p.drawText(QRectF(24, cy, rect.width() - 48, 24), Qt.AlignmentFlag.AlignCenter, title)

            s_font = QFont(self.font())
            s_font.setPointSize(9)
            p.setFont(s_font)
            p.setPen(QColor(self._palette.ink_subtle))
            p.drawText(
                QRectF(40, cy + 26, rect.width() - 80, 40),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
                subtitle,
            )
            p.end()

    def selectionChanged(self, selected, deselected) -> None:  # noqa: N802
        super().selectionChanged(selected, deselected)
        indexes = self.selectedIndexes()
        if indexes:
            page_idx = indexes[0].data(ROLE_PAGE_INDEX)
            if page_idx is not None:
                self.pageSelected.emit(int(page_idx))

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            idx = self.indexAt(pos)
            if idx.isValid():
                visual = QRectF(self.visualRect(idx)).adjusted(6, 6, -6, -6)
                badge = self._delegate.badge_rect_for_card(visual)
                if badge.contains(event.position()):
                    self.setCurrentIndex(idx)
                    page_idx = idx.data(ROLE_PAGE_INDEX)
                    if page_idx is not None:
                        self.pageToggleRequested.emit(int(page_idx))
                    event.accept()
                    return
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Space:
            indexes = self.selectedIndexes()
            if indexes:
                page_idx = indexes[0].data(ROLE_PAGE_INDEX)
                if page_idx is not None:
                    self.pageToggleRequested.emit(int(page_idx))
                    event.accept()
                    return
        super().keyPressEvent(event)

    def _on_double_click(self, index: QModelIndex) -> None:
        page_idx = index.data(ROLE_PAGE_INDEX)
        if page_idx is not None:
            self.pageToggleRequested.emit(int(page_idx))

    def _open_context_menu(self, pos: QPoint) -> None:
        idx = self.indexAt(pos)
        if not idx.isValid():
            return
        page_idx = idx.data(ROLE_PAGE_INDEX)
        if page_idx is None:
            return
        self.setCurrentIndex(idx)

        menu = QMenu(self)
        act_color = menu.addAction(f"Force Page {page_idx + 1} as Color")
        act_bw = menu.addAction(f"Force Page {page_idx + 1} as B&W")
        act_auto = menu.addAction(f"Reset Page {page_idx + 1} to Auto")
        menu.addSeparator()
        act_reset_all = menu.addAction("Reset All Manual Overrides")

        chosen = menu.exec(self.viewport().mapToGlobal(pos))
        if chosen == act_color:
            self.pageOverrideRequested.emit(int(page_idx), True)
        elif chosen == act_bw:
            self.pageOverrideRequested.emit(int(page_idx), False)
        elif chosen == act_auto:
            self.pageOverrideRequested.emit(int(page_idx), None)
        elif chosen == act_reset_all:
            self.resetAllOverridesRequested.emit()

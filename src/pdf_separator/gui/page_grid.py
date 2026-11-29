"""Virtualized full-width non-glass page grid with even duplex columns & dashed sheet connectors.

Matches the redesign mockup:
- Quiet content layer (no glass on cards, no permanent box borders).
- Top (78px) & bottom (86px) scroll padding so thumbnails rest clear of floating glass bars
  and glide directly underneath them while scrolling.
- Dynamic even column count (2, 4, 6...) filling 100% width with zero blank right strip.
- Quiet B&W cards (page number only); exceptions stand out cleanly (spectrum dot for Color,
  link icon + 'With page N' + dashed sheet connector for Paired, amber pill for Review).
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QFont,
    QFontMetrics,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QAbstractScrollArea, QMenu, QWidget

from pdf_separator.engine import ClassificationSummary, PageClassification, PageTelemetry
from pdf_separator.gui.theme import ThemeTokens, parse_qcolor


class PageGridArea(QAbstractScrollArea):
    """High-performance virtualized responsive page thumbnail grid."""

    pageSelected = Signal(int)
    pageEnlargeRequested = Signal(int)
    pageOverrideRequested = Signal(int, object)  # (page_index, True | False | None)
    resetAllOverridesRequested = Signal()
    scrolled = Signal()

    TOP_PAD = 76
    BOTTOM_PAD = 86
    SIDE_PAD = 20
    GAP_X = 22
    GAP_Y = 18

    def __init__(self, tokens: ThemeTokens, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tokens = tokens
        self._telemetries: list[PageTelemetry] = []
        self._summary: ClassificationSummary | None = None
        self._filter_mode: str = "all"  # all, color, bw, review, paired, edited
        self._visible_pages: list[int] = []
        self._pixmap_cache: dict[int, QPixmap] = {}

        self._selected_page: int | None = None
        self._hover_idx: int | None = None  # index inside _visible_pages
        self._target_thumb_size: int = 160
        self._transparent_canvas: bool = False

        self._cols: int = 4
        self._card_w: float = 160.0
        self._card_h: float = 250.0
        self._paper_h: float = 204.0

        self.setFrameShape(self.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.viewport().setMouseTracking(True)
        self.viewport().setAutoFillBackground(False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._open_context_menu)
        self.verticalScrollBar().valueChanged.connect(self._on_scroll)

    def _on_scroll(self, _val: int) -> None:
        self.viewport().update()
        self.scrolled.emit()

    def set_tokens(self, tokens: ThemeTokens) -> None:
        self._tokens = tokens
        self.viewport().update()

    def set_transparent_canvas(self, transparent: bool) -> None:
        self._transparent_canvas = bool(transparent)
        self.viewport().update()

    def set_document(self, telemetries: list[PageTelemetry], summary: ClassificationSummary) -> None:
        self._telemetries = telemetries
        self._summary = summary
        self._pixmap_cache.clear()
        self._rebuild_visible()
        self.verticalScrollBar().setValue(0)
        self._recompute_layout()
        self.viewport().update()

    def update_summary(self, summary: ClassificationSummary) -> None:
        self._summary = summary
        self._rebuild_visible()
        self._recompute_layout()
        self.viewport().update()

    def set_filter(self, mode: str) -> None:
        if mode == self._filter_mode:
            return
        self._filter_mode = mode
        self._rebuild_visible()
        self.verticalScrollBar().setValue(0)
        self._recompute_layout()
        self.viewport().update()

    @property
    def filter_mode(self) -> str:
        return self._filter_mode

    @property
    def visible_pages(self) -> list[int]:
        return list(self._visible_pages)

    def row_count(self) -> int:
        return len(self._visible_pages)

    def set_thumbnail_size(self, size: int) -> None:
        clamped = max(110, min(260, int(size)))
        if clamped != self._target_thumb_size:
            self._target_thumb_size = clamped
            self._recompute_layout()
            self.viewport().update()

    def set_selected_page(self, page_index: int | None, *, scroll_into_view: bool = False) -> None:
        self._selected_page = page_index
        if scroll_into_view and page_index is not None:
            self._ensure_page_visible(page_index)
        self.viewport().update()

    def _rebuild_visible(self) -> None:
        if self._summary is None:
            self._visible_pages = []
            return
        if self._filter_mode == "color":
            self._visible_pages = list(self._summary.color_pages)
        elif self._filter_mode == "bw":
            self._visible_pages = list(self._summary.bw_pages)
        elif self._filter_mode == "review":
            self._visible_pages = list(self._summary.review_pages)
        elif self._filter_mode == "paired":
            self._visible_pages = list(self._summary.paired_pages)
        elif self._filter_mode == "edited":
            self._visible_pages = list(self._summary.manual_pages)
        else:
            self._visible_pages = list(range(self._summary.total_pages))

    def _recompute_layout(self) -> None:
        vw = max(240, self.viewport().width())
        usable_w = max(200.0, float(vw - 2 * self.SIDE_PAD))
        # Even column count keeps duplex front & back sheets side by side
        approx = round((usable_w + self.GAP_X) / (self._target_thumb_size + self.GAP_X) / 2.0) * 2
        self._cols = max(2, int(approx))
        self._card_w = (usable_w - self.GAP_X * (self._cols - 1)) / self._cols
        inner_w = max(48.0, self._card_w - 16.0)
        self._paper_h = inner_w * (297.0 / 210.0)
        self._card_h = self._paper_h + 52.0

        count = len(self._visible_pages)
        rows = math.ceil(count / self._cols) if count > 0 else 0
        total_h = (
            self.TOP_PAD
            + rows * self._card_h
            + max(0, rows - 1) * self.GAP_Y
            + self.BOTTOM_PAD
        )
        vh = max(1, self.viewport().height())
        vbar = self.verticalScrollBar()
        vbar.setPageStep(vh)
        vbar.setSingleStep(36)
        vbar.setRange(0, max(0, int(math.ceil(total_h - vh))))

    def _card_rect(self, visible_idx: int) -> QRectF:
        row = visible_idx // self._cols
        col = visible_idx % self._cols
        x = self.SIDE_PAD + col * (self._card_w + self.GAP_X)
        y = self.TOP_PAD + row * (self._card_h + self.GAP_Y) - self.verticalScrollBar().value()
        return QRectF(x, y, self._card_w, self._card_h)

    def _hit_test(self, pos: QPointF) -> int | None:
        if not self._visible_pages:
            return None
        y_abs = pos.y() + self.verticalScrollBar().value() - self.TOP_PAD
        x_rel = pos.x() - self.SIDE_PAD
        if y_abs < 0 or x_rel < 0:
            return None
        row = int(y_abs // (self._card_h + self.GAP_Y))
        col = int(x_rel // (self._card_w + self.GAP_X))
        if col < 0 or col >= self._cols:
            return None
        idx = row * self._cols + col
        if idx < 0 or idx >= len(self._visible_pages):
            return None
        if self._card_rect(idx).contains(pos):
            return idx
        return None

    def _ensure_page_visible(self, page_index: int) -> None:
        try:
            vis_idx = self._visible_pages.index(page_index)
        except ValueError:
            return
        row = vis_idx // self._cols
        item_top = self.TOP_PAD + row * (self._card_h + self.GAP_Y)
        item_bot = item_top + self._card_h
        vbar = self.verticalScrollBar()
        cur = vbar.value()
        vh = self.viewport().height()
        if item_top - self.TOP_PAD < cur:
            vbar.setValue(max(0, int(item_top - self.TOP_PAD)))
        elif item_bot + self.BOTTOM_PAD > cur + vh:
            vbar.setValue(int(item_bot + self.BOTTOM_PAD - vh))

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

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._recompute_layout()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        hit = self._hit_test(event.position())
        if hit != self._hover_idx:
            self._hover_idx = hit
            self.viewport().setCursor(
                Qt.CursorShape.PointingHandCursor if hit is not None else Qt.CursorShape.ArrowCursor
            )
            self.viewport().update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self._hover_idx is not None:
            self._hover_idx = None
            self.viewport().update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            hit = self._hit_test(event.position())
            if hit is not None:
                page_idx = self._visible_pages[hit]
                self._selected_page = page_idx
                self.pageSelected.emit(page_idx)
                self.viewport().update()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            hit = self._hit_test(event.position())
            if hit is not None:
                page_idx = self._visible_pages[hit]
                self._selected_page = page_idx
                self.pageSelected.emit(page_idx)
                self.pageEnlargeRequested.emit(page_idx)
                event.accept()
                return
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if not self._visible_pages:
            super().keyPressEvent(event)
            return
        key = event.key()
        if key == Qt.Key.Key_Space and self._selected_page is not None:
            self.pageEnlargeRequested.emit(self._selected_page)
            event.accept()
            return
        step_map = {
            Qt.Key.Key_Right: 1,
            Qt.Key.Key_Left: -1,
            Qt.Key.Key_Down: self._cols,
            Qt.Key.Key_Up: -self._cols,
        }
        if key in step_map:
            delta = step_map[key]
            cur_pos = (
                self._visible_pages.index(self._selected_page)
                if self._selected_page in self._visible_pages
                else 0
            )
            nxt = max(0, min(len(self._visible_pages) - 1, cur_pos + delta))
            page_idx = self._visible_pages[nxt]
            self.set_selected_page(page_idx, scroll_into_view=True)
            self.pageSelected.emit(page_idx)
            event.accept()
            return
        super().keyPressEvent(event)

    def _open_context_menu(self, pos: QPoint) -> None:
        hit = self._hit_test(QPointF(pos))
        if hit is None:
            return
        page_idx = self._visible_pages[hit]
        self.set_selected_page(page_idx)
        self.pageSelected.emit(page_idx)

        menu = QMenu(self)
        act_look = menu.addAction(f"Enlarge Page {page_idx + 1}")
        menu.addSeparator()
        act_auto = menu.addAction("Print as Auto")
        act_color = menu.addAction("Print as Color")
        act_bw = menu.addAction("Print as B&W")
        menu.addSeparator()
        act_reset_all = menu.addAction("Clear All Page Edits")

        chosen = menu.exec(self.viewport().mapToGlobal(pos))
        if chosen == act_look:
            self.pageEnlargeRequested.emit(page_idx)
        elif chosen == act_auto:
            self.pageOverrideRequested.emit(page_idx, None)
        elif chosen == act_color:
            self.pageOverrideRequested.emit(page_idx, True)
        elif chosen == act_bw:
            self.pageOverrideRequested.emit(page_idx, False)
        elif chosen == act_reset_all:
            self.resetAllOverridesRequested.emit()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        t = self._tokens
        vw = self.viewport().width()
        vh = self.viewport().height()
        if not self._transparent_canvas:
            p.fillRect(0, 0, vw, vh, QColor(t.canvas))

        if self._summary is None or not self._visible_pages:
            self._paint_empty(p, vw, vh)
            p.end()
            return

        scroll_y = self.verticalScrollBar().value()
        row_stride = self._card_h + self.GAP_Y
        first_row = max(0, int((scroll_y - self.TOP_PAD) // row_stride) - 1)
        last_row = int((scroll_y + vh - self.TOP_PAD) // row_stride) + 1
        start_i = first_row * self._cols
        end_i = min(len(self._visible_pages), (last_row + 1) * self._cols)

        for i in range(start_i, end_i):
            page_idx = self._visible_pages[i]
            cls = self._summary.pages[page_idx]
            card = self._card_rect(i)
            self._paint_card(p, card, cls, is_selected=(page_idx == self._selected_page), is_hover=(i == self._hover_idx))

            # Draw subtle dashed horizontal duplex sheet connector between front & back Color pairs
            if (
                self._summary.is_double_sided
                and (i % self._cols) < (self._cols - 1)
                and (page_idx % 2 == 0)  # 1-indexed odd front page
                and cls.final_is_color
                and (i + 1) < len(self._visible_pages)
                and self._visible_pages[i + 1] == page_idx + 1
            ):
                cy = card.top() + 8.0 + self._paper_h / 2.0
                x1 = card.right() - 1.0
                x2 = card.right() + self.GAP_X + 1.0
                dash_col = QColor(t.text2)
                dash_col.setAlpha(140)
                pen = QPen(dash_col, 1.8, Qt.PenStyle.DashLine)
                p.setPen(pen)
                p.drawLine(QPointF(x1, cy), QPointF(x2, cy))

        p.end()

    def _paint_empty(self, p: QPainter, vw: int, vh: int) -> None:
        messages = {
            "review": ("No pages need review", "All B&W pages are well below your color area limit."),
            "paired": ("No pages added for two-sided printing", "Turn on Two-sided printing in the Document tab to keep sheet pairs together."),
            "edited": ("No pages edited by you", "Select any page and choose Color or B&W in the Page inspector."),
            "color": ("No color pages detected", "Try raising detection sensitivity to High in the Document tab."),
            "bw": ("No B&W pages detected", "Try lowering detection sensitivity to Low in the Document tab."),
        }
        title, sub = messages.get(self._filter_mode, ("No pages match this filter", ""))
        cy = vh / 2.0 - 20.0
        f1 = QFont(self.font())
        f1.setPointSize(11)
        f1.setWeight(QFont.Weight.DemiBold)
        p.setFont(f1)
        p.setPen(QColor(self._tokens.text))
        p.drawText(QRectF(24, cy, vw - 48, 24), Qt.AlignmentFlag.AlignCenter, title)
        if sub:
            f2 = QFont(self.font())
            f2.setPointSize(9)
            p.setFont(f2)
            p.setPen(QColor(self._tokens.text2))
            p.drawText(
                QRectF(40, cy + 28, vw - 80, 44),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
                sub,
            )

    def _paint_card(
        self,
        p: QPainter,
        card: QRectF,
        cls: PageClassification,
        *,
        is_selected: bool,
        is_hover: bool,
    ) -> None:
        t = self._tokens
        path = QPainterPath()
        path.addRoundedRect(card, 10.0, 10.0)

        # Hover or Selected quiet background (no permanent card border!)
        if is_selected:
            p.fillPath(path, parse_qcolor(t.accent_soft))
            p.setPen(QPen(QColor(t.accent), 2.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(card.adjusted(1.0, 1.0, -1.0, -1.0), 9.0, 9.0)
        elif is_hover:
            p.fillPath(path, parse_qcolor(t.fill))

        # Crisp white paper page with soft drop shadow (2px paper corner)
        paper = QRectF(card.left() + 8.0, card.top() + 8.0, card.width() - 16.0, self._paper_h)
        shadow = paper.adjusted(0.0, 2.0, 0.0, 3.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 32 if t.mode == "light" else 76))
        p.drawRoundedRect(shadow, 2.5, 2.5)

        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(paper, 2.0, 2.0)

        pix = self._get_pixmap(cls.page_index)
        if not pix.isNull():
            scaled = pix.scaled(
                int(paper.width()),
                int(paper.height()),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            tx = paper.left() + (paper.width() - scaled.width()) / 2.0
            ty = paper.top() + (paper.height() - scaled.height()) / 2.0
            p.drawPixmap(int(tx), int(ty), scaled)

        p.setPen(QPen(QColor(0, 0, 0, 28), 0.7))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(paper, 2.0, 2.0)

        # Clean centered metadata row: Page number + subtle exception tag ONLY (B&W is unmarked!)
        meta_y = paper.bottom() + 7.0
        num_str = str(cls.page_index + 1)

        num_font = QFont(self.font())
        num_font.setPointSize(9)
        num_font.setWeight(QFont.Weight.DemiBold)
        fm_num = QFontMetrics(num_font)
        num_w = fm_num.horizontalAdvance(num_str)

        tag_font = QFont(self.font())
        tag_font.setPointSize(8)
        tag_font.setWeight(QFont.Weight.DemiBold if cls.needs_review else QFont.Weight.Normal)
        fm_tag = QFontMetrics(tag_font)

        is_paired = cls.paired_with is not None and not cls.raw_is_color
        tag_kind = "none"
        tag_text = ""
        if cls.needs_review:
            tag_kind = "review"
            tag_text = "Review"
        elif is_paired:
            tag_kind = "paired"
            tag_text = "Color"
        elif cls.final_is_color:
            tag_kind = "color"
            tag_text = "Color"

        gap = 6.0 if tag_kind != "none" else 0.0
        if tag_kind == "review":
            tag_w = fm_tag.horizontalAdvance(tag_text) + 14.0
        elif tag_kind in ("color", "paired"):
            tag_w = 13.0 + fm_tag.horizontalAdvance(tag_text)
        else:
            tag_w = 0.0

        total_w = num_w + gap + tag_w
        cx = card.center().x() - total_w / 2.0

        p.setFont(num_font)
        p.setPen(QColor(t.text))
        p.drawText(QRectF(cx, meta_y, num_w + 2, 18.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, num_str)

        tx = cx + num_w + gap
        if tag_kind == "review":
            pill = QRectF(tx, meta_y + 1.0, tag_w, 17.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(t.warn_bg))
            p.drawRoundedRect(pill, 8.5, 8.5)
            p.setFont(tag_font)
            p.setPen(QColor(t.warn))
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, tag_text)
        elif tag_kind == "color":
            # Small 9px multicolor spectrum dot + quiet "Color" label
            dot_rect = QRectF(tx, meta_y + 4.5, 9.0, 9.0)
            grad = QConicalGradient(dot_rect.center(), 0.0)
            grad.setColorAt(0.0, QColor("#E5484D"))
            grad.setColorAt(0.25, QColor("#F5A623"))
            grad.setColorAt(0.50, QColor("#2F9E68"))
            grad.setColorAt(0.75, QColor("#2878D0"))
            grad.setColorAt(1.0, QColor("#E5484D"))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(grad)
            p.drawEllipse(dot_rect)
            p.setFont(tag_font)
            p.setPen(QColor(t.text2))
            p.drawText(QRectF(tx + 12.0, meta_y, tag_w, 18.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, tag_text)
        elif tag_kind == "paired":
            # Crisp mini link icon + "Color"
            p.setPen(QPen(QColor(t.text2), 1.25))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(tx, meta_y + 6.0, 6.0, 5.0), 2.5, 2.5)
            p.drawRoundedRect(QRectF(tx + 4.0, meta_y + 6.0, 6.0, 5.0), 2.5, 2.5)
            p.setFont(tag_font)
            p.setPen(QColor(t.text2))
            p.drawText(QRectF(tx + 13.0, meta_y, tag_w, 18.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, tag_text)

        # Quiet second line ONLY when paired ("With page N") or edited ("Edited by you")
        sub = ""
        if is_paired and cls.paired_with is not None:
            sub = f"With page {cls.paired_with + 1}"
        elif cls.override is not None:
            sub = "Edited by you"

        if sub:
            sub_font = QFont(self.font())
            sub_font.setPointSize(8)
            p.setFont(sub_font)
            p.setPen(QColor(t.text2))
            p.drawText(
                QRectF(card.left() + 4.0, meta_y + 18.0, card.width() - 8.0, 16.0),
                Qt.AlignmentFlag.AlignCenter,
                sub,
            )

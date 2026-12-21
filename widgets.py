"""Shared Qt layout helpers and native two-line lists."""

from aqt.qt import (
    QComboBox, QDialogButtonBox, QLabel, QListWidget, QPalette, QRect, QSize,
    QSizePolicy, QStyle, QStyledItemDelegate, QStyleOptionButton,
    QStyleOptionViewItem, Qt, QVBoxLayout,
)


def dialog_layout(dialog):
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(22, 20, 22, 18)
    layout.setSpacing(14)
    return layout


def heading(text):
    label = QLabel(text)
    font = label.font()
    font.setBold(True)
    label.setFont(font)
    return label


def dialog_buttons(dialog, layout, title, save):
    box = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
    button = box.addButton(title, QDialogButtonBox.ButtonRole.AcceptRole)
    for action in box.buttons():
        action.setAutoDefault(False)
    button.setDefault(True)
    box.accepted.connect(save)
    box.rejected.connect(dialog.reject)
    layout.addWidget(box)
    return button


def fit_combo(combo):
    combo.setMinimumContentsLength(18)
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)


class _TwoLineDelegate(QStyledItemDelegate):
    """Keep native selection, focus and checkbox drawing around two text lines."""

    def sizeHint(self, option, index):
        return QSize(1, max(54, option.fontMetrics.height() * 2 + 18))

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        style = opt.widget.style()
        rect = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, opt, opt.widget)
        checkable = QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator
        has_check = opt.features & checkable
        if has_check:
            check = QStyleOptionButton()
            check.initFrom(opt.widget)
            check.rect = style.subElementRect(QStyle.SubElement.SE_ItemViewItemCheckIndicator, opt, opt.widget)
            check.state |= (QStyle.StateFlag.State_On if opt.checkState == Qt.CheckState.Checked
                            else QStyle.StateFlag.State_Off)
            opt.features &= ~checkable
        opt.text = " "
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        if has_check:
            painter.save()
            painter.translate(check.rect.topLeft())
            check.rect.moveTo(0, 0)
            style.drawControl(QStyle.ControlElement.CE_CheckBox, check, painter, opt.widget)
            painter.restore()
        painter.save()
        selected = opt.state & QStyle.StateFlag.State_Selected
        color = QPalette.ColorRole.HighlightedText if selected else QPalette.ColorRole.Text
        painter.setPen(opt.palette.color(color))
        rect.adjust(10, 0, -10, 0)
        for i, text in enumerate(index.data().split("\n", 1)):
            font = opt.font
            font.setBold(i == 0)
            painter.setFont(font)
            if i and not selected:
                painter.setOpacity(.72)
            line = QRect(rect.left(), rect.top() + i * rect.height() // 2,
                         rect.width(), rect.height() // 2)
            flags = Qt.AlignmentFlag.AlignLeft | (Qt.AlignmentFlag.AlignTop if i else Qt.AlignmentFlag.AlignBottom)
            line.translate(0, 1 if i else -1)
            painter.drawText(line, flags, painter.fontMetrics().elidedText(
                text, Qt.TextElideMode.ElideRight, line.width()))
        if index.row() and not selected:
            painter.setOpacity(.12)
            painter.drawLine(rect.left(), rect.top(), rect.right(), rect.top())
        painter.restore()


def two_line_list(parent, label):
    view = QListWidget(parent)
    view.setAccessibleName(label)
    view.setItemDelegate(_TwoLineDelegate(view))
    view.setUniformItemSizes(True)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    view.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
    view.setMinimumHeight(128)
    return view

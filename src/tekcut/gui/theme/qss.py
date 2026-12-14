"""The Qt style sheet for the glass themes. Colours come from palette.Theme; sizes follow the chosen font size."""
from __future__ import annotations

from string import Template

from .palette import Theme

_QSS = Template(r"""
* { font-family: "$font"; font-size: ${px}px; color: $text; outline: 0; }
QWidget { background: transparent; }
QToolTip { background: $menu_bg; color: $text; border: 1px solid $border; border-radius: 8px; padding: 6px 10px; }

QLabel { background: transparent; }
QLabel[role="h1"] { font-size: ${h1}px; font-weight: 600; }
QLabel[role="h2"] { font-size: ${h2}px; font-weight: 600; }
QLabel[role="title"] { font-size: ${px}px; font-weight: 600; }
QLabel[role="dim"] { color: $text_dim; }
QLabel[role="faint"] { color: $text_faint; font-size: ${small}px; }
QLabel[role="caption"] { color: $text_dim; font-size: ${small}px; }
QLabel[role="mono"] { font-family: "$mono"; font-size: ${small}px; color: $text_dim; }
QLabel[role="accent"] { color: $accent_fg; font-size: ${small}px; }
QLabel[role="eyebrow"] { color: $text_faint; font-size: ${tiny}px; font-weight: 600; letter-spacing: 1px; }
QLabel[chip] { border-radius: ${chip_r}px; padding: 2px 10px; font-size: ${tiny}px; font-weight: 600; border: 1px solid transparent; }
QLabel[chip="accent"] { background: $accent_soft; color: $accent_fg; border-color: $accent_soft; }
QLabel[chip="warn"] { background: $hover_bg; color: $warn; border-color: $border; }
QLabel[chip="danger"] { background: $hover_bg; color: $danger; border-color: $border; }
QLabel[chip="dim"] { background: $hover_bg; color: $text_dim; }

QPushButton { background: $field_bg; border: 1px solid $field_border; border-radius: ${pill_r}px; padding: 0 ${pad}px; min-height: ${ctl}px; max-height: ${ctl}px; font-weight: 500; }
QPushButton:hover { background: $hover_bg; border-color: $border_hot; }
QPushButton:pressed { background: $select_bg; }
QPushButton:disabled { color: $text_faint; border-color: $border; }
QPushButton:focus { border-color: $accent; }
QPushButton[variant="primary"] { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 $action_hover, stop:1 $action); color: $action_text; border: 1px solid $action_hover; font-weight: 600; }
QPushButton[variant="primary"]:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ffffff, stop:1 $action_hover); border-color: #ffffff; }
QPushButton[variant="primary"]:pressed { background: $action_press; }
QPushButton[variant="primary"]:disabled { background: $hover_bg; color: $text_faint; border-color: $border; }
QPushButton[variant="danger"] { color: $danger; }
QPushButton[variant="danger"]:hover { background: $hover_bg; border-color: $danger; }
QPushButton[variant="flat"] { background: transparent; border-color: transparent; color: $text_dim; }
QPushButton[variant="flat"]:hover { background: $hover_bg; color: $text; border-color: transparent; }
QPushButton[variant="icon"] { background: transparent; border: 1px solid transparent; border-radius: ${icon_r}px; padding: 0; min-width: ${ctl_s}px; max-width: ${ctl_s}px; min-height: ${ctl_s}px; max-height: ${ctl_s}px; }
QPushButton[variant="icon"]:hover { background: $hover_bg; border-color: $border; }

QLineEdit { background: $field_bg; border: 1px solid $field_border; border-radius: ${pill_r}px; padding: 0 ${pad}px; min-height: ${ctl}px; selection-background-color: $accent; selection-color: $accent_text; }
QLineEdit:hover { border-color: $border_hot; }
QLineEdit:focus { border-color: $accent; }
QLineEdit[bare="true"] { background: transparent; border: none; padding: 0 4px; min-height: ${ctl_l}px; font-size: ${lead}px; }
QLineEdit[mono="true"] { font-family: "$mono"; font-size: ${small}px; }
QComboBox QLineEdit { background: transparent; border: none; padding: 0; min-height: 0; }
QPlainTextEdit { background: $field_bg; border: 1px solid $field_border; border-radius: 12px; padding: 4px ${pad}px; selection-background-color: $accent; selection-color: $accent_text; }
QPlainTextEdit:hover { border-color: $border_hot; }
QPlainTextEdit:focus { border-color: $accent; }

QComboBox { background: $field_bg; border: 1px solid $field_border; border-radius: ${pill_r}px; padding: 0 ${combo_pad}px 0 ${pad}px; min-height: ${ctl}px; max-height: ${ctl}px; }
QComboBox:hover { border-color: $border_hot; background: $hover_bg; }
QComboBox:focus, QComboBox:on { border-color: $accent; }
QComboBox::drop-down { border: none; width: 0px; }
QComboBox::down-arrow { image: none; }
QComboBox QAbstractItemView { background: $menu_bg; border: 1px solid $border_hot; border-radius: 10px; padding: 5px; selection-background-color: $select_bg; selection-color: $text; outline: 0; }
QComboBox QAbstractItemView::item { min-height: ${ctl_s}px; padding: 0 10px; border-radius: 7px; }
QComboBox QAbstractItemView::item:selected { background: $select_bg; }

QProgressBar { background: rgba(255,255,255,0.10); border: none; border-radius: 3px; min-height: 6px; max-height: 6px; text-align: center; }
QProgressBar::chunk { border-radius: 3px; background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 $accent_press, stop:1 $accent_hover); }
QProgressBar[tone="warn"]::chunk { background: $warn; }
QProgressBar[tone="danger"]::chunk { background: $danger; }
QProgressBar[tone="dim"]::chunk { background: $text_faint; }

QSlider::groove:horizontal { height: 4px; border-radius: 2px; background: rgba(255,255,255,0.14); }
QSlider::sub-page:horizontal { height: 4px; border-radius: 2px; background: $accent; }
QSlider::handle:horizontal { width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; background: $text; border: 1px solid $accent; }
QSlider::handle:horizontal:hover { background: $accent_hover; }

QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: rgba(255,255,255,0.16); border-radius: 3px; min-height: 36px; margin: 0 2px; }
QScrollBar::handle:vertical:hover { background: rgba(255,255,255,0.30); }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: none; border: none; height: 0; width: 0; }
QScrollBar:horizontal { height: 0; }

QDialog { background: $menu_bg; }
QAbstractSpinBox { background: $field_bg; border: 1px solid $field_border; border-radius: 8px; padding: 2px 6px; min-height: ${ctl_s}px; selection-background-color: $accent; selection-color: $accent_text; }
QAbstractSpinBox:focus { border-color: $accent; }
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button { width: 0; border: none; }
QColorDialog QLabel { color: $text_dim; }

QMenu { background: $menu_bg; border: 1px solid $border_hot; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 7px 18px; border-radius: 7px; }
QMenu::item:selected { background: $select_bg; }
""")


def build_qss(theme: Theme, base_px: int = 14, font: str = "Segoe UI", mono: str = "Consolas") -> str:
    k = base_px / 14.0
    ctl = round(34 * k)
    vals = dict(
        font=font, mono=mono, px=base_px, small=round(base_px * 0.93), tiny=max(9, round(base_px * 0.78)),
        h1=round(base_px * 1.85), h2=round(base_px * 1.3), lead=round(base_px * 1.1),
        ctl=ctl, ctl_s=round(30 * k), ctl_l=round(44 * k), pill_r=ctl // 2, icon_r=round(15 * k),
        chip_r=round(base_px * 0.62), pad=round(16 * k), combo_pad=round(34 * k),
    )
    vals.update({f.name: getattr(theme, f.name) for f in theme.__dataclass_fields__.values()
                 if isinstance(getattr(theme, f.name), str)})
    return _QSS.substitute(vals)

"""Video Drop Studio: editorial typography, soft panels and a graphite navigation rail."""
STYLE = """
QWidget { font-family: 'Segoe UI'; font-size: 12px; color: #30323c; }
QMainWindow, QWidget#shell { background: #e9ecf2; }
QWidget#content { background: #f3f5f9; border-top-right-radius: 25px; border-bottom-right-radius: 25px; }
QFrame#sidebar { background: #ffffff; border-top-left-radius: 25px; border-bottom-left-radius: 25px; }
QLabel { background: transparent; }
QLabel#brand { font-size: 18px; font-weight: 700; color: #252832; }
QLabel#brandMark { background: #282b35; color: #ede9ff; border-radius: 12px; font-size: 26px; font-weight: 600; }
QLabel#studioName { color: #9195a5; font-size: 10px; letter-spacing: 2px; }
QLabel#navHeading { color: #a0a3af; font-size: 10px; font-weight: 600; padding: 0 10px 7px 10px; }
QPushButton#navButton { text-align: left; background: transparent; color: #747886; border: 1px solid transparent; border-radius: 12px; padding: 8px 12px; font-size: 12px; font-weight: 500; }
QPushButton#navButton:hover { background: #f1eff9; color: #665b84; }
QPushButton#navButton:checked { background: #2c2f39; color: #ffffff; }
QPushButton#navButton:focus { border-color: #aa9cce; }
QPushButton#navButton:disabled { color: #b1b4bf; }
QLabel#pageTitle { color: #282c36; font-size: 27px; font-weight: 600; }
QLabel#eyebrow { color: #9b9fac; font-size: 10px; font-weight: 500; }
QLabel#version { color: #8c8f9e; font-size: 10px; background: #e8ebf1; padding: 0 11px; border-radius: 10px; }
QFrame#composer { background: #ffffff; border: 1px solid #e8ebf1; border-radius: 24px; }
QLabel#heroTitle { font-size: 22px; color: #32353f; font-weight: 600; }
QLabel#heroTag { background: #f1eef9; border-radius: 8px; color: #8c7aa9; font-size: 9px; padding: 5px 7px; }
QLabel#muted { color: #757c8c; font-size: 12px; }
QLabel#footerText { color: #999dab; font-size: 10px; }
QLabel#section { font-size: 17px; font-weight: 600; color: #343844; }
QLabel#fieldTitle { font-size: 12px; font-weight: 600; color: #555a6a; }
QFrame#metric { background: #ffffff; border: 1px solid #e9ecf1; border-radius: 17px; }
QFrame#metric[tone="lavender"] { background: #eae6f7; border-color: #eae6f7; }
QFrame#metric[tone="mint"] { background: #e3eee9; border-color: #e3eee9; }
QLabel#metricValue { font-size: 23px; font-weight: 600; color: #49485b; }
QLabel#metricCaption { color: #8a889c; font-size: 10px; }
QLabel#countBadge { background: #e6e9f0; color: #83889a; border-radius: 8px; padding: 4px 8px; font-size: 10px; }
QFrame#card { background: #ffffff; border: 1px solid #e7eaf1; border-radius: 16px; }
QLabel#sourceMark { background: #efedf7; color: #968bb3; border-radius: 9px; font-size: 10px; font-weight: 700; }
QLabel#videoTitle { font-size: 14px; font-weight: 600; color: #424754; }
QLabel#status { font-size: 11px; color: #7e8596; }
QLabel#stateBadge { background: #f1f3f7; color: #9095a3; padding: 4px 8px; border-radius: 8px; font-size: 10px; font-weight: 500; }
QLabel#stateBadge[phase="downloading"], QLabel#stateBadge[phase="analyzing"] { background: #eee9fb; color: #8a72bc; }
QLabel#stateBadge[phase="done"] { background: #e9f3ee; color: #6c9983; }
QLabel#stateBadge[phase="ready"] { background: #eaf0f8; color: #7e91ae; }
QLabel#stateBadge[phase="error"] { background: #faece9; color: #b47669; }
QFrame#emptyState { background: #edf0f6; border: 1px solid #e5e8f1; border-radius: 20px; }
QLabel#emptyIcon { background: #e6e1f2; border-radius: 21px; }
QLabel#emptyTitle { font-size: 18px; font-weight: 600; color: #74788c; }
QLineEdit, QComboBox { background: #f5f6fa; border: 1px solid #e8eaf2; border-radius: 9px; padding: 5px 9px; min-height: 18px; selection-background-color: #ded6f2; selection-color: #55416e; }
QLineEdit#urlInput { background: #f4f5fa; border-color: #e9eaf3; padding: 10px 12px; min-height: 22px; border-radius: 12px; font-size: 12px; }
QLineEdit#destinationInput { background: transparent; border-color: transparent; color: #9297a5; font-size: 10px; }
QLineEdit#searchInput { background: #eaedf4; border-color: #eaedf4; border-radius: 11px; font-size: 11px; padding: 7px 9px; }
QLineEdit:focus, QLineEdit#destinationInput:focus, QLineEdit#searchInput:focus, QComboBox:focus { background: #ffffff; border: 1px solid #b6a9d2; }
QLineEdit:disabled, QComboBox:disabled { background: #f8f9fb; border-color: #f0f1f6; color: #b1b4bf; }
QComboBox { combobox-popup: 0; font-size: 12px; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: white; selection-background-color: #eee9f8; selection-color: #665080; color: #5b6070; padding: 6px; border: 1px solid #ded8ed; }
QComboBox QAbstractItemView::item { min-height: 28px; padding: 2px 8px; border-radius: 5px; }
QPushButton { background: #ffffff; border: 1px solid #e3e6ef; border-radius: 10px; padding: 6px 12px; min-height: 18px; color: #646979; font-size: 11px; font-weight: 500; }
QPushButton:hover { background: #f0ecf8; border-color: #d4c9e7; }
QPushButton:pressed { background: #e6e0f2; }
QPushButton:focus { border-color: #ab99cd; }
QPushButton#primary { background: #2d303a; border-color: #2d303a; color: #ffffff; }
QPushButton#primary:hover { background: #4b435f; border-color: #4b435f; }
QPushButton#primary:pressed { background: #1d2029; }
QPushButton#primary:focus { border-color: #baaad8; }
QPushButton#batchButton { background: #e5e0f3; color: #807098; border-color: #e5e0f3; border-radius: 11px; padding: 8px 14px; }
QPushButton#batchButton:hover { background: #d8d0eb; border-color: #c6b6de; }
QPushButton#settingsButton { background: #f2f3f8; border-color: #f2f3f8; padding: 5px 0; }
QPushButton#settingsButton:hover, QPushButton#settingsButton:checked { background: #eae3f6; border-color: #dcd1ef; }
QPushButton#quietButton { background: transparent; border: 1px solid transparent; color: #9295a5; padding: 3px 6px; font-size: 10px; }
QPushButton#quietButton:hover, QPushButton#quietButton:checked { background: #eee8f7; color: #8671a8; border-color: #e5dbf1; }
QPushButton#iconButton { background: transparent; color: #b1b5c0; border: none; padding: 0; min-height: 18px; font-size: 17px; }
QPushButton#iconButton:hover { background: #f9eae7; color: #b6786a; }
QPushButton:disabled, QPushButton#primary:disabled, QPushButton#batchButton:disabled { background: #eff1f6; color: #b4b8c5; border-color: #eff1f6; }
QProgressBar { border: none; border-radius: 2px; background: #f1eef8; height: 3px; max-height: 3px; }
QProgressBar::chunk { background: #b5a2d3; border-radius: 2px; }
QFrame#advancedPanel, QFrame#cookiesPanel { background: #f6f5fa; border: 1px solid #ebe6f3; border-radius: 12px; }
QScrollArea { border: none; background: transparent; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 5px; margin: 5px 0; }
QScrollBar::handle:vertical { background: #d3d1df; border-radius: 2px; min-height: 32px; }
QScrollBar::handle:vertical:hover { background: #b4a9ca; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QToolTip { background: #343846; color: #ffffff; border: none; padding: 8px; }
QDialog#cookiesGuide, QWidget#guideContent, QDialog#cookiesDialog, QDialog#appGuide, QWidget#appGuideContent { background: #f3f5f9; }
QLabel#helpMark { background: #eae4f6; border-radius: 16px; }
QLabel#helpTitle { color: #424754; font-size: 25px; font-weight: 600; }
QLabel#helpSubtitle { color: #848a9b; font-size: 12px; }
QFrame#helpStep { background: #ffffff; border: 1px solid #e7eaf1; border-radius: 16px; }
QLabel#helpNumber { background: #f0ebf9; color: #9783b6; border-radius: 11px; font-size: 12px; font-weight: 600; }
QLabel#helpStepTitle { color: #535b6b; font-size: 15px; font-weight: 600; }
QLabel#helpBody { color: #7b8394; font-size: 12px; }
QFrame#helpTip { background: #ebe7f5; border: 1px solid #e5dff0; border-radius: 16px; }
QLabel#helpTipTitle { color: #827096; font-size: 13px; font-weight: 600; }
QFrame#helpCookies { background: #e6efeb; border: 1px solid #dce9e2; border-radius: 16px; }
QLabel#helpCookiesTitle { color: #6c887b; font-size: 13px; font-weight: 600; }
QLabel#guideTitle { font-size: 25px; font-weight: 600; color: #424754; }
QFrame#guideStep { background: #ffffff; border: 1px solid #e7eaf1; border-radius: 15px; }
QLabel#guideNumber { background: #ebe5f7; color: #8a75aa; font-size: 13px; font-weight: 600; border-radius: 9px; }
QLabel#guideStepTitle { color: #5d6273; font-size: 15px; font-weight: 600; }
QLabel#guideSmall { color: #7e8596; font-size: 11px; }
QLabel#guideNotice { background: #eeebf6; color: #8b7d9f; padding: 12px; border-radius: 10px; }
QLabel#guideImage { background: #ffffff; border: 1px solid #e9e5f0; border-radius: 9px; }
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ButtonColors:
    face: str
    border: str
    shadow: str
    text: str


BG_APP = "#F7F7F7"
BG_CARD = "#FFFFFF"
BG_SIDEBAR = "#FFFFFF"
CARD_BORDER = "#E5E5E5"

TEXT_PRIMARY = "#3C3C3C"
TEXT_SECONDARY = "#777777"
TEXT_MUTED = "#AFAFAF"

ACCENT_BLUE = "#1CB0F6"
ACCENT_BLUE_SHADOW = "#1899D6"
ACCENT_GREEN = "#58CC02"
ACCENT_GREEN_SHADOW = "#58A700"
ACCENT_GREEN_TEXT = "#58A700"

FONT_FAMILY = "Segoe UI"
FONT_TITLE = (FONT_FAMILY, 13, "bold")
FONT_HEADING = (FONT_FAMILY, 18, "bold")
FONT_BODY = (FONT_FAMILY, 12)
FONT_OPTION = (FONT_FAMILY, 15, "bold")
FONT_SMALL = (FONT_FAMILY, 10)
FONT_STATS = (FONT_FAMILY, 10)

BUTTON_DEFAULT = ButtonColors(face="#FFFFFF", border="#E5E5E5", shadow="#D7D7D7", text="#4B4B4B")
BUTTON_SELECTED = ButtonColors(face="#DDF4FF", border="#84D8FF", shadow="#84D8FF", text="#1899D6")
BUTTON_CORRECT = ButtonColors(face="#D7FFB8", border="#58CC02", shadow="#58A700", text="#58A700")
BUTTON_WRONG = ButtonColors(face="#FFDFE0", border="#FF4B4B", shadow="#EA2B2B", text="#EA2B2B")
BUTTON_DISABLED = ButtonColors(face="#F7F7F7", border="#E5E5E5", shadow="#D7D7D7", text="#AFAFAF")

REVIEW_WRONG = "#FF4B4B"
REVIEW_CORRECT = "#58A700"
FEEDBACK_CORRECT_BG = "#D7FFB8"
FEEDBACK_CORRECT_BORDER = "#58CC02"
FEEDBACK_WRONG_BG = "#FFDFE0"
FEEDBACK_WRONG_BORDER = "#FF4B4B"

CARD_PADX = 16
CARD_PADY = 14
CARD_RADIUS = 16
CONTROL_HEIGHT = 48
FIELD_PADX = 16
FIELD_PADY = 8
OPTION_PADX = 26
OPTION_PADY = 14
SHADOW_HEIGHT = 4
BUTTON_RADIUS = 16
OPTION_GAP = 14

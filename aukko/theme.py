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

BUTTON_DEFAULT = ButtonColors(face="#FFFFFF", border="#E5E5E5", shadow="#DEDEDE", text="#4B4B4B")
BUTTON_SELECTED = ButtonColors(face="#DDF4FF", border="#84D8FF", shadow="#84D8FF", text="#1899D6")
BUTTON_CORRECT = ButtonColors(face="#D7FFB8", border="#58CC02", shadow="#58A700", text="#58A700")
BUTTON_WRONG = ButtonColors(face="#FFDFE0", border="#FF4B4B", shadow="#EA2B2B", text="#EA2B2B")
BUTTON_DISABLED = ButtonColors(face="#F0F0F0", border="#E5E5E5", shadow="#DEDEDE", text="#AFAFAF")

REVIEW_WRONG = "#FF4B4B"
REVIEW_CORRECT = "#58A700"

CARD_PADX = 16
CARD_PADY = 14
OPTION_PADX = 28
OPTION_PADY = 16
SHADOW_HEIGHT = 4

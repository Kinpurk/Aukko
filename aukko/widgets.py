from __future__ import annotations

from collections.abc import Callable
import tkinter as tk
import tkinter.font as tkfont

from . import theme


ButtonState = str
ButtonCommand = Callable[[], None] | None


def _fill_rect(canvas: tk.Canvas, x1: int, y1: int, x2: int, y2: int, color: str, tags: str = "") -> None:
    canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline=color, width=0, tags=tags)


def _fill_arc(
    canvas: tk.Canvas,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    start: int,
    extent: int,
    color: str,
    tags: str = "",
) -> None:
    canvas.create_arc(
        x1,
        y1,
        x2,
        y2,
        start=start,
        extent=extent,
        style=tk.PIESLICE,
        fill=color,
        outline=color,
        width=0,
        tags=tags,
    )


def fill_round_rect(
    canvas: tk.Canvas,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    radius: int,
    color: str,
    tags: str = "",
) -> None:
    radius = max(0, min(radius, (x2 - x1) // 2, (y2 - y1) // 2))
    if radius == 0:
        _fill_rect(canvas, x1, y1, x2, y2, color, tags)
        return

    _fill_arc(canvas, x1, y1, x1 + 2 * radius, y1 + 2 * radius, 90, 90, color, tags)
    _fill_arc(canvas, x2 - 2 * radius, y1, x2, y1 + 2 * radius, 0, 90, color, tags)
    _fill_arc(canvas, x1, y2 - 2 * radius, x1 + 2 * radius, y2, 180, 90, color, tags)
    _fill_arc(canvas, x2 - 2 * radius, y2 - 2 * radius, x2, y2, 270, 90, color, tags)
    _fill_rect(canvas, x1 + radius, y1, x2 - radius, y2, color, tags)
    _fill_rect(canvas, x1, y1 + radius, x2, y2 - radius, color, tags)


def fill_round_top_rect(canvas: tk.Canvas, x1: int, y1: int, x2: int, y2: int, radius: int, color: str) -> None:
    radius = max(0, min(radius, (x2 - x1) // 2, max(y2 - y1, 0)))
    if radius == 0:
        _fill_rect(canvas, x1, y1, x2, y2, color)
        return

    _fill_arc(canvas, x1, y1, x1 + 2 * radius, y1 + 2 * radius, 90, 90, color)
    _fill_arc(canvas, x2 - 2 * radius, y1, x2, y1 + 2 * radius, 0, 90, color)
    _fill_rect(canvas, x1 + radius, y1, x2 - radius, y1 + radius, color)
    _fill_rect(canvas, x1, y1 + radius, x2, y2, color)


def fill_bottom_lip(canvas: tk.Canvas, x1: int, y_top: int, x2: int, y2: int, radius: int, color: str) -> None:
    lip_height = y2 - y_top
    radius = max(0, min(radius, (x2 - x1) // 2, lip_height))
    if radius == 0:
        _fill_rect(canvas, x1, y_top, x2, y2, color)
        return

    _fill_rect(canvas, x1, y_top, x2, y2 - radius, color)
    _fill_arc(canvas, x1, y2 - 2 * radius, x1 + 2 * radius, y2, 180, 90, color)
    _fill_arc(canvas, x2 - 2 * radius, y2 - 2 * radius, x2, y2, 270, 90, color)
    _fill_rect(canvas, x1 + radius, y2 - radius, x2 - radius, y2, color)


def draw_word_chip(
    canvas: tk.Canvas,
    width: int,
    height: int,
    palette: theme.ButtonColors,
    text: str,
    font: tuple[str, int, str] | tuple[str, int],
) -> None:
    shadow_depth = theme.SHADOW_HEIGHT
    face_bottom = height - shadow_depth
    radius = min(theme.BUTTON_RADIUS, max(face_bottom // 2, 1), width // 2)
    border = 2

    fill_round_rect(canvas, 0, shadow_depth, width, height, radius, palette.shadow)
    fill_round_rect(canvas, 0, 0, width, face_bottom, radius, palette.border)
    fill_round_rect(
        canvas,
        border,
        border,
        width - border,
        face_bottom - border,
        max(radius - border, 0),
        palette.face,
    )
    canvas.create_text(
        width // 2,
        (face_bottom - border) // 2 + border // 2,
        text=text,
        font=font,
        fill=palette.text,
    )


def draw_action_chip(
    canvas: tk.Canvas,
    width: int,
    height: int,
    face: str,
    shadow: str,
    text: str,
    text_color: str,
    font: tuple[str, int, str] | tuple[str, int],
) -> None:
    shadow_depth = theme.SHADOW_HEIGHT
    face_bottom = height - shadow_depth
    radius = min(theme.BUTTON_RADIUS, face_bottom // 2, width // 2)

    fill_round_rect(canvas, 0, shadow_depth, width, height, radius, shadow)
    fill_round_rect(canvas, 0, 0, width, face_bottom, radius, face)
    canvas.create_text(width // 2, face_bottom // 2, text=text, font=font, fill=text_color)


class DuolingoButton(tk.Frame):
    def __init__(
        self,
        master: tk.Misc,
        text: str = "",
        command: ButtonCommand = None,
        font: tuple[str, int, str] = theme.FONT_OPTION,
        padx: int = theme.OPTION_PADX,
        pady: int = theme.OPTION_PADY,
        state: str = tk.NORMAL,
        **kwargs: object,
    ) -> None:
        super().__init__(master, bg=theme.BG_APP, **kwargs)
        self._command = command
        self._enabled = state != tk.DISABLED
        self._state: ButtonState = "default"
        self._padx = padx
        self._pady = pady
        self._font_spec = font
        self._text = text
        self._hover = False
        self._font = tkfont.Font(font=self._font_spec)

        self._canvas = tk.Canvas(self, highlightthickness=0, bg=theme.BG_APP, cursor="hand2", bd=0)
        self._canvas.pack()
        self._canvas.bind("<Button-1>", self._on_click)
        self._canvas.bind("<Enter>", self._on_enter)
        self._canvas.bind("<Leave>", self._on_leave)

        if not self._enabled:
            self.set_visual_state("disabled")
        else:
            self._redraw()

    def configure(self, **kwargs: object) -> None:
        if "text" in kwargs:
            self._text = str(kwargs.pop("text"))
        if "command" in kwargs:
            self._command = kwargs.pop("command")  # type: ignore[assignment]
        if "state" in kwargs:
            state = str(kwargs.pop("state"))
            self._enabled = state != tk.DISABLED
            if not self._enabled and self._state in {"default", "selected"}:
                self.set_visual_state("disabled")
            elif self._enabled and self._state == "disabled":
                self.set_visual_state("default")
        self._redraw()
        super().configure(**kwargs)

    config = configure

    def cget(self, key: str) -> object:
        if key == "text":
            return self._text
        if key == "state":
            return tk.NORMAL if self._enabled else tk.DISABLED
        return super().cget(key)

    def set_visual_state(self, state: ButtonState) -> None:
        self._state = state
        self._redraw()

    def _on_click(self, _event: tk.Event) -> None:
        if self._enabled and self._command is not None:
            self._command()

    def _on_enter(self, _event: tk.Event) -> None:
        if self._enabled and self._state == "default":
            self._hover = True
            self._redraw()

    def _on_leave(self, _event: tk.Event) -> None:
        self._hover = False
        self._redraw()

    def _palette(self) -> theme.ButtonColors:
        palette = _palette_for_state(self._state)
        if self._hover and self._state == "default":
            return theme.BUTTON_SELECTED
        return palette

    def _measure(self) -> tuple[int, int]:
        text_width = self._font.measure(self._text)
        text_height = self._font.metrics("linespace")
        width = max(text_width + self._padx * 2 + 4, 64)
        height = text_height + self._pady * 2 + theme.SHADOW_HEIGHT + 4
        return width, height

    def _redraw(self) -> None:
        palette = self._palette()
        width, height = self._measure()
        self._canvas.config(width=width, height=height)
        self._canvas.delete("all")
        draw_word_chip(self._canvas, width, height, palette, self._text, self._font_spec)


class ActionButton(tk.Frame):
    def __init__(
        self,
        master: tk.Misc,
        text: str,
        command: ButtonCommand = None,
        bg: str = theme.ACCENT_GREEN,
        shadow: str = theme.ACCENT_GREEN_SHADOW,
        fg: str = "#FFFFFF",
        font: tuple[str, int, str] = theme.FONT_OPTION,
        state: str = tk.NORMAL,
        hover_bg: str | None = None,
        hover_shadow: str | None = None,
        hover_fg: str | None = None,
        min_width: int = 140,
        padx: int = 24,
        **kwargs: object,
    ) -> None:
        super().__init__(master, bg=theme.BG_APP, **kwargs)
        self._command = command
        self._enabled = state != tk.DISABLED
        self._bg = bg
        self._shadow_color = shadow
        self._fg = fg
        self._font_spec = font
        self._text = text
        self._hover_bg = hover_bg or bg
        self._hover_shadow = hover_shadow or shadow
        self._hover_fg = hover_fg or fg
        self._min_width = min_width
        self._padx = padx
        self._hover = False
        self._font = tkfont.Font(font=self._font_spec)

        self._canvas = tk.Canvas(self, highlightthickness=0, bg=theme.BG_APP, cursor="hand2", bd=0)
        self._canvas.pack()
        self._canvas.bind("<Button-1>", self._on_click)
        self._canvas.bind("<Enter>", self._on_enter)
        self._canvas.bind("<Leave>", self._on_leave)

        if not self._enabled:
            self._apply_disabled_look()
        else:
            self._redraw()

    def configure(self, **kwargs: object) -> None:
        if "state" in kwargs:
            state = str(kwargs.pop("state"))
            self._enabled = state != tk.DISABLED
            if self._enabled:
                self._redraw()
            else:
                self._apply_disabled_look()
        if "command" in kwargs:
            self._command = kwargs.pop("command")  # type: ignore[assignment]
        super().configure(**kwargs)

    config = configure

    def cget(self, key: str) -> object:
        if key == "state":
            return tk.NORMAL if self._enabled else tk.DISABLED
        return super().cget(key)

    def _apply_disabled_look(self) -> None:
        self._draw_button("#CFCFCF", "#B0B0B0", "#FFFFFF", "arrow")

    def _redraw(self) -> None:
        if self._hover:
            self._draw_button(self._hover_bg, self._hover_shadow, self._hover_fg, "hand2")
        else:
            self._draw_button(self._bg, self._shadow_color, self._fg, "hand2")

    def _draw_button(self, face: str, shadow: str, text_color: str, cursor: str) -> None:
        text_width = self._font.measure(self._text)
        text_height = self._font.metrics("linespace")
        width = max(text_width + self._padx * 2, self._min_width)
        height = text_height + 20 + theme.SHADOW_HEIGHT

        self._canvas.config(width=width, height=height, cursor=cursor)
        self._canvas.delete("all")
        draw_action_chip(self._canvas, width, height, face, shadow, self._text, text_color, self._font_spec)

    def _on_click(self, _event: tk.Event) -> None:
        if self._enabled and self._command is not None:
            self._command()

    def _on_enter(self, _event: tk.Event) -> None:
        if self._enabled:
            self._hover = True
            self._redraw()

    def _on_leave(self, _event: tk.Event) -> None:
        if self._enabled:
            self._hover = False
            self._redraw()


def estimate_chip_width(text: str, font: tuple[str, int, str] = theme.FONT_OPTION, padx: int = theme.OPTION_PADX) -> int:
    measure_font = tkfont.Font(font=font)
    return max(measure_font.measure(text) + padx * 2 + 4, 64)


def _palette_for_state(state: ButtonState) -> theme.ButtonColors:
    mapping = {
        "default": theme.BUTTON_DEFAULT,
        "selected": theme.BUTTON_SELECTED,
        "correct": theme.BUTTON_CORRECT,
        "wrong": theme.BUTTON_WRONG,
        "disabled": theme.BUTTON_DISABLED,
    }
    return mapping.get(state, theme.BUTTON_DEFAULT)

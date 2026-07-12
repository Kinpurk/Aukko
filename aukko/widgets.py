from __future__ import annotations

from collections.abc import Callable
import tkinter as tk

from . import theme


ButtonState = str
ButtonCommand = Callable[[], None] | None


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
        self._font = font

        self._shadow = tk.Frame(self, height=theme.SHADOW_HEIGHT, bg=theme.BUTTON_DEFAULT.shadow)
        self._shadow.pack(fill=tk.X, side=tk.BOTTOM)

        self._face = tk.Frame(
            self,
            bg=theme.BUTTON_DEFAULT.face,
            highlightbackground=theme.BUTTON_DEFAULT.border,
            highlightthickness=2,
        )
        self._face.pack(fill=tk.BOTH, expand=True)

        self._label = tk.Label(
            self._face,
            text=text,
            font=self._font,
            bg=theme.BUTTON_DEFAULT.face,
            fg=theme.BUTTON_DEFAULT.text,
            padx=self._padx,
            pady=self._pady,
            cursor="hand2",
        )
        self._label.pack()

        for widget in (self, self._face, self._label):
            widget.bind("<Button-1>", self._on_click)
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)

        if not self._enabled:
            self.set_visual_state("disabled")

    def configure(self, **kwargs: object) -> None:
        if "text" in kwargs:
            text = str(kwargs.pop("text"))
            self._label.config(text=text)
        if "command" in kwargs:
            self._command = kwargs.pop("command")  # type: ignore[assignment]
        if "state" in kwargs:
            state = str(kwargs.pop("state"))
            self._enabled = state != tk.DISABLED
            if not self._enabled and self._state == "default":
                self.set_visual_state("disabled")
            elif self._enabled and self._state == "disabled":
                self.set_visual_state("default")
        super().configure(**kwargs)

    config = configure

    def cget(self, key: str) -> object:
        if key == "text":
            return self._label.cget("text")
        if key == "state":
            return tk.NORMAL if self._enabled else tk.DISABLED
        return super().cget(key)

    def set_visual_state(self, state: ButtonState) -> None:
        palette = _palette_for_state(state)
        self._state = state
        self._shadow.config(bg=palette.shadow)
        self._face.config(bg=palette.face, highlightbackground=palette.border)
        self._label.config(bg=palette.face, fg=palette.text)

    def _on_click(self, _event: tk.Event) -> None:
        if self._enabled and self._command is not None:
            self._command()

    def _on_enter(self, _event: tk.Event) -> None:
        if self._enabled and self._state == "default":
            self._face.config(highlightbackground=theme.BUTTON_SELECTED.border)

    def _on_leave(self, _event: tk.Event) -> None:
        if self._state == "default":
            self._face.config(highlightbackground=theme.BUTTON_DEFAULT.border)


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
        **kwargs: object,
    ) -> None:
        super().__init__(master, bg=theme.BG_APP, **kwargs)
        self._command = command
        self._enabled = state != tk.DISABLED
        self._bg = bg
        self._shadow_color = shadow

        self._shadow = tk.Frame(self, height=theme.SHADOW_HEIGHT, bg=shadow)
        self._shadow.pack(fill=tk.X, side=tk.BOTTOM)

        self._face = tk.Frame(self, bg=bg)
        self._face.pack(fill=tk.BOTH, expand=True)

        self._label = tk.Label(
            self._face,
            text=text,
            font=font,
            bg=bg,
            fg=fg,
            padx=24,
            pady=10,
            cursor="hand2",
        )
        self._label.pack()

        for widget in (self, self._face, self._label):
            widget.bind("<Button-1>", self._on_click)

        if not self._enabled:
            opacity_bg = "#CFCFCF"
            opacity_shadow = "#B0B0B0"
            self._face.config(bg=opacity_bg)
            self._label.config(bg=opacity_bg, cursor="arrow")
            self._shadow.config(bg=opacity_shadow)


    def configure(self, **kwargs: object) -> None:
        if "state" in kwargs:
            state = str(kwargs.pop("state"))
            self._enabled = state != tk.DISABLED
            opacity_bg = self._bg if self._enabled else "#CFCFCF"
            opacity_shadow = self._shadow_color if self._enabled else "#B0B0B0"
            self._face.config(bg=opacity_bg)
            self._label.config(bg=opacity_bg, cursor="hand2" if self._enabled else "arrow")
            self._shadow.config(bg=opacity_shadow)
        if "command" in kwargs:
            self._command = kwargs.pop("command")  # type: ignore[assignment]
        super().configure(**kwargs)

    config = configure

    def _on_click(self, _event: tk.Event) -> None:
        if self._enabled and self._command is not None:
            self._command()


def _palette_for_state(state: ButtonState) -> theme.ButtonColors:
    mapping = {
        "default": theme.BUTTON_DEFAULT,
        "selected": theme.BUTTON_SELECTED,
        "correct": theme.BUTTON_CORRECT,
        "wrong": theme.BUTTON_WRONG,
        "disabled": theme.BUTTON_DISABLED,
    }
    return mapping.get(state, theme.BUTTON_DEFAULT)

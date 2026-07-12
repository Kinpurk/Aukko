from __future__ import annotations

from collections.abc import Callable
import threading
import tkinter as tk
from tkinter import messagebox

from .app_state import MistakeRecord, QuizSession
from . import theme
from .text_processing import BLANK, normalize_word
from .web_scraper import (
    ScrapeError,
    ScrapeResult,
    is_selenium_available,
    normalize_url,
    scrape_webpage,
    scrape_with_selenium,
)
from .widgets import ActionButton, DuolingoButton, estimate_chip_width, fill_round_rect


Scraper = Callable[[str], ScrapeResult]
ScrapeCallback = Callable[[ScrapeResult | None, str | None], None]


class LanguageLearningApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Aukko")
        self.root.configure(bg=theme.BG_APP)
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)

        self.session = QuizSession()
        self.current_url = ""
        self.option_buttons: list[DuolingoButton | None] = []
        self.pending_selection: int | None = None
        self.answer_revealed = False
        self._options_visible = False
        self.question_text = "Click Start and enter a URL to begin."
        self.question_feedback = "neutral"

        self._build_sidebar()
        self._build_main_area()
        self._configure_review_tags()
        self._bind_keyboard_shortcuts()

        self.root.bind("<Configure>", self.on_window_resize)
        self.update_info_label()
        self.update_review_panel()
        self.update_stats()

    def _build_sidebar(self) -> None:
        self.left_frame = tk.Frame(self.root, width=320, bg=theme.BG_SIDEBAR, highlightbackground="#ECECEC", highlightthickness=1)
        self.left_frame.grid(row=0, column=0, sticky="nsew")
        self.left_frame.grid_propagate(False)
        self.left_frame.grid_rowconfigure(2, weight=1)
        self.left_frame.grid_columnconfigure(0, weight=1)

        self.review_title = tk.Label(
            self.left_frame,
            text="Review Mistakes",
            bg=theme.BG_SIDEBAR,
            fg=theme.TEXT_PRIMARY,
            font=theme.FONT_TITLE,
            anchor="w",
        )
        self.review_title.grid(row=0, column=0, padx=theme.CARD_PADX, pady=(theme.CARD_PADY, 4), sticky="w")

        self.review_hint = tk.Label(
            self.left_frame,
            text="Wrong answers appear here with the correct word highlighted.",
            bg=theme.BG_SIDEBAR,
            fg=theme.TEXT_SECONDARY,
            font=theme.FONT_SMALL,
            wraplength=280,
            justify="left",
            anchor="w",
        )
        self.review_hint.grid(row=1, column=0, padx=theme.CARD_PADX, pady=(0, 8), sticky="w")

        self.review_canvas = tk.Canvas(
            self.left_frame,
            bg=theme.BG_SIDEBAR,
            highlightthickness=0,
            borderwidth=0,
        )
        self.review_canvas.grid(row=2, column=0, sticky="nsew", padx=theme.CARD_PADX, pady=(0, theme.CARD_PADY))
        self.review_canvas.bind("<Configure>", self._draw_review_card)

        self.review_card = tk.Frame(self.review_canvas, bg=theme.BG_CARD)
        self.review_card.grid_rowconfigure(0, weight=1)
        self.review_card.grid_columnconfigure(0, weight=1)
        self.review_card_window = self.review_canvas.create_window(
            2,
            2,
            anchor="nw",
            window=self.review_card,
        )

        self.review_text = tk.Text(
            self.review_card,
            width=34,
            height=24,
            wrap=tk.WORD,
            font=theme.FONT_BODY,
            bg=theme.BG_CARD,
            fg=theme.TEXT_PRIMARY,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            padx=10,
            pady=10,
        )
        self.review_text.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

        self.review_scrollbar = tk.Scrollbar(self.review_card, orient=tk.VERTICAL, command=self.review_text.yview)
        self.review_text.config(yscrollcommand=self._sync_review_scrollbar)

    def _build_main_area(self) -> None:
        self.right_frame = tk.Frame(self.root, bg=theme.BG_APP)
        self.right_frame.grid(row=0, column=1, sticky="nsew", padx=(12, 16), pady=12)
        self.right_frame.grid_rowconfigure(4, weight=1)
        self.right_frame.grid_columnconfigure(0, weight=1)

        self.top_frame = tk.Frame(self.right_frame, bg=theme.BG_APP)
        self.top_frame.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.top_frame.grid_columnconfigure(1, weight=1)

        self.url_label = tk.Label(
            self.top_frame,
            text="Enter URL",
            bg=theme.BG_APP,
            fg=theme.TEXT_PRIMARY,
            font=theme.FONT_BODY,
        )
        self.url_label.grid(row=0, column=0, padx=(0, 8), sticky="w")

        self.url_canvas = tk.Canvas(
            self.top_frame,
            height=theme.CONTROL_HEIGHT,
            bg=theme.BG_APP,
            highlightthickness=0,
            borderwidth=0,
        )
        self.url_canvas.grid(row=0, column=1, sticky="ew")
        self.url_canvas.bind("<Configure>", self._draw_url_field)

        self.url_entry = tk.Entry(
            self.url_canvas,
            font=theme.FONT_BODY,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            bg=theme.BG_CARD,
            fg=theme.TEXT_PRIMARY,
            insertbackground=theme.TEXT_PRIMARY,
        )
        self.url_entry_window = self.url_canvas.create_window(
            theme.FIELD_PADX,
            theme.CONTROL_HEIGHT // 2,
            anchor="w",
            window=self.url_entry,
        )
        self.url_entry.insert(0, "https://en.wikipedia.org/wiki/Python_(programming_language)")

        self.start_button = ActionButton(
            self.top_frame,
            text="Start",
            command=self.start_program,
            bg=theme.ACCENT_BLUE,
            shadow=theme.ACCENT_BLUE_SHADOW,
            font=theme.FONT_BODY,
        )
        self.start_button.grid(row=0, column=2, padx=(10, 0))

        self.info_label = tk.Label(
            self.top_frame,
            text="",
            fg=theme.TEXT_SECONDARY,
            bg=theme.BG_APP,
            font=theme.FONT_SMALL,
            anchor="w",
        )
        self.info_label.grid(row=1, column=0, columnspan=3, pady=(8, 0), sticky="w")

        self.prompt_heading = tk.Label(
            self.right_frame,
            text="Fill in the missing word",
            bg=theme.BG_APP,
            fg=theme.TEXT_PRIMARY,
            font=theme.FONT_HEADING,
            anchor="w",
        )
        self.prompt_heading.grid(row=1, column=0, sticky="w", pady=(0, 10))

        self.question_canvas = tk.Canvas(
            self.right_frame,
            height=112,
            bg=theme.BG_APP,
            highlightthickness=0,
            borderwidth=0,
        )
        self.question_canvas.grid(row=2, column=0, sticky="ew", pady=(0, 20))
        self.question_canvas.bind("<Configure>", self._draw_question_card)

        self.options_center = tk.Frame(self.right_frame, bg=theme.BG_APP)
        self.options_center.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        self.options_center.grid_remove()

        self.options_inner = tk.Frame(self.options_center, bg=theme.BG_APP)
        self.options_inner.pack(anchor="center")

        self.bottom_frame = tk.Frame(self.right_frame, bg=theme.BG_APP)
        self.bottom_frame.grid(row=5, column=0, sticky="sew", pady=(16, 0))
        self.bottom_frame.grid_columnconfigure(0, weight=1)

        self.stats_label = tk.Label(self.bottom_frame, text="", font=theme.FONT_STATS, fg=theme.TEXT_SECONDARY, bg=theme.BG_APP)
        self.stats_label.grid(row=0, column=0, sticky="w")

        self.next_button = ActionButton(
            self.bottom_frame,
            text="Continue",
            command=self.next_question,
            state=tk.DISABLED,
        )
        self.next_button.grid(row=0, column=1, sticky="e")

    def _configure_review_tags(self) -> None:
        self.review_text.config(state=tk.NORMAL)
        self.review_text.tag_configure("wrong", foreground=theme.REVIEW_WRONG, font=(theme.FONT_FAMILY, 11, "bold"))
        self.review_text.tag_configure("correct", foreground=theme.REVIEW_CORRECT, font=(theme.FONT_FAMILY, 11, "bold"))
        self.review_text.tag_configure("muted", foreground=theme.TEXT_SECONDARY, font=theme.FONT_SMALL)
        self.review_text.tag_configure("body", foreground=theme.TEXT_PRIMARY, font=theme.FONT_BODY)
        self.review_text.config(state=tk.DISABLED)

    def _sync_review_scrollbar(self, first: str, last: str) -> None:
        self.review_scrollbar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            self.review_scrollbar.grid_remove()
        else:
            self.review_scrollbar.grid(row=0, column=1, sticky="ns")

    def _draw_review_card(self, _event: tk.Event | None = None) -> None:
        width = max(self.review_canvas.winfo_width(), 180)
        height = max(self.review_canvas.winfo_height(), 120)
        self.review_canvas.delete("background")
        fill_round_rect(
            self.review_canvas,
            0,
            0,
            width,
            height,
            theme.CARD_RADIUS,
            theme.CARD_BORDER,
            "background",
        )
        fill_round_rect(
            self.review_canvas,
            2,
            2,
            width - 2,
            height - 2,
            theme.CARD_RADIUS - 2,
            theme.BG_CARD,
            "background",
        )
        self.review_canvas.tag_lower("background")
        self.review_canvas.itemconfigure(self.review_card_window, width=width - 4, height=height - 4)

    def _draw_url_field(self, _event: tk.Event | None = None) -> None:
        width = max(self.url_canvas.winfo_width(), 240)
        height = theme.CONTROL_HEIGHT
        self.url_canvas.delete("background")
        fill_round_rect(self.url_canvas, 0, 0, width, height, theme.BUTTON_RADIUS, theme.CARD_BORDER, "background")
        fill_round_rect(
            self.url_canvas,
            2,
            2,
            width - 2,
            height - 2,
            theme.BUTTON_RADIUS - 2,
            theme.BG_CARD,
            "background",
        )
        self.url_canvas.tag_lower("background")
        self.url_canvas.itemconfigure(
            self.url_entry_window,
            width=max(80, width - theme.FIELD_PADX * 2),
            height=height - theme.FIELD_PADY * 2,
        )
        self.url_canvas.coords(self.url_entry_window, theme.FIELD_PADX, height // 2)

    def _set_question_text(self, text: str) -> None:
        self.question_text = text
        self._draw_question_card()

    def _set_question_feedback(self, feedback: str) -> None:
        self.question_feedback = feedback
        self._draw_question_card()

    def _draw_question_card(self, _event: tk.Event | None = None) -> None:
        width = max(self.question_canvas.winfo_width(), 360)
        height = max(self.question_canvas.winfo_height(), 96)

        if self.question_feedback == "correct":
            face = theme.FEEDBACK_CORRECT_BG
            border = theme.FEEDBACK_CORRECT_BORDER
        elif self.question_feedback == "wrong":
            face = theme.FEEDBACK_WRONG_BG
            border = theme.FEEDBACK_WRONG_BORDER
        else:
            face = theme.BG_CARD
            border = theme.CARD_BORDER

        self.question_canvas.delete("all")
        fill_round_rect(self.question_canvas, 0, 0, width, height, theme.CARD_RADIUS, border)
        fill_round_rect(self.question_canvas, 2, 2, width - 2, height - 2, theme.CARD_RADIUS - 2, face)
        self.question_canvas.create_text(
            24,
            height // 2,
            text=self.question_text,
            width=max(240, width - 48),
            anchor="w",
            font=(theme.FONT_FAMILY, 16),
            fill=theme.TEXT_PRIMARY,
        )

    def _bind_keyboard_shortcuts(self) -> None:
        self.root.bind_all("<Return>", self.on_return_key, add="+")
        self.root.bind_all("<KP_Enter>", self.on_return_key, add="+")
        for index in range(1, 6):
            self.root.bind_all(str(index), lambda event, option_index=index - 1: self.on_number_key(option_index), add="+")

    def _render_option_bank(self, options: tuple[str, ...]) -> None:
        for child in self.options_inner.winfo_children():
            child.destroy()
        self.option_buttons = []

        chip_widths = [estimate_chip_width(option) for option in options]
        max_row_width = max(420, self.right_frame.winfo_width() - 120)
        max_chips_per_row = 3
        rows: list[list[tuple[int, str]]] = []
        current_row: list[tuple[int, str]] = []
        current_width = 0

        for index, (option, chip_width) in enumerate(zip(options, chip_widths, strict=True)):
            gap = theme.OPTION_GAP if current_row else 0
            if current_row and (
                len(current_row) >= max_chips_per_row
                or current_width + gap + chip_width > max_row_width
            ):
                rows.append(current_row)
                current_row = []
                current_width = 0
                gap = 0

            current_row.append((index, option))
            current_width += gap + chip_width

        if current_row:
            rows.append(current_row)

        indexed_buttons: list[DuolingoButton | None] = [None] * len(options)
        for row_items in rows:
            row_outer = tk.Frame(self.options_inner, bg=theme.BG_APP)
            row_outer.pack(pady=4, fill=tk.X)
            row_frame = tk.Frame(row_outer, bg=theme.BG_APP)
            row_frame.pack(anchor="center")
            for index, option in row_items:
                button = DuolingoButton(
                    row_frame,
                    text=option,
                    command=lambda selected_index=index: self.select_answer(selected_index),
                )
                button.pack(side=tk.LEFT, padx=theme.OPTION_GAP // 2)
                indexed_buttons[index] = button

        self.option_buttons = indexed_buttons

    def _show_options(self) -> None:
        self.options_center.grid()
        self._options_visible = True

    def _hide_options(self) -> None:
        self.options_center.grid_remove()
        self._options_visible = False
        self.pending_selection = None
        self.answer_revealed = False

    def on_return_key(self, event: tk.Event) -> str | None:
        focused = self.root.focus_get()
        if focused == self.url_entry:
            self.start_program()
            return "break"

        if self.answer_revealed:
            self.next_question()
            return "break"

        if self._options_visible and not self.answer_revealed and self.pending_selection is not None:
            self.submit_answer()
            return "break"

        return None

    def on_number_key(self, option_index: int) -> str | None:
        if self.root.focus_get() == self.url_entry:
            return None
        if not self._options_visible or self.answer_revealed:
            return None

        exercise = self.session.current_exercise
        if exercise is None or option_index >= len(exercise.options):
            return None

        self.select_answer(option_index)
        return "break"

    def select_answer(self, selected_index: int) -> None:
        if self.answer_revealed:
            return

        exercise = self.session.current_exercise
        if exercise is None or selected_index >= len(exercise.options):
            return

        self.pending_selection = selected_index
        for index, button in enumerate(self.option_buttons):
            if button is None:
                continue
            if index == selected_index:
                button.set_visual_state("selected")
            elif index < len(exercise.options):
                button.set_visual_state("default")

    def submit_answer(self) -> None:
        if self.answer_revealed or self.pending_selection is None:
            return
        self.check_answer(self.pending_selection)

    def update_info_label(self) -> None:
        if is_selenium_available():
            self.info_label.config(text="Standard scraping is ready. Browser fallback is available.")
        else:
            self.info_label.config(text="Standard scraping is ready. Browser fallback needs Selenium.")

    def start_program(self) -> None:
        raw_url = self.url_entry.get().strip()
        if not raw_url:
            messagebox.showerror("Error", "Please enter a valid URL.")
            return

        self.current_url = normalize_url(raw_url)
        self.url_entry.delete(0, tk.END)
        self.url_entry.insert(0, self.current_url)
        self.set_loading_state("Scraping webpage... Please wait.")
        self.scrape_in_background(scrape_webpage, self.handle_standard_scrape)

    def next_question(self) -> None:
        exercise = self.session.next_exercise()
        if exercise is None:
            messagebox.showerror("Error", "Could not create a question from the extracted text.")
            self.next_button.config(state=tk.DISABLED)
            return

        self.answer_revealed = False
        self.pending_selection = None
        self._show_options()
        self._render_option_bank(exercise.options)
        self.info_label.config(text="Choose a word, then press Enter.", fg=theme.TEXT_SECONDARY)
        self._set_question_feedback("neutral")
        self._set_question_text(exercise.prompt)

        self.next_button.config(state=tk.DISABLED)
        self.root.focus_set()
        self.update_stats()

    def check_answer(self, selected_index: int) -> None:
        exercise = self.session.current_exercise
        if exercise is None or selected_index >= len(exercise.options):
            return

        selected_answer = exercise.options[selected_index]
        result = self.session.check_answer(selected_answer)
        if result is None:
            return

        for index, button in enumerate(self.option_buttons):
            if button is None:
                continue
            option = str(button.cget("text"))
            is_selected = index == selected_index
            is_correct_option = normalize_word(option) == exercise.normalized_answer

            if is_correct_option:
                button.set_visual_state("correct")
            elif is_selected:
                button.set_visual_state("wrong")
            else:
                button.set_visual_state("disabled")

            button.configure(state=tk.DISABLED)

        if result.is_correct:
            self.info_label.config(text="Great job! Press Enter to continue.", fg=theme.REVIEW_CORRECT)
            self._set_question_feedback("correct")
        else:
            self.info_label.config(
                text=f"Correct answer: {result.correct_answer}. Press Enter to continue.",
                fg=theme.REVIEW_WRONG,
            )
            self._set_question_feedback("wrong")

        self.answer_revealed = True
        self.next_button.config(state=tk.NORMAL)
        self.root.focus_set()
        self.update_review_panel()
        self.update_stats()

    def scrape_in_background(self, scraper: Scraper, callback: ScrapeCallback) -> None:
        def worker() -> None:
            try:
                result = scraper(self.current_url)
            except ScrapeError as error:
                error_message = str(error)
                self.root.after(0, lambda: callback(None, error_message))
            except Exception:
                self.root.after(0, lambda: callback(None, "Unexpected scraping error. Try another URL."))
            else:
                self.root.after(0, lambda: callback(result, None))

        threading.Thread(target=worker, daemon=True).start()

    def handle_standard_scrape(self, result: ScrapeResult | None, error: str | None) -> None:
        if error is not None or result is None:
            self.finish_loading_with_error(error or "Could not extract readable text from the page.")
            return

        sentence_count = len(result.corpus.sentences)
        if sentence_count < 5 and is_selenium_available():
            retry = messagebox.askyesno(
                "Try browser scraping?",
                f"Standard scraping found {sentence_count} suitable sentences.\nTry browser automation?",
            )
            if retry:
                self.set_loading_state("Scraping with browser automation... Please wait.")
                self.scrape_in_background(scrape_with_selenium, self.handle_final_scrape)
                return

        self.load_scrape_result(result)

    def handle_final_scrape(self, result: ScrapeResult | None, error: str | None) -> None:
        if error is not None or result is None:
            self.finish_loading_with_error(error or "Could not extract readable text from the page.")
            return

        self.load_scrape_result(result)

    def load_scrape_result(self, result: ScrapeResult) -> None:
        self.session.load_corpus(result.corpus)
        self.start_button.config(state=tk.NORMAL)

        if len(result.corpus.sentences) < 3:
            messagebox.showwarning(
                "Warning",
                f"Only found {len(result.corpus.sentences)} suitable sentences. Try a page with more text.",
            )

        self.info_label.config(text=f"Loaded {len(result.corpus.sentences)} sentences with {result.source}.", fg=theme.TEXT_SECONDARY)
        self.update_review_panel()
        self.update_stats()
        self.next_question()

    def finish_loading_with_error(self, message: str) -> None:
        self.start_button.config(state=tk.NORMAL)
        self.clear_option_buttons()
        self.next_button.config(state=tk.DISABLED)
        self._set_question_feedback("wrong")
        self._set_question_text("Failed to scrape the webpage. Try a different URL.")
        self.info_label.config(text=message, fg=theme.REVIEW_WRONG)
        messagebox.showerror("Error", message)
        self.update_stats()

    def set_loading_state(self, question_text: str) -> None:
        self.start_button.config(state=tk.DISABLED)
        self.clear_option_buttons()
        self.next_button.config(state=tk.DISABLED)
        self._set_question_feedback("neutral")
        self._set_question_text(question_text)
        self.info_label.config(text="Loading page content...", fg=theme.TEXT_SECONDARY)

    def clear_option_buttons(self) -> None:
        for child in self.options_inner.winfo_children():
            child.destroy()
        self.option_buttons = []
        self._hide_options()

    def update_stats(self) -> None:
        stats = self.session.stats()
        self.stats_label.config(
            text=(
                f"Sentences: {stats.total_sentences} | To review: {stats.mistakes} | "
                f"Correct: {stats.correct} | Wrong: {stats.wrong}"
            )
        )

    def update_review_panel(self) -> None:
        self.review_text.config(state=tk.NORMAL)
        self.review_text.delete(1.0, tk.END)

        if self.session.mistakes:
            for index, mistake in enumerate(reversed(self.session.mistakes), 1):
                self._insert_mistake(index, mistake)
        else:
            self.review_text.insert(tk.END, "No mistakes yet.\n\n", "body")
            self.review_text.insert(
                tk.END,
                "When you pick the wrong word, it will show up here with the correct answer marked in green.",
                "muted",
            )

        self.review_text.config(state=tk.DISABLED)
        self.review_text.see(tk.END)

    def _insert_mistake(self, index: int, mistake: MistakeRecord) -> None:
        self.review_text.insert(tk.END, f"{index}. ", "muted")
        before, after = mistake.prompt.split(BLANK, 1)
        self.review_text.insert(tk.END, before, "body")
        self.review_text.insert(tk.END, mistake.selected_answer, "wrong")
        self.review_text.insert(tk.END, after + "\n", "body")
        self.review_text.insert(tk.END, "Correct: ", "muted")
        self.review_text.insert(tk.END, mistake.correct_answer, "correct")
        self.review_text.insert(tk.END, "\n\n", "body")

    def on_window_resize(self, event: tk.Event) -> None:
        if event.widget == self.root:
            self._draw_question_card()
            self.review_hint.config(wraplength=max(240, self.left_frame.winfo_width() - 32))

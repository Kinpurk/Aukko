from __future__ import annotations

from collections.abc import Callable
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from .app_state import (
    DEFAULT_EXPORT_FILENAME,
    QuizSession,
    ReviewRecord,
    corrected_sentence_parts,
    save_sentences_to_file,
)
from . import theme
from .text_processing import normalize_word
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
        self.left_frame.grid_rowconfigure(3, weight=0)
        self.left_frame.grid_columnconfigure(0, weight=1)

        self.review_title = tk.Label(
            self.left_frame,
            text="Review Sentences",
            bg=theme.BG_SIDEBAR,
            fg=theme.TEXT_PRIMARY,
            font=theme.FONT_TITLE,
            anchor="w",
        )
        self.review_title.grid(row=0, column=0, padx=theme.CARD_PADX, pady=(theme.CARD_PADY, 4), sticky="w")

        self.review_hint = tk.Label(
            self.left_frame,
            text="Answered sentences appear here with the inserted word highlighted.",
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

        self.review_inner_canvas = tk.Canvas(
            self.review_card,
            bg=theme.BG_CARD,
            highlightthickness=0,
            borderwidth=0,
        )
        self.review_inner_canvas.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

        self.review_list_frame = tk.Frame(self.review_inner_canvas, bg=theme.BG_CARD)
        self.review_list_window = self.review_inner_canvas.create_window(
            0,
            0,
            anchor="nw",
            window=self.review_list_frame,
        )
        self.review_list_frame.bind("<Configure>", self._on_review_list_configure)
        self.review_inner_canvas.bind("<Configure>", self._on_review_inner_resize)

        self.review_scrollbar = tk.Scrollbar(self.review_card, orient=tk.VERTICAL, command=self.review_inner_canvas.yview)
        self.review_inner_canvas.configure(yscrollcommand=self._sync_review_scrollbar)

        self.review_actions = tk.Frame(self.left_frame, bg=theme.BG_SIDEBAR)
        self.review_actions.grid(row=3, column=0, sticky="ew", padx=theme.CARD_PADX, pady=(0, theme.CARD_PADY))
        self.review_actions.grid_columnconfigure(0, weight=1)
        self.review_actions.grid_columnconfigure(1, weight=1)

        self.save_sentences_button = ActionButton(
            self.review_actions,
            text="Save sentences",
            command=self.save_review_sentences,
            state=tk.DISABLED,
            bg=theme.ACCENT_GREEN,
            shadow=theme.ACCENT_GREEN_SHADOW,
            font=theme.FONT_BODY,
            hover_bg="#46B800",
            hover_shadow="#3D9700",
            min_width=118,
            padx=14,
        )
        self.save_sentences_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.clear_sentences_button = ActionButton(
            self.review_actions,
            text="Clear all",
            command=self.clear_review_sentences,
            state=tk.DISABLED,
            bg=theme.REVIEW_WRONG,
            shadow="#D93636",
            fg="#FFFFFF",
            font=theme.FONT_BODY,
            hover_bg="#E43F3F",
            hover_shadow="#C62F2F",
            min_width=118,
            padx=14,
        )
        self.clear_sentences_button.grid(row=0, column=1, sticky="ew", padx=(6, 0))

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

    def _sync_review_scrollbar(self, first: str, last: str) -> None:
        self.review_scrollbar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            self.review_scrollbar.grid_remove()
        else:
            self.review_scrollbar.grid(row=0, column=1, sticky="ns")

    def _on_review_list_configure(self, _event: tk.Event | None = None) -> None:
        self.review_inner_canvas.configure(scrollregion=self.review_inner_canvas.bbox("all"))

    def _on_review_inner_resize(self, event: tk.Event) -> None:
        self.review_inner_canvas.itemconfigure(self.review_list_window, width=event.width)

    def _draw_review_card(self, _event: tk.Event | None = None) -> None:
        width = max(self.review_canvas.winfo_width(), 180)
        height = max(self.review_canvas.winfo_height(), 120)
        inset = 8
        self.review_canvas.delete("background")
        fill_round_rect(
            self.review_canvas,
            0,
            0,
            width - 1,
            height - 1,
            theme.CARD_RADIUS,
            theme.CARD_BORDER,
            "background",
        )
        fill_round_rect(
            self.review_canvas,
            2,
            2,
            width - 3,
            height - 3,
            theme.CARD_RADIUS - 2,
            theme.BG_CARD,
            "background",
        )
        self.review_canvas.tag_lower("background")
        self.review_canvas.coords(self.review_card_window, inset, inset)
        self.review_canvas.itemconfigure(
            self.review_card_window,
            width=width - inset * 2,
            height=height - inset * 2,
        )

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
        if result.is_correct:
            self.append_latest_review_record()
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
        for child in self.review_list_frame.winfo_children():
            child.destroy()

        if self.session.review_records:
            for record_index, record in enumerate(self.session.review_records):
                self._create_review_row(record_index, record)
        else:
            self._create_empty_review_label()

        self._on_review_list_configure()
        self._update_review_actions()
        self.update_stats()

    def append_latest_review_record(self) -> None:
        if not self.session.review_records:
            return

        if len(self.session.review_records) == 1:
            for child in self.review_list_frame.winfo_children():
                child.destroy()

        record_index = len(self.session.review_records) - 1
        self._create_review_row(record_index, self.session.review_records[record_index])
        self._on_review_list_configure()
        self._update_review_actions()
        self.root.after_idle(lambda: self.review_inner_canvas.yview_moveto(1.0))

    def _create_empty_review_label(self) -> None:
        empty_label = tk.Label(
            self.review_list_frame,
            text="No reviewed sentences yet.\n\nAnswered sentences will appear here with the inserted word highlighted.",
            bg=theme.BG_CARD,
            fg=theme.TEXT_SECONDARY,
            font=theme.FONT_SMALL,
            justify="left",
            anchor="nw",
            wraplength=240,
        )
        empty_label.pack(fill=tk.X, padx=4, pady=4)

    def _update_review_actions(self) -> None:
        has_records = bool(self.session.review_records)
        button_state = tk.NORMAL if has_records else tk.DISABLED
        self.save_sentences_button.config(state=button_state)
        self.clear_sentences_button.config(state=button_state)

    def _create_review_row(self, record_index: int, record: ReviewRecord) -> None:
        row = tk.Frame(self.review_list_frame, bg=theme.BG_CARD)
        row.pack(fill=tk.X, padx=2, pady=(0, 6))

        sentence_text = tk.Text(
            row,
            height=1,
            wrap=tk.WORD,
            font=theme.FONT_BODY,
            bg=theme.BG_CARD,
            fg=theme.TEXT_PRIMARY,
            relief=tk.FLAT,
            borderwidth=0,
            highlightthickness=0,
            padx=0,
            pady=4,
            cursor="arrow",
        )
        sentence_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4, 36))
        sentence_text.tag_configure("muted", foreground=theme.TEXT_SECONDARY, font=theme.FONT_SMALL)
        sentence_text.tag_configure("body", foreground=theme.TEXT_PRIMARY, font=theme.FONT_BODY)
        sentence_text.tag_configure("correct", foreground=theme.REVIEW_CORRECT, font=(theme.FONT_FAMILY, 11, "bold"))

        before, correct, after = corrected_sentence_parts(record)
        sentence_text.insert(tk.END, f"{record_index + 1}. ", "muted")
        sentence_text.insert(tk.END, before, "body")
        sentence_text.insert(tk.END, correct, "correct")
        sentence_text.insert(tk.END, after, "body")
        sentence_text.config(state=tk.DISABLED)
        fitted_width = [0]

        def fit_on_resize(event: tk.Event) -> None:
            if event.width == fitted_width[0]:
                return
            fitted_width[0] = event.width
            self.root.after_idle(lambda widget=sentence_text: self._fit_text_height(widget))

        sentence_text.bind("<Configure>", fit_on_resize)

        remove_button = tk.Canvas(
            row,
            bg=theme.BG_CARD,
            width=28,
            height=28,
            highlightthickness=0,
            borderwidth=0,
            cursor="hand2",
        )
        self._draw_remove_button(remove_button, hovered=False)

        def show_remove(_event: tk.Event | None = None) -> None:
            row.config(bg=theme.BG_APP)
            sentence_text.config(bg=theme.BG_APP)
            remove_button.config(bg=theme.BG_APP)
            remove_button.place(relx=1.0, x=-4, y=4, anchor="ne")

        def schedule_hide(_event: tk.Event | None = None) -> None:
            self.root.after(30, lambda: self._hide_remove_if_outside(row, sentence_text, remove_button))

        row.bind("<Enter>", show_remove)
        row.bind("<Leave>", schedule_hide)
        sentence_text.bind("<Enter>", show_remove)
        sentence_text.bind("<Leave>", schedule_hide)
        remove_button.bind("<Enter>", lambda event: self._draw_remove_button(remove_button, hovered=True))
        remove_button.bind("<Leave>", schedule_hide)
        remove_button.bind("<Button-1>", lambda event, index=record_index: self.remove_review_sentence(index))

    def _fit_text_height(self, text_widget: tk.Text) -> None:
        if not text_widget.winfo_exists():
            return
        text_widget.update_idletasks()
        display_lines = text_widget.count("1.0", "end-1c", "displaylines")
        line_count = int(display_lines[0]) + 1 if display_lines else 1
        text_widget.config(height=max(1, line_count))

    def _draw_remove_button(self, canvas: tk.Canvas, hovered: bool) -> None:
        canvas.delete("all")
        face = theme.REVIEW_WRONG if hovered else theme.FEEDBACK_WRONG_BG
        text_color = "#FFFFFF" if hovered else theme.REVIEW_WRONG
        fill_round_rect(canvas, 0, 0, 28, 28, 8, face)
        canvas.create_text(14, 13, text="×", fill=text_color, font=(theme.FONT_FAMILY, 14, "bold"))

    def _hide_remove_if_outside(
        self,
        row: tk.Frame,
        sentence_text: tk.Text,
        remove_button: tk.Canvas,
    ) -> None:
        hovered_widget = self.root.winfo_containing(self.root.winfo_pointerx(), self.root.winfo_pointery())
        current = hovered_widget
        while current is not None:
            if current == row:
                return
            current = current.master

        remove_button.place_forget()
        row.config(bg=theme.BG_CARD)
        sentence_text.config(bg=theme.BG_CARD)
        remove_button.config(bg=theme.BG_CARD)
        self._draw_remove_button(remove_button, hovered=False)

    def remove_review_sentence(self, record_index: int) -> None:
        if not messagebox.askyesno("Remove sentence", "Remove this sentence from the review list?"):
            return

        self.session.remove_review_record_at(record_index)
        self.update_review_panel()

    def clear_review_sentences(self) -> None:
        if not self.session.review_records:
            return

        if not messagebox.askyesno("Clear all sentences", "Remove all sentences from the review list?"):
            return

        self.session.clear_review_records()
        self.update_review_panel()

    def save_review_sentences(self) -> None:
        records = self.session.review_records
        if not records:
            messagebox.showinfo("Nothing to save", "No corrected sentences yet.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            initialfile=DEFAULT_EXPORT_FILENAME,
            filetypes=(("Text files", "*.txt"), ("All files", "*.*")),
            title="Save corrected sentences",
        )
        if not file_path:
            return

        try:
            save_sentences_to_file(records, file_path)
        except OSError:
            messagebox.showerror("Error", "Could not save the file.")
            return

        messagebox.showinfo("Saved", f"Saved {len(records)} sentence(s) to file.")

    def on_window_resize(self, event: tk.Event) -> None:
        if event.widget == self.root:
            self._draw_question_card()
            self.review_hint.config(wraplength=max(240, self.left_frame.winfo_width() - 32))

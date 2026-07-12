from __future__ import annotations

from collections.abc import Callable
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext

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
from .widgets import ActionButton, DuolingoButton


Scraper = Callable[[str], ScrapeResult]
ScrapeCallback = Callable[[ScrapeResult | None, str | None], None]

OPTION_GRID = (
    (0, 0),
    (0, 1),
    (1, 0),
    (1, 1),
    (2, 0),
)


class LanguageLearningApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Aukko")
        self.root.configure(bg=theme.BG_APP)
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)

        self.session = QuizSession()
        self.current_url = ""
        self.option_buttons: list[DuolingoButton] = []

        self._build_sidebar()
        self._build_main_area()
        self._configure_review_tags()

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

        self.review_text = scrolledtext.ScrolledText(
            self.left_frame,
            width=34,
            height=24,
            wrap=tk.WORD,
            font=theme.FONT_BODY,
            bg=theme.BG_CARD,
            fg=theme.TEXT_PRIMARY,
            relief=tk.FLAT,
            highlightbackground="#ECECEC",
            highlightthickness=1,
            padx=10,
            pady=10,
        )
        self.review_text.grid(row=2, column=0, sticky="nsew", padx=theme.CARD_PADX, pady=(0, theme.CARD_PADY))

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

        self.url_entry = tk.Entry(
            self.top_frame,
            font=theme.FONT_BODY,
            relief=tk.FLAT,
            highlightbackground="#DEDEDE",
            highlightthickness=1,
        )
        self.url_entry.grid(row=0, column=1, sticky="ew", ipady=6)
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

        self.question_frame = tk.Frame(
            self.right_frame,
            bg=theme.BG_CARD,
            highlightbackground="#ECECEC",
            highlightthickness=1,
        )
        self.question_frame.grid(row=2, column=0, sticky="ew", pady=(0, 20))
        self.question_frame.grid_columnconfigure(0, weight=1)

        self.question_label = tk.Label(
            self.question_frame,
            text="Click Start and enter a URL to begin.",
            wraplength=560,
            justify="left",
            font=(theme.FONT_FAMILY, 16),
            padx=24,
            pady=24,
            bg=theme.BG_CARD,
            fg=theme.TEXT_PRIMARY,
            anchor="w",
        )
        self.question_label.grid(row=0, column=0, sticky="w")

        self.options_outer = tk.Frame(self.right_frame, bg=theme.BG_APP)
        self.options_outer.grid(row=3, column=0, sticky="n")
        self.options_outer.grid_columnconfigure(0, weight=1)
        self.options_outer.grid_columnconfigure(1, weight=1)

        for index in range(4):
            row, column = OPTION_GRID[index]
            button = DuolingoButton(
                self.options_outer,
                text="",
                command=lambda selected_index=index: self.check_answer(selected_index),
            )
            button.grid(row=row, column=column, padx=8, pady=8, sticky="")
            self.option_buttons.append(button)

        self.option_fifth_row = tk.Frame(self.options_outer, bg=theme.BG_APP)
        self.option_fifth_row.grid(row=2, column=0, columnspan=2, pady=8)

        fifth_button = DuolingoButton(
            self.option_fifth_row,
            text="",
            command=lambda: self.check_answer(4),
        )
        fifth_button.pack()
        self.option_buttons.append(fifth_button)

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

        self.info_label.config(text="Choose the missing word.", fg=theme.TEXT_SECONDARY)
        self.question_label.config(text=exercise.prompt)
        for index, option in enumerate(exercise.options):
            button = self.option_buttons[index]
            button.configure(text=option, state=tk.NORMAL)
            button.set_visual_state("default")

        self.next_button.config(state=tk.DISABLED)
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
            self.info_label.config(text="Great job!", fg=theme.REVIEW_CORRECT)
        else:
            self.info_label.config(
                text=f"Correct answer: {result.correct_answer}",
                fg=theme.REVIEW_WRONG,
            )

        self.next_button.config(state=tk.NORMAL)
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
        self.question_label.config(text="Failed to scrape the webpage. Try a different URL.")
        self.info_label.config(text=message, fg=theme.REVIEW_WRONG)
        messagebox.showerror("Error", message)
        self.update_stats()

    def set_loading_state(self, question_text: str) -> None:
        self.start_button.config(state=tk.DISABLED)
        self.clear_option_buttons()
        self.next_button.config(state=tk.DISABLED)
        self.question_label.config(text=question_text)
        self.info_label.config(text="Loading page content...", fg=theme.TEXT_SECONDARY)

    def clear_option_buttons(self) -> None:
        for button in self.option_buttons:
            button.configure(text="", state=tk.DISABLED)
            button.set_visual_state("disabled")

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
            new_width = self.right_frame.winfo_width() - 48
            wraplength = max(360, new_width)
            self.question_label.config(wraplength=wraplength)
            self.review_hint.config(wraplength=max(240, self.left_frame.winfo_width() - 32))

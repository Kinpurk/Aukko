from __future__ import annotations

from collections.abc import Callable
import threading
import tkinter as tk
from tkinter import messagebox, scrolledtext

from .app_state import QuizSession
from .text_processing import normalize_word
from .web_scraper import (
    ScrapeError,
    ScrapeResult,
    is_selenium_available,
    normalize_url,
    scrape_webpage,
    scrape_with_selenium,
)


Scraper = Callable[[str], ScrapeResult]
ScrapeCallback = Callable[[ScrapeResult | None, str | None], None]


class LanguageLearningApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Aukko")
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)

        self.session = QuizSession()
        self.current_url = ""
        self.option_buttons: list[tk.Button] = []

        self.left_frame = tk.Frame(root, width=300, bg="lightgray")
        self.left_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        self.left_frame.grid_propagate(False)
        self.left_frame.grid_rowconfigure(1, weight=1)
        self.left_frame.grid_columnconfigure(0, weight=1)

        self.saved_label = tk.Label(self.left_frame, text="Saved Sentences", bg="lightgray", font=("Arial", 12, "bold"))
        self.saved_label.grid(row=0, column=0, pady=10, sticky="ew")

        self.saved_text = scrolledtext.ScrolledText(
            self.left_frame,
            width=35,
            height=20,
            wrap=tk.WORD,
            font=("Arial", 10),
            bg="white",
        )
        self.saved_text.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self.saved_text.config(state=tk.DISABLED)

        self.right_frame = tk.Frame(root)
        self.right_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        self.right_frame.grid_rowconfigure(3, weight=1)
        self.right_frame.grid_columnconfigure(0, weight=1)

        self.top_frame = tk.Frame(self.right_frame)
        self.top_frame.grid(row=0, column=0, sticky="ew", pady=10)
        self.top_frame.grid_columnconfigure(1, weight=1)

        self.url_label = tk.Label(self.top_frame, text="Enter URL:")
        self.url_label.grid(row=0, column=0, padx=(10, 5), pady=5, sticky="w")

        self.url_entry = tk.Entry(self.top_frame, width=50)
        self.url_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        self.url_entry.insert(0, "https://en.wikipedia.org/wiki/Python_(programming_language)")

        self.start_button = tk.Button(self.top_frame, text="Start", command=self.start_program, width=10, bg="lightblue")
        self.start_button.grid(row=0, column=2, padx=(5, 10), pady=5, sticky="e")

        self.info_label = tk.Label(self.top_frame, text="", fg="gray")
        self.info_label.grid(row=1, column=0, columnspan=3, padx=10, pady=(0, 5), sticky="w")

        self.question_frame = tk.Frame(self.right_frame, relief=tk.RAISED, borderwidth=2, bg="white")
        self.question_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(10, 20))
        self.question_frame.grid_columnconfigure(0, weight=1)

        self.question_label = tk.Label(
            self.question_frame,
            text="Click 'Start' to begin. Enter a URL above.",
            wraplength=500,
            justify="left",
            font=("Arial", 12),
            padx=20,
            pady=20,
            bg="white",
        )
        self.question_label.grid(row=0, column=0, sticky="w")

        self.options_frame = tk.Frame(self.right_frame)
        self.options_frame.grid(row=2, column=0, sticky="nsew", padx=10, pady=10)
        self.options_frame.grid_columnconfigure(0, weight=1)

        for index in range(5):
            button = tk.Button(
                self.options_frame,
                text="",
                wraplength=500,
                justify="center",
                anchor="center",
                font=("Arial", 10),
                bg=self._button_color(index),
                command=lambda selected_index=index: self.check_answer(selected_index),
            )
            button.grid(row=index, column=0, sticky="ew", pady=2, ipady=8)
            self.option_buttons.append(button)

        self.bottom_frame = tk.Frame(self.right_frame)
        self.bottom_frame.grid(row=3, column=0, sticky="se", pady=10)
        self.bottom_frame.grid_columnconfigure(0, weight=1)

        self.stats_label = tk.Label(self.bottom_frame, text="", font=("Arial", 9), fg="gray")
        self.stats_label.grid(row=0, column=0, sticky="w", padx=10)

        self.next_button = tk.Button(
            self.bottom_frame,
            text="Next Question",
            command=self.next_question,
            state=tk.DISABLED,
            width=15,
            font=("Arial", 10, "bold"),
            bg="#4CAF50",
            fg="white",
        )
        self.next_button.grid(row=0, column=1, padx=10, pady=10)

        self.root.bind("<Configure>", self.on_window_resize)
        self.update_info_label()
        self.update_saved_text()
        self.update_stats()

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

        self.info_label.config(text="Choose the missing word.")
        self.question_label.config(text=exercise.prompt)
        for index, option in enumerate(exercise.options):
            self.option_buttons[index].config(text=option, state=tk.NORMAL, bg=self._button_color(index))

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
            option = button.cget("text")
            is_selected = index == selected_index
            is_correct_option = normalize_word(option) == exercise.normalized_answer

            if is_correct_option:
                button.config(bg="#ccffcc")
            elif is_selected:
                button.config(bg="#ffcccc")
            else:
                button.config(bg=self._button_color(index))

            button.config(state=tk.DISABLED)

        if result.is_correct:
            self.info_label.config(text=f"Correct: {result.correct_answer}")
        else:
            self.info_label.config(text=f"Wrong. Correct answer: {result.correct_answer}")

        self.next_button.config(state=tk.NORMAL)
        self.update_saved_text()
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

        self.info_label.config(text=f"Loaded {len(result.corpus.sentences)} sentences with {result.source}.")
        self.update_saved_text()
        self.update_stats()
        self.next_question()

    def finish_loading_with_error(self, message: str) -> None:
        self.start_button.config(state=tk.NORMAL)
        self.clear_option_buttons()
        self.next_button.config(state=tk.DISABLED)
        self.question_label.config(text="Failed to scrape the webpage. Try a different URL.")
        self.info_label.config(text=message)
        messagebox.showerror("Error", message)
        self.update_stats()

    def set_loading_state(self, question_text: str) -> None:
        self.start_button.config(state=tk.DISABLED)
        self.clear_option_buttons()
        self.next_button.config(state=tk.DISABLED)
        self.question_label.config(text=question_text)
        self.info_label.config(text="Loading page content...")

    def disable_option_buttons(self) -> None:
        for index, button in enumerate(self.option_buttons):
            button.config(state=tk.DISABLED, bg=self._button_color(index))

    def clear_option_buttons(self) -> None:
        for index, button in enumerate(self.option_buttons):
            button.config(text="", state=tk.DISABLED, bg=self._button_color(index))

    def update_stats(self) -> None:
        stats = self.session.stats()
        self.stats_label.config(
            text=(
                f"Sentences: {stats.total_sentences} | Saved: {stats.saved_sentences} | "
                f"Correct: {stats.correct} | Wrong: {stats.wrong}"
            )
        )

    def update_saved_text(self) -> None:
        self.saved_text.config(state=tk.NORMAL)
        self.saved_text.delete(1.0, tk.END)

        if self.session.saved_sentences:
            for index, sentence in enumerate(self.session.saved_sentences, 1):
                self.saved_text.insert(tk.END, f"{index}. {sentence}\n")
                self.saved_text.insert(tk.END, "-" * 50 + "\n")
        else:
            self.saved_text.insert(tk.END, "No saved sentences yet.\n")

        self.saved_text.config(state=tk.DISABLED)
        self.saved_text.see(tk.END)

    def on_window_resize(self, event: tk.Event) -> None:
        if event.widget == self.root:
            new_width = self.right_frame.winfo_width() - 40
            wraplength = max(300, new_width - 40)
            self.question_label.config(wraplength=wraplength)

            for button in self.option_buttons:
                button.config(wraplength=wraplength)

    def _button_color(self, index: int) -> str:
        return "#f0f0f0" if index % 2 == 0 else "#e8e8e8"

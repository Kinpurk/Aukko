import random
import tempfile
import unittest
from pathlib import Path

from aukko.app_state import (
    DEFAULT_EXPORT_FILENAME,
    MistakeRecord,
    QuizSession,
    collect_corrected_sentences,
    corrected_sentence_parts,
    format_highlighted_word,
    format_mistake_for_export,
    format_sentences_for_export,
    save_sentences_to_file,
)
from aukko.text_processing import TextCorpus


WORDS = (
    "students",
    "explore",
    "fascinating",
    "ecosystems",
    "summer",
    "lessons",
    "teacher",
    "reading",
    "grammar",
    "practice",
    "vocabulary",
    "context",
)


class QuizSessionTests(unittest.TestCase):
    def test_correct_answer_updates_stats_without_adding_mistake(self) -> None:
        session = QuizSession(rng=random.Random(1))
        session.load_corpus(
            TextCorpus(
                sentences=("Students explore fascinating ecosystems during summer lessons.",),
                words=WORDS,
            )
        )

        exercise = session.next_exercise()

        self.assertIsNotNone(exercise)
        assert exercise is not None
        result = session.check_answer(exercise.answer)
        stats = session.stats()

        self.assertIsNotNone(result)
        assert result is not None
        self.assertTrue(result.is_correct)
        self.assertEqual(stats.answered, 1)
        self.assertEqual(stats.correct, 1)
        self.assertEqual(stats.wrong, 0)
        self.assertEqual(stats.mistakes, 0)
        self.assertEqual(session.mistakes, [])

    def test_wrong_answer_updates_stats_and_records_mistake(self) -> None:
        session = QuizSession(rng=random.Random(2))
        session.load_corpus(
            TextCorpus(
                sentences=("Students practice vocabulary through meaningful context and repetition.",),
                words=WORDS,
            )
        )

        exercise = session.next_exercise()

        self.assertIsNotNone(exercise)
        assert exercise is not None
        result = session.check_answer("incorrect")
        stats = session.stats()

        self.assertIsNotNone(result)
        assert result is not None
        self.assertFalse(result.is_correct)
        self.assertEqual(stats.answered, 1)
        self.assertEqual(stats.correct, 0)
        self.assertEqual(stats.wrong, 1)
        self.assertEqual(stats.mistakes, 1)
        self.assertEqual(
            session.mistakes,
            [
                MistakeRecord(
                    sentence=exercise.sentence,
                    prompt=exercise.prompt,
                    correct_answer=exercise.answer,
                    selected_answer="incorrect",
                )
            ],
        )

    def test_next_exercise_does_not_repeat_before_all_sentences_are_used(self) -> None:
        session = QuizSession(rng=random.Random(3))
        session.load_corpus(
            TextCorpus(
                sentences=(
                    "Students explore fascinating ecosystems during summer lessons.",
                    "Teachers prepare vocabulary practice through meaningful reading context.",
                ),
                words=WORDS,
            )
        )

        first = session.next_exercise()
        second = session.next_exercise()

        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        assert first is not None
        assert second is not None
        self.assertNotEqual(first.sentence, second.sentence)

    def test_corrected_sentence_parts_replaces_blank_with_correct_answer(self) -> None:
        mistake = MistakeRecord(
            sentence="Students practice vocabulary through meaningful context and repetition.",
            prompt="Students practice ______ through meaningful context and repetition.",
            correct_answer="vocabulary",
            selected_answer="grammar",
        )

        self.assertEqual(
            corrected_sentence_parts(mistake),
            (
                "Students practice ",
                "vocabulary",
                " through meaningful context and repetition.",
            ),
        )

    def test_format_mistake_for_export_highlights_correct_word(self) -> None:
        mistake = MistakeRecord(
            sentence="Students practice vocabulary through meaningful context and repetition.",
            prompt="Students practice ______ through meaningful context and repetition.",
            correct_answer="vocabulary",
            selected_answer="grammar",
        )

        self.assertEqual(format_highlighted_word("vocabulary"), "--vocabulary--")
        self.assertEqual(
            format_mistake_for_export(mistake, 1),
            "1. Students practice --vocabulary-- through meaningful context and repetition.",
        )

    def test_collect_and_save_corrected_sentences(self) -> None:
        mistakes = (
            MistakeRecord(
                sentence="First corrected sentence.",
                prompt="First ______ sentence.",
                correct_answer="corrected",
                selected_answer="wrong",
            ),
            MistakeRecord(
                sentence="Second corrected sentence.",
                prompt="Second ______ sentence.",
                correct_answer="corrected",
                selected_answer="wrong",
            ),
        )

        sentences = collect_corrected_sentences(mistakes)

        self.assertEqual(sentences, ("First corrected sentence.", "Second corrected sentence."))
        self.assertEqual(
            format_sentences_for_export(mistakes),
            "1. First --corrected-- sentence.\n2. Second --corrected-- sentence.",
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            file_path = Path(temp_dir) / DEFAULT_EXPORT_FILENAME
            save_sentences_to_file(mistakes, str(file_path))
            self.assertEqual(
                file_path.read_text(encoding="utf-8"),
                "1. First --corrected-- sentence.\n2. Second --corrected-- sentence.",
            )

    def test_clear_and_remove_mistakes(self) -> None:
        session = QuizSession(rng=random.Random(4))
        session.load_corpus(
            TextCorpus(
                sentences=(
                    "Students practice vocabulary through meaningful context and repetition.",
                    "Teachers prepare vocabulary practice through meaningful reading context.",
                ),
                words=WORDS,
            )
        )

        first = session.next_exercise()
        assert first is not None
        session.check_answer("incorrect")

        second = session.next_exercise()
        assert second is not None
        session.check_answer("incorrect")

        self.assertEqual(len(session.mistakes), 2)

        session.remove_mistake_at(0)
        self.assertEqual(len(session.mistakes), 1)

        session.clear_mistakes()
        self.assertEqual(session.mistakes, [])


if __name__ == "__main__":
    unittest.main()

import random
import unittest

from aukko.app_state import MistakeRecord, QuizSession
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


if __name__ == "__main__":
    unittest.main()

import random
import unittest

from aukko.text_processing import (
    BLANK,
    build_corpus,
    create_fill_in_the_blank,
    extract_sentences,
    extract_words,
    looks_like_url,
    normalize_word,
)


class TextProcessingTests(unittest.TestCase):
    def test_normalize_word_strips_punctuation_and_case(self) -> None:
        self.assertEqual(normalize_word("Learning!"), "learning")
        self.assertEqual(normalize_word("teacher's"), "teachers")

    def test_build_corpus_filters_short_and_number_heavy_sentences(self) -> None:
        text = (
            "Tiny sentence. "
            "The thoughtful teacher prepares engaging reading materials for curious students. "
            "ISBN 978-0-123456-47-2 was printed on pages 10-45 with 12345 markers. "
            "[ 58 ] Hammond, Mark; von Lowis, Martin archived from the original on 4 February. "
            "Students practice vocabulary through meaningful context and careful repetition."
        )

        corpus = build_corpus(text)

        self.assertEqual(
            corpus.sentences,
            (
                "The thoughtful teacher prepares engaging reading materials for curious students.",
                "Students practice vocabulary through meaningful context and careful repetition.",
            ),
        )
        self.assertIn("teacher", corpus.words)
        self.assertIn("vocabulary", corpus.words)
        self.assertNotIn("the", corpus.words)

    def test_looks_like_url_detects_http_and_path_links(self) -> None:
        self.assertTrue(
            looks_like_url(
                "https://veteraanienperinto.fi/index.php/jatkosota-etusivu/"
                "jatkosodan-kertomukset/aselepo/muisteloita-sotatoimialueelta-kesasota/"
            )
        )
        self.assertTrue(looks_like_url("www.example.com/page"))
        self.assertTrue(looks_like_url("Read more at /jatkosota-etusivu/jatkosodan-kertomukset/ today."))
        self.assertFalse(looks_like_url("Students practice vocabulary through meaningful context."))

    def test_build_corpus_filters_url_sentences(self) -> None:
        text = (
            "https://veteraanienperinto.fi/index.php/jatkosota-etusivu/"
            "jatkosodan-kertomukset/aselepo/muisteloita-sotatoimialueelta-kesasota/ . "
            "Students practice vocabulary through meaningful context and careful repetition."
        )

        corpus = build_corpus(text)

        self.assertEqual(
            corpus.sentences,
            ("Students practice vocabulary through meaningful context and careful repetition.",),
        )

    def test_extract_sentences_ignores_url_fragments_after_dot_split(self) -> None:
        text = (
            "See https://docs.python.org/3/library/re.html for details. "
            "Students practice vocabulary through meaningful context and careful repetition."
        )

        sentences = extract_sentences(text)

        self.assertEqual(
            sentences,
            ("Students practice vocabulary through meaningful context and careful repetition.",),
        )

    def test_extract_words_filters_common_short_long_and_name_like_words(self) -> None:
        words = extract_words(
            "The tutor uses tiny AI and C-derived Hammond examples with extraordinarilylongwordhere grammar practice."
        )

        self.assertIn("tutor", words)
        self.assertIn("grammar", words)
        self.assertNotIn("the", words)
        self.assertNotIn("ai", words)
        self.assertNotIn("cderived", words)
        self.assertNotIn("hammond", words)
        self.assertNotIn("extraordinarilylongwordhere", words)

    def test_create_fill_in_the_blank_returns_prompt_answer_and_options(self) -> None:
        sentence = "Students explore fascinating ecosystems during summer lessons."
        words = (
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
        )

        exercise = create_fill_in_the_blank(sentence, words, random.Random(3))

        self.assertIsNotNone(exercise)
        assert exercise is not None
        self.assertIn(BLANK, exercise.prompt)
        self.assertNotIn(exercise.answer, exercise.prompt)
        self.assertEqual(len(exercise.options), 5)
        self.assertIn(exercise.answer, exercise.options)
        self.assertEqual(exercise.normalized_answer, normalize_word(exercise.answer))

    def test_create_fill_in_the_blank_skips_first_names_and_hyphenated_words(self) -> None:
        sentence = "Hammond wrote C-derived examples for careful grammar practice during lessons."
        words = (
            "wrote",
            "examples",
            "careful",
            "grammar",
            "practice",
            "during",
            "lessons",
            "reading",
            "teacher",
            "context",
        )

        exercise = create_fill_in_the_blank(sentence, words, random.Random(4))

        self.assertIsNotNone(exercise)
        assert exercise is not None
        self.assertNotEqual(exercise.answer, "Hammond")
        self.assertNotEqual(exercise.answer, "C-derived")
        self.assertIn("Hammond", exercise.prompt)
        self.assertIn("C-derived", exercise.prompt)


if __name__ == "__main__":
    unittest.main()

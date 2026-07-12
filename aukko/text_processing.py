from __future__ import annotations

from dataclasses import dataclass
import random
import re
from collections.abc import Sequence


BLANK = "______"
OPTION_COUNT = 5
MIN_ANSWER_LENGTH = 4
MAX_ANSWER_LENGTH = 18

WORD_PATTERN = re.compile(r"\b[A-Za-z][A-Za-z'-]{2,}\b")
SENTENCE_SPLIT_PATTERN = re.compile(r"(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=[.!?])\s+")

COMMON_WORDS = {
    "about",
    "after",
    "again",
    "against",
    "also",
    "although",
    "and",
    "any",
    "are",
    "because",
    "been",
    "before",
    "being",
    "between",
    "but",
    "can",
    "could",
    "day",
    "did",
    "does",
    "for",
    "from",
    "get",
    "had",
    "has",
    "have",
    "her",
    "him",
    "his",
    "how",
    "into",
    "its",
    "let",
    "man",
    "new",
    "not",
    "now",
    "old",
    "one",
    "our",
    "out",
    "put",
    "say",
    "see",
    "she",
    "should",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "these",
    "they",
    "this",
    "too",
    "two",
    "use",
    "was",
    "were",
    "who",
    "will",
    "with",
    "would",
    "you",
}


@dataclass(frozen=True)
class TextCorpus:
    sentences: tuple[str, ...]
    words: tuple[str, ...]


@dataclass(frozen=True)
class Exercise:
    sentence: str
    prompt: str
    answer: str
    normalized_answer: str
    options: tuple[str, ...]


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalize_word(word: str) -> str:
    return re.sub(r"[^A-Za-z]", "", word).lower()


def has_too_many_numbers(sentence: str, max_number_ratio: float = 0.3) -> bool:
    compact_sentence = re.sub(r"\s", "", sentence)
    if not compact_sentence:
        return True

    digit_ratio = len(re.findall(r"\d", sentence)) / len(compact_sentence)
    has_isbn = bool(re.search(r"ISBN\s*[\d-]+", sentence, re.IGNORECASE))
    has_oclc = bool(re.search(r"OCLC\s*[\d-]+", sentence, re.IGNORECASE))
    has_page_range = bool(re.search(r"\b\d+\s*[-\u2013]\s*\d+\b", sentence))
    number_sequences = re.findall(r"\b\d+(?:\.\d+)?\b", sentence)

    return digit_ratio > max_number_ratio or has_isbn or has_oclc or has_page_range or len(number_sequences) > 3


def split_sentences(text: str) -> tuple[str, ...]:
    normalized_text = normalize_text(text)
    return tuple(sentence.strip() for sentence in SENTENCE_SPLIT_PATTERN.split(normalized_text) if sentence.strip())


def is_suitable_sentence(sentence: str) -> bool:
    words = WORD_PATTERN.findall(sentence)
    if len(words) <= 5 or len(sentence) > 500:
        return False

    if has_too_many_numbers(sentence):
        return False

    compact_sentence = re.sub(r"\s", "", sentence)
    alphabetic_count = len(re.findall(r"[A-Za-z]", sentence))
    return bool(compact_sentence) and alphabetic_count / len(compact_sentence) >= 0.5


def extract_sentences(text: str) -> tuple[str, ...]:
    return tuple(sentence for sentence in split_sentences(text) if is_suitable_sentence(sentence))


def extract_words(text: str) -> tuple[str, ...]:
    normalized_words = {
        normalized
        for match in WORD_PATTERN.finditer(text)
        if (normalized := normalize_word(match.group(0)))
        and MIN_ANSWER_LENGTH <= len(normalized) <= MAX_ANSWER_LENGTH
        and normalized not in COMMON_WORDS
    }
    return tuple(sorted(normalized_words))


def build_corpus(text: str) -> TextCorpus:
    return TextCorpus(sentences=extract_sentences(text), words=extract_words(text))


def create_fill_in_the_blank(
    sentence: str,
    all_words: Sequence[str],
    rng: random.Random | None = None,
) -> Exercise | None:
    random_source = rng or random.Random()
    candidates = tuple(
        sorted(
            (match for match in WORD_PATTERN.finditer(sentence) if _is_answer_candidate(match.group(0))),
            key=lambda match: _candidate_score(match.group(0)),
            reverse=True,
        )
    )

    if not candidates:
        return None

    preferred_candidates = candidates[: max(1, len(candidates) // 2)]
    chosen = random_source.choice(preferred_candidates)
    answer = chosen.group(0)
    normalized_answer = normalize_word(answer)
    prompt = f"{sentence[:chosen.start()]}{BLANK}{sentence[chosen.end():]}"
    distractors = _choose_distractors(normalized_answer, all_words, random_source)

    if len(distractors) < OPTION_COUNT - 1:
        return None

    options = [answer, *distractors]
    random_source.shuffle(options)

    return Exercise(
        sentence=sentence,
        prompt=prompt,
        answer=answer,
        normalized_answer=normalized_answer,
        options=tuple(options),
    )


def _is_answer_candidate(word: str) -> bool:
    normalized = normalize_word(word)
    return MIN_ANSWER_LENGTH <= len(normalized) <= MAX_ANSWER_LENGTH and normalized not in COMMON_WORDS


def _candidate_score(word: str) -> int:
    normalized = normalize_word(word)
    length_score = max(0, 10 - abs(len(normalized) - 8))
    case_score = 1 if not word.isupper() else 0
    shape_score = 1 if "'" not in word and "-" not in word else 0
    return length_score + case_score + shape_score


def _choose_distractors(answer: str, all_words: Sequence[str], rng: random.Random) -> tuple[str, ...]:
    unique_words = tuple(
        dict.fromkeys(
            word
            for word in all_words
            if word != answer and MIN_ANSWER_LENGTH <= len(word) <= MAX_ANSWER_LENGTH and word not in COMMON_WORDS
        )
    )
    close_words = tuple(word for word in unique_words if abs(len(word) - len(answer)) <= 1)
    similar_words = tuple(word for word in unique_words if abs(len(word) - len(answer)) <= 2)
    source_words = close_words if len(close_words) >= OPTION_COUNT - 1 else similar_words
    source_words = source_words if len(source_words) >= OPTION_COUNT - 1 else unique_words

    if len(source_words) < OPTION_COUNT - 1:
        return tuple(source_words)

    return tuple(rng.sample(source_words, OPTION_COUNT - 1))

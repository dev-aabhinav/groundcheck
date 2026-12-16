import pytest

from groundcheck.text import has_words, split_sentences, word_tokens


def sentences(text: str) -> list[str]:
    return [span.slice(text) for span in split_sentences(text)]


def test_splits_on_terminal_punctuation() -> None:
    assert sentences("Glue is not food. Is it safe? No!  Never.") == [
        "Glue is not food.",
        "Is it safe?",
        "No!",
        "Never.",
    ]


@pytest.mark.parametrize(
    "text",
    [
        "Dr. Smith wrote it.",
        "The U.S. Army replied.",
        "J. K. Rowling wrote it.",
        "Apples, pears, etc. are fruit.",
    ],
)
def test_abbreviations_and_initials_do_not_split(text: str) -> None:
    assert sentences(text) == [text]


def test_newlines_always_split_and_spans_are_trimmed() -> None:
    text = "Steps:\n1. Sand the wall\n  2. Paint it  \n"
    assert sentences(text) == ["Steps:", "1. Sand the wall", "2. Paint it"]


def test_closing_quote_stays_with_its_sentence() -> None:
    assert sentences('He said "stop." Then he left.') == ['He said "stop."', "Then he left."]


def test_number_with_decimal_point_is_not_split() -> None:
    assert sentences("It costs 2.5 dollars. Cheap.") == ["It costs 2.5 dollars.", "Cheap."]


def test_empty_and_whitespace_only_text() -> None:
    assert split_sentences("") == []
    assert split_sentences("   \n\n ") == []


def test_spans_point_into_the_original_text() -> None:
    text = "  First one.   Second one."
    spans = split_sentences(text)
    assert [(s.start, s.end) for s in spans] == [(2, 12), (15, 26)]


def test_word_tokens_lowercase_and_split_punctuation() -> None:
    assert word_tokens("The U.S. in 2010!") == ["the", "u", "s", "in", "2010"]


def test_has_words_separates_text_from_punctuation() -> None:
    assert has_words("He was 71.")
    assert has_words('"WiFi": "free",')
    assert not has_words("{")
    assert not has_words("},")
    assert not has_words("| 3 | 4 |")
    assert not has_words("Ok.")  # one word is not enough

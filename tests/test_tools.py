import pytest

from research_task import calculator, search_docs


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2340 * 0.175", "409.5"),
        ("1.84 * 24 * 30", "1324.8"),
        ("2,340 / 4", "585"),
        ("-2**2", "-4"),
        ("(1 + 2) * 3", "9"),
        ("7 % -3", "-2"),
    ],
)
def test_calculator_arithmetic(expression, expected):
    assert calculator(expression) == expected


@pytest.mark.parametrize(
    ("expression", "error"),
    [
        ("__import__('os').system('true')", "error: unsupported syntax: Call"),
        ("open('/etc/passwd')", "error: unsupported syntax: Call"),
        ("9**9**9", "error: exponent too large"),
        ("1 / 0", "error: division by zero"),
        ("1 +", "error: invalid syntax"),
        ("1" * 201, "error: expression too long"),
    ],
)
def test_calculator_refuses_anything_but_arithmetic(expression, error):
    assert calculator(expression).startswith(error)


def test_search_ranks_title_match_first():
    result = search_docs("log retention")
    assert result.splitlines()[0] == "source: log-retention.md"


def test_search_excerpt_contains_the_fact():
    result = search_docs("ingestion retry failed batch dead-letter queue")
    assert "retried 5 times" in result
    assert "source: api-rate-limits.md" not in result


def test_search_without_matches_says_so():
    assert search_docs("billing on-call rotation") == "No matching notes."


def test_search_returns_at_most_two_notes():
    assert search_docs("retention days storage metrics logs").count("source: ") <= 2

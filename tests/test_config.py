from collections.abc import Iterator

import pytest
from pydantic import ValidationError

from groundcheck.config import Settings, get_settings


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> Iterator[None]:
    # Run every test from an empty directory so a developer's real .env file
    # cannot change the results, and clear the cached Settings before and after.
    monkeypatch.chdir(tmp_path)  # type: ignore[arg-type]
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_defaults_are_safe() -> None:
    settings = Settings()
    assert settings.demo_mode is True
    assert settings.llm_api_key is None
    assert settings.llm_enabled is False


def test_reads_prefixed_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROUNDCHECK_DEMO_MODE", "false")
    monkeypatch.setenv("GROUNDCHECK_LLM_API_KEY", "test-key")
    monkeypatch.setenv("GROUNDCHECK_DAILY_BUDGET_USD", "2.5")
    settings = Settings()
    assert settings.demo_mode is False
    assert settings.daily_budget_usd == 2.5
    assert settings.llm_enabled is True


def test_api_key_is_hidden_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROUNDCHECK_LLM_API_KEY", "super-secret")
    assert "super-secret" not in repr(Settings())


def test_demo_mode_disables_llm_even_with_a_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROUNDCHECK_LLM_API_KEY", "test-key")
    assert Settings().llm_enabled is False  # demo_mode defaults to True


def test_rejects_non_positive_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROUNDCHECK_DAILY_BUDGET_USD", "0")
    with pytest.raises(ValidationError):
        Settings()


def test_get_settings_is_cached() -> None:
    assert get_settings() is get_settings()

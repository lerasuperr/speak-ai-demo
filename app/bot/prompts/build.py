from importlib import import_module
from functools import lru_cache
from typing import Iterable, Sequence, Mapping

from .base import BASE_PROMPT
from .levels_for_topics import LEVELS, Difficulty

SECTION_SEPARATOR = "\n\n"
DEFAULT_SUBTOPIC_ORDER: Sequence[str] = ("scenario", "context", "start", "key_topics")


@lru_cache(maxsize=None)
def _load_topic_module(item_key: str):
    """Импортирует модуль темы и кэширует его (ускоряет повторные вызовы)."""
    return import_module(f".topics.{item_key}", package=__package__)


def _subtopics_map(item_key: str) -> Mapping[str, str]:
    """Возвращает словарь SUBTOPICS выбранной темы."""
    tm = _load_topic_module(item_key)
    try:
        return tm.SUBTOPICS  # type: ignore[attr-defined]
    except AttributeError as e:
        raise AttributeError(f"Topic '{item_key}' has no SUBTOPICS") from e


def get_subtopic(item_key: str, key: str) -> str:
    subs = _subtopics_map(item_key)
    try:
        return subs[key]
    except KeyError as e:
        raise KeyError(f"Unknown subtopic '{key}' for topic '{item_key}'") from e


async def get_start(item_key: str) -> str:
    return get_subtopic(item_key, "start")


def get_topic_parts(item_key: str,
                    *,
                    include: Iterable[str] | None = None,
                    exclude: Iterable[str] | None = None,
                    order: Sequence[str] = DEFAULT_SUBTOPIC_ORDER,) -> list[str]:
    subs = _subtopics_map(item_key)
    inc = set(include) if include is not None else set(order)
    exc = set(exclude) if exclude is not None else set()
    keys = [k for k in order if k in inc and k not in exc]
    missing = [k for k in keys if k not in subs]
    if missing:
        raise KeyError(f"Missing subtopics in '{item_key}': {missing}")
    return [subs[k] for k in keys]

async def build_prompt(item_key: str,
                       difficulty: Difficulty,
                       *,
                       include: Iterable[str] | None = None,
                       exclude: Iterable[str] | None = ("start",),
                       order: Sequence[str] = DEFAULT_SUBTOPIC_ORDER,
                       separator: str = SECTION_SEPARATOR,) -> str:
    topic_parts = get_topic_parts(item_key, include=include, exclude=exclude, order=order)
    parts = [BASE_PROMPT, LEVELS[difficulty], separator.join(topic_parts)]

    return separator.join(parts)



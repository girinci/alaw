"""Load and render prompt templates from the prompts/ folder.

Templates use string.Template ($placeholder) syntax so that literal JSON
braces inside prompts never clash with the templating engine.
"""

from functools import lru_cache
from pathlib import Path
from string import Template

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


@lru_cache
def _load_template(name: str) -> Template:
    path = PROMPTS_DIR / f"{name}.txt"
    return Template(path.read_text(encoding="utf-8"))


def render_prompt(name: str, **values: str) -> str:
    return _load_template(name).substitute(**values)


def load_prompt(name: str) -> str:
    """Load a prompt file that has no placeholders (e.g. system prompts)."""
    return _load_template(name).template

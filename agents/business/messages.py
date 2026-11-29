"""Renders plain-text customer messages from structured business terms."""
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

_TEMPLATES = Environment(
    loader=FileSystemLoader(Path(__file__).with_name("templates")),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)
_PERSONALIZATION = {
    "data_quality": "Nous avons bien pris en compte vos questions sur la qualité des données.",
    "planning": "Merci pour les précisions apportées sur votre calendrier.",
    "scope": "Merci d’avoir décrit le périmètre de votre demande.",
}


def render_message(template: str, *, personalization: str | None = None, **context) -> str:
    return _TEMPLATES.get_template(f"{template}.j2").render(
        personalization=_PERSONALIZATION.get(personalization), **context
    )

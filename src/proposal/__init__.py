"""КП proposal package: KpDocument + plain-text render (S2a_v2); HTML Jinja — S2b."""

from proposal.kp_schema import KpDocument
from proposal.kp_text import render_kp_text

__all__ = [
    "KpDocument",
    "render_kp_text",
]

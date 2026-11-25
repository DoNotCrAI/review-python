"""HTML e-mail templates."""
from __future__ import annotations

from jinja2 import Template

NEW_MESSAGE_HTML = Template(
    """<!doctype html>
<html>
  <body style="font-family: Arial, sans-serif; color: #1f2937">
    <p>Hello {{ recipient_name }},</p>
    <p>There is a new message about claim <strong>{{ claim_number }}</strong> from {{ author_name }}:</p>
    <blockquote style="border-left: 3px solid #9ca3af; padding-left: 12px">{{ body }}</blockquote>
    <p><a href="{{ portal_url }}/claims/{{ claim_id }}/messages">Reply in the portal</a></p>
    <p style="font-size: 12px; color: #6b7280">Please do not reply to this e-mail.</p>
  </body>
</html>
"""
)


def render_new_message(**context: object) -> str:
    return NEW_MESSAGE_HTML.render(**context)

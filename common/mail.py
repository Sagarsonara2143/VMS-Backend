"""Single-recipient transactional email with matching text and HTML alternatives."""

import logging

from django.core.mail import send_mail
from django.template import TemplateDoesNotExist, TemplateSyntaxError
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def send_notification(
    *, recipient: str, subject: str, heading: str, introduction: str, guidance: str,
    code: str = "", link: str = "", action: str = "",
) -> bool:
    """Render trusted message copy and report failure without logging message contents."""
    context = {
        "subject": subject, "heading": heading, "introduction": introduction,
        "guidance": guidance, "code": code, "link": link, "action": action,
    }
    try:
        text = render_to_string("email/notification.txt", context).strip()
        html = render_to_string("email/notification.html", context)
        if send_mail(subject, text, None, [recipient], html_message=html) == 1:
            return True
    except (OSError, ValueError, TemplateDoesNotExist, TemplateSyntaxError) as exc:
        logger.warning("Email delivery failed category=%s", type(exc).__name__)
        return False
    logger.warning("Email backend reported no delivery")
    return False

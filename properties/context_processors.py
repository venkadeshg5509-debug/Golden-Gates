from urllib.parse import quote

from django.conf import settings

from .models import PropertyType


def site_context(request):
    """Variables available on every page.

    Exposes the WhatsApp click-to-chat URL so the number itself never needs
    to be written into templates.
    """
    number = getattr(settings, 'WHATSAPP_NUMBER', '')
    default_message = getattr(
        settings, 'WHATSAPP_DEFAULT_MESSAGE',
        'Hello Golden Gates, I am interested in your property. '
        'Please share more details.',
    )
    whatsapp_url = None
    if number:
        whatsapp_url = f'https://wa.me/{number}?text={quote(default_message)}'

    return {
        'site_name': getattr(settings, 'SITE_NAME', 'Golden Gates'),
        'site_tagline': getattr(settings, 'SITE_TAGLINE', 'Real Estate & Properties'),
        'site_location': getattr(settings, 'SITE_LOCATION', 'Sirkali, Tamil Nadu'),
        'site_contact_email': getattr(settings, 'SITE_CONTACT_EMAIL', ''),
        'whatsapp_number': number,
        'whatsapp_url': whatsapp_url,
        'default_whatsapp_message': default_message,
        'all_property_types': PropertyType.choices,
    }

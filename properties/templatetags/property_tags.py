from urllib.parse import quote

from django import template
from django.conf import settings
from django.templatetags.static import static
from django.utils.text import slugify

register = template.Library()


def _placeholder_image_url():
    """URL of the safe fallback image shown when no property image exists."""
    return static('images/property-placeholder.svg')


def _supabase_public_url(name):
    """Build the direct public Supabase URL for a stored file name.

    Replicates the public-URL logic used by the Supabase storage backend so
    templates always reference the real object URL (never /media/ or local
    paths). Extensions like .jpg/.jpeg/.png are passed through as-is.
    """
    base = getattr(settings, 'SUPABASE_URL', '').rstrip('/')
    bucket = getattr(settings, 'SUPABASE_STORAGE_BUCKET', 'property-images')
    name = str(name or '').strip()
    if not base or not bucket or not name:
        return ''
    return f'{base}/storage/v1/object/public/{bucket}/{quote(name)}'


@register.filter
def slug(value):
    return slugify(value)


@register.filter
def primary_image(property_obj):
    """Return the primary image, or the first image, or None."""
    if property_obj is None:
        return None
    images = list(property_obj.images.all())
    for image in images:
        if image.is_primary:
            return image
    return images[0] if images else None


@register.filter
def image_url(image_obj):
    """Direct public Supabase URL for a PropertyImage, or the fallback image.

    Returns the real Supabase public object URL when the image record has an
    uploaded file, otherwise the safe placeholder so <img> never has an empty
    or broken src. Never falls back to /media/ or local paths.
    """
    if image_obj is None:
        return _placeholder_image_url()
    name = getattr(getattr(image_obj, 'image', None), 'name', '')
    url = _supabase_public_url(name)
    return url or _placeholder_image_url()


@register.filter
def property_image_url(property_obj):
    """Direct public Supabase URL for a property's primary (or first) image.

    Handles missing images, properties with no primary image flag, and
    multiple PropertyImage records. Always returns a usable URL.
    """
    if property_obj is None:
        return _placeholder_image_url()
    return image_url(primary_image(property_obj))


@register.filter
def card_location(property_obj):
    if property_obj is None:
        return ''
    parts = [p for p in (property_obj.location, property_obj.city, property_obj.state) if p]
    return ', '.join(parts)


@register.filter
def split_amenities(property_obj):
    if property_obj is None or not property_obj.amenities:
        return []
    return [part.strip() for part in property_obj.amenities.split(',') if part.strip()]


@register.filter
def display_area(property_obj):
    """Return (label, value) pair shown on property cards."""
    if property_obj is None:
        return ('', '')
    if property_obj.is_land:
        return ('Land area', property_obj.land_area)
    return ('Built-up area', property_obj.built_up_area)


def _indian_group(n):
    s = str(int(n))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while head:
        parts.append(head[-2:])
        head = head[:-2]
    return ','.join(parts[::-1]) + ',' + tail


@register.filter
def indian_price(value):
    """Format a Decimal/float as an Indian-style rupee amount."""
    if value is None:
        return ''
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return ''
    if abs(amount) < 0.005:
        return '₹0'
    whole = int(amount)
    if abs(amount - whole) < 0.005:
        return '₹' + _indian_group(whole)
    return '₹' + _indian_group(whole) + f'{amount - whole:.2f}'[1:]

from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from django.utils.text import slugify

from .models import Property


class StaticViewSitemap(Sitemap):
    """Top-level pages that exist independent of any database content."""

    priority = 0.8
    changefreq = 'weekly'

    def items(self):
        return ['home', 'properties', 'about', 'contact']

    def location(self, item):
        return reverse(f'properties:{item}')


class PropertySitemap(Sitemap):
    """Every published property, linking to its canonical slug URL."""

    priority = 0.9
    changefreq = 'daily'

    def items(self):
        # Only published listings belong in the index; drafts and internal
        # records must never be crawled.
        return (
            Property.objects.filter(is_published=True)
            .only('id', 'title', 'updated_at')
            .order_by('-created_at')
        )

    def lastmod(self, obj):
        return obj.updated_at

    def location(self, obj):
        slug = slugify(obj.title) or 'property'
        return reverse('properties:property_detail_slug', args=[obj.pk, slug])

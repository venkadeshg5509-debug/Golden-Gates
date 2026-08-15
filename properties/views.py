from decimal import Decimal
from urllib.parse import quote

from django.conf import settings
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import urlencode
from django.utils.text import slugify

from .forms import (
    MAX_SUBMISSION_IMAGES,
    ContactEnquiryForm,
    PropertyEnquiryForm,
    SellPropertyForm,
)
from .models import (
    LAND_PROPERTY_TYPES,
    EnquiryType,
    ListingType,
    Property,
    PropertyImage,
    PropertyStatus,
    PropertySubmission,
    PropertyType,
    SubmissionStatus,
)

PROPERTIES_PER_PAGE = 12

# Fields a property card renders. Selecting only these on the listing page
# keeps the query light (images come via the prefetch, not extra queries).
CARD_FIELDS = (
    'id', 'title', 'property_type', 'listing_type', 'status',
    'location', 'city', 'state', 'price', 'land_area', 'built_up_area',
    'bedrooms', 'bathrooms', 'facing', 'created_at',
)

# Order images by sort order and include them in one query (avoids N+1).
IMAGE_PREFETCH = Prefetch(
    'images',
    queryset=PropertyImage.objects.order_by('sort_order', 'id'),
)


def _published():
    return Property.objects.filter(is_published=True).prefetch_related(
        IMAGE_PREFETCH
    )


def _whatsapp_url(message):
    number = getattr(settings, 'WHATSAPP_NUMBER', '')
    if not number:
        return None
    return f'https://wa.me/{number}?text={quote(message)}'


def home(request):
    featured = (
        _published()
        .filter(featured=True)
        .order_by('-created_at')[:6]
    )
    if not featured:
        featured = _published().order_by('-created_at')[:6]

    recent = _published().order_by('-created_at')[:3]

    return render(request, 'home.html', {
        'featured_properties': featured,
        'recent_properties': recent,
        'property_types': PropertyType.choices,
        'listing_types': ListingType.choices,
        'why_us': [
            {
                'icon': 'shield',
                'title': 'Trusted & Verified',
                'text': 'Every listing is personally verified by our local '
                        'Sirkali team before it goes live.',
            },
            {
                'icon': 'map',
                'title': 'Local Expertise',
                'text': 'Deep knowledge of Sirkali, Mayiladuthurai and the '
                        'Nagapattinam district markets.',
            },
            {
                'icon': 'handshake',
                'title': 'Honest Guidance',
                'text': 'Clear pricing, honest advice and paperwork support '
                        'for buyers, sellers and tenants.',
            },
            {
                'icon': 'key',
                'title': 'End-to-End Service',
                'text': 'From first viewing to registration, we stay with '
                        'you through every step.',
            },
        ],
        'category_icons': {
            'land_plot': 'field',
            'residential_house': 'home',
            'apartment_flat': 'building',
            'villa': 'villa',
            'commercial_property': 'store',
            'agricultural_land': 'farm',
            'farm_land': 'farm',
            'commercial_land': 'pin',
            'other': 'star',
        },
    })


def _as_decimal(value):
    try:
        return Decimal(str(value))
    except (TypeError, ValueError, ArithmeticError):
        return None


def _build_filter_qs(request, sort=None):
    """Querystring of the current (non-paging) filters, for pagination links."""
    parts = {}
    for key in (
        'q', 'location', 'property_type', 'listing_type', 'status',
        'bedrooms', 'price_min', 'price_max', 'area_min', 'area_max',
    ):
        val = (request.GET.get(key) or '').strip()
        if val:
            parts[key] = val
    active_sort = sort or (request.GET.get('sort') or 'newest')
    if active_sort != 'newest':
        parts['sort'] = active_sort
    return urlencode(parts)


def property_list(request):
    qs = _published().only(*CARD_FIELDS)

    q = (request.GET.get('q') or '').strip()
    location = (request.GET.get('location') or '').strip()
    property_type = request.GET.get('property_type') or ''
    listing_type = request.GET.get('listing_type') or ''
    status = request.GET.get('status') or ''
    bedrooms = (request.GET.get('bedrooms') or '').strip()
    price_min = (request.GET.get('price_min') or '').strip()
    price_max = (request.GET.get('price_max') or '').strip()
    area_min = (request.GET.get('area_min') or '').strip()
    area_max = (request.GET.get('area_max') or '').strip()
    sort = request.GET.get('sort') or 'newest'

    if q:
        qs = qs.filter(
            Q(title__icontains=q)
            | Q(location__icontains=q)
            | Q(city__icontains=q)
            | Q(district__icontains=q)
            | Q(description__icontains=q)
        )
    if location:
        qs = qs.filter(
            Q(location__icontains=location)
            | Q(city__icontains=location)
            | Q(district__icontains=location)
            | Q(state__icontains=location)
        )
    if property_type:
        if property_type == 'land':
            # "land" is a shorthand for every land property type.
            qs = qs.filter(property_type__in=LAND_PROPERTY_TYPES)
        elif property_type in PropertyType.values:
            qs = qs.filter(property_type=property_type)
    if listing_type in ListingType.values:
        qs = qs.filter(listing_type=listing_type)
    if status in PropertyStatus.values:
        qs = qs.filter(status=status)

    # Bedrooms: minimum count. Land types have NULL bedrooms, so they are
    # naturally excluded when a bedroom minimum is requested.
    try:
        min_bedrooms = int(bedrooms)
        if min_bedrooms >= 1:
            qs = qs.filter(bedrooms__gte=min_bedrooms)
    except (TypeError, ValueError):
        pass

    price_min_value = _as_decimal(price_min)
    if price_min_value is not None:
        qs = qs.filter(price__gte=price_min_value)
    price_max_value = _as_decimal(price_max)
    if price_max_value is not None:
        qs = qs.filter(price__lte=price_max_value)

    # Area applies to whichever area the property has (land area for plots,
    # built-up area for buildings).
    area_min_value = _as_decimal(area_min)
    if area_min_value is not None:
        qs = qs.filter(
            Q(land_area__gte=area_min_value) | Q(built_up_area__gte=area_min_value)
        )
    area_max_value = _as_decimal(area_max)
    if area_max_value is not None:
        qs = qs.filter(
            Q(land_area__lte=area_max_value) | Q(built_up_area__lte=area_max_value)
        )

    if sort == 'price_asc':
        qs = qs.order_by('price')
    elif sort == 'price_desc':
        qs = qs.order_by('-price')
    elif sort == 'area':
        qs = qs.order_by('-land_area')
    else:
        qs = qs.order_by('-created_at')

    paginator = Paginator(qs, PROPERTIES_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))

    has_filters = any((
        q, location, property_type, listing_type, status, bedrooms,
        price_min, price_max, area_min, area_max, sort != 'newest',
    ))

    return render(request, 'properties.html', {
        'page_obj': page_obj,
        'result_count': paginator.count,
        'property_types': PropertyType.choices,
        'listing_types': ListingType.choices,
        'statuses': PropertyStatus.choices,
        'bedroom_options': [1, 2, 3, 4, 5],
        'active_q': q,
        'active_location': location,
        'active_property_type': property_type,
        'active_listing': listing_type,
        'active_status': status,
        'active_bedrooms': bedrooms,
        'active_price_min': price_min,
        'active_price_max': price_max,
        'active_area_min': area_min,
        'active_area_max': area_max,
        'active_sort': sort,
        'has_filters': has_filters,
        'filter_qs': _build_filter_qs(request, sort=sort),
    })


def property_detail(request, pk, slug=None):
    prop = get_object_or_404(
        Property.objects.prefetch_related(IMAGE_PREFETCH),
        pk=pk,
        is_published=True,
    )

    expected_slug = slugify(prop.title) or 'property'
    if slug and slug != expected_slug:
        return redirect('properties:property_detail_slug', pk=pk, slug=expected_slug)

    related = (
        _published()
        .exclude(pk=prop.pk)
        .filter(property_type=prop.property_type)
        .order_by('-created_at')[:3]
    )
    if not related:
        related = _published().exclude(pk=prop.pk).order_by('-created_at')[:3]

    message = (
        f'Hello Golden Gates, I am interested in {prop.title}. '
        'Please share more details.'
    )

    enquiry_form = PropertyEnquiryForm(
        request.POST if request.method == 'POST' else None
    )
    enquiry_sent = False
    submitted = None
    if request.method == 'POST':
        if enquiry_form.is_valid():
            enquiry = enquiry_form.save(commit=False)
            enquiry.property = prop
            enquiry.enquiry_type = EnquiryType.PROPERTY
            enquiry.save()
            submitted = enquiry
            enquiry_sent = True
            enquiry_form = PropertyEnquiryForm()

    return render(request, 'property_detail.html', {
        'property': prop,
        'related_properties': related,
        'whatsapp_url': _whatsapp_url(message),
        'whatsapp_message': message,
        'is_land': prop.property_type in LAND_PROPERTY_TYPES,
        'page_title': prop.title,
        'enquiry_form': enquiry_form,
        'enquiry_sent': enquiry_sent,
        'submitted': submitted,
    })


SERVED_AREAS = [
    'Sirkali', 'Vaitheeswaran Koil', 'Mayiladuthurai', 'Nagapattinam',
    'Tharangambadi', 'Poombuhar', 'Keelaiyur', 'Karaikal',
]


def about(request):
    return render(request, 'about.html', {
        'served_areas': SERVED_AREAS,
        'local_stats': [
            {'num': '10+', 'label': 'Years serving Sirkali'},
            {'num': '500+', 'label': 'Families & businesses helped'},
            {'num': '30+', 'label': 'Towns across Tamil Nadu'},
            {'num': '100%', 'label': 'Listings personally verified'},
        ],
        'process_steps': [
            {
                'step': '01',
                'title': 'Explore & Shortlist',
                'text': 'Browse verified listings or tell us what you need '
                        '- we hand-pick options that fit your budget.',
            },
            {
                'step': '02',
                'title': 'Visit With Us',
                'text': 'We accompany you on every site visit and answer '
                        'questions about the land, building and locality.',
            },
            {
                'step': '03',
                'title': 'Legal & Paperwork',
                'text': 'Title checks, encumbrance and documents reviewed '
                        'with you so there are no surprises later.',
            },
            {
                'step': '04',
                'title': 'Register & Handover',
                'text': 'We stay through registration and handover, and '
                        'remain a call away after the deal closes.',
            },
        ],
    })


def contact(request):
    form = ContactEnquiryForm(request.POST or None)
    sent = False
    submitted = None
    if request.method == 'POST' and form.is_valid():
        submitted = form.save()
        sent = True
        form = ContactEnquiryForm()
    return render(
        request,
        'contact.html',
        {
            'form': form,
            'sent': sent,
            'submitted': submitted,
            'served_areas': SERVED_AREAS,
        },
    )


def _save_property_submission(form):
    """Persist a validated SellPropertyForm.

    Creates the unpublished ``Property`` (status PENDING, not published),
    uploads the submitted images to Supabase as ``PropertyImage`` rows, then
    records the owner contact details on a ``PropertySubmission``. If anything
    fails mid-way the already-uploaded Supabase objects are deleted so no
    orphans are left behind.
    """
    data = form.cleaned_data
    images = data.pop('images', None) or []
    saved_image_names = []

    with transaction.atomic():
        prop = Property.objects.create(
            title=data['title'],
            property_type=data['property_type'],
            listing_type=ListingType.FOR_SALE,
            status=PropertyStatus.PENDING,
            is_published=False,
            location=(data.get('location') or '').strip(),
            price=data.get('price'),
            land_area=data.get('land_area'),
            built_up_area=data.get('built_up_area'),
            bedrooms=data.get('bedrooms'),
            bathrooms=data.get('bathrooms'),
            facing=(data.get('facing') or ''),
            description=(data.get('description') or ''),
        )

        try:
            for index, image in enumerate(images):
                record = PropertyImage.objects.create(
                    property=prop,
                    image=image,
                    is_primary=(index == 0),
                    sort_order=index,
                )
                if record.image and record.image.name:
                    saved_image_names.append(record.image.name)
        except Exception:
            for name in saved_image_names:
                try:
                    default_storage.delete(name)
                except Exception:
                    pass
            raise

        submission = PropertySubmission.objects.create(
            property=prop,
            owner_name=data['owner_name'],
            owner_mobile=data['owner_mobile'],
            owner_whatsapp=data.get('owner_whatsapp') or '',
            address=(data.get('address') or '').strip(),
            status=SubmissionStatus.PENDING,
        )

    return submission


def sell_property(request):
    form = SellPropertyForm(
        request.POST or None,
        request.FILES or None,
    )
    submitted = None
    if request.method == 'POST':
        if form.is_valid():
            try:
                submitted = _save_property_submission(form)
            except Exception:
                form.add_error(
                    None,
                    'Sorry, we could not save your submission right now. '
                    'Please try again in a few minutes.',
                )

    return render(request, 'sell_property.html', {
        'form': form,
        'submitted': submitted,
        'page_title': 'Sell Your Property',
        'max_submission_images': MAX_SUBMISSION_IMAGES,
    })


def robots_txt(request):
    """Serve robots.txt, pointing crawlers at the live sitemap URL.

    Built from the request host so the same handler works in development
    and production without storing a domain anywhere.
    """
    lines = [
        'User-agent: *',
        'Disallow: /admin/',
        '',
        'Allow: /',
        '',
        f'Sitemap: {request.build_absolute_uri("/sitemap.xml")}',
    ]
    return HttpResponse('\n'.join(lines), content_type='text/plain')

from django.contrib import admin
from django.utils.html import format_html

from .forms import EnquiryForm, PropertyForm, PropertyImageForm
from .models import Enquiry, Property, PropertyImage


class PropertyImageInline(admin.StackedInline):
    model = PropertyImage
    form = PropertyImageForm
    extra = 3
    max_num = 12
    fields = ('image', 'alt_text', 'is_primary', 'sort_order')

    class Media:
        js = ('properties/admin/multi_image_upload.js',)


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    form = PropertyForm
    list_display = (
        'primary_image_preview',
        'title',
        'property_type',
        'listing_type',
        'status',
        'price',
        'featured',
        'city',
        'created_at',
    )
    list_display_links = ('title',)
    list_editable = ('status', 'featured')
    list_filter = (
        'property_type',
        'listing_type',
        'status',
        'featured',
        'is_published',
    )
    search_fields = ('title', 'description', 'location', 'city', 'district', 'state')
    list_per_page = 25
    fieldsets = (
        (
            'Basic Information',
            {
                'fields': (
                    'title',
                    'property_type',
                    'listing_type',
                    'status',
                    'featured',
                    'is_published',
                ),
            },
        ),
        (
            'Location',
            {
                'fields': ('location', 'city', 'district', 'state'),
            },
        ),
        (
            'Property Details',
            {
                'fields': (
                    'price',
                    'land_area',
                    'built_up_area',
                    'bedrooms',
                    'bathrooms',
                    'facing',
                    'amenities',
                    'description',
                ),
            },
        ),
    )
    inlines = [PropertyImageInline]

    class Media:
        css = {'all': ('properties/admin/admin.css',)}
        js = ('properties/admin/land_fields.js',)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('images')

    @admin.display(description='Image', ordering='-created_at')
    def primary_image_preview(self, obj):
        primary = obj.primary_image
        if not primary or not primary.image:
            return '—'
        return format_html(
            '<img src="{}" alt="" '
            'style="width:80px;height:60px;object-fit:cover;'
            'border-radius:4px;display:block;">',
            primary.image.url,
        )


@admin.register(Enquiry)
class EnquiryAdmin(admin.ModelAdmin):
    form = EnquiryForm
    list_display = (
        'name',
        'phone',
        'enquiry_type',
        'status',
        'property',
        'created_at',
    )
    list_display_links = ('name',)
    list_editable = ('status',)
    list_filter = (
        'status',
        'enquiry_type',
        'created_at',
        'property',
    )
    list_select_related = ('property',)
    search_fields = ('name', 'phone', 'email', 'message', 'property__title')
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)
    list_per_page = 25
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        (
            'Contact Details',
            {'fields': ('name', 'phone', 'email', 'enquiry_type', 'status')},
        ),
        (
            'Enquiry Details',
            {'fields': ('property', 'message', 'created_at', 'updated_at')},
        ),
    )

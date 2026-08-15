from django.contrib import admin
from django.core.files.storage import default_storage
from django.utils.html import format_html

from .forms import EnquiryForm, PropertyForm, PropertyImageForm
from .models import (
    Enquiry,
    Property,
    PropertyImage,
    PropertyStatus,
    PropertySubmission,
    SubmissionStatus,
)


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


@admin.register(PropertySubmission)
class PropertySubmissionAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'owner_name',
        'owner_mobile',
        'property_type',
        'price',
        'status_badge',
        'created_at',
    )
    list_display_links = ('title',)
    list_filter = (
        'status',
        'property__property_type',
        'created_at',
    )
    search_fields = (
        'owner_name',
        'owner_mobile',
        'owner_whatsapp',
        'address',
        'property__title',
        'property__location',
    )
    list_select_related = ('property',)
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)
    list_per_page = 25
    readonly_fields = ('created_at', 'updated_at', 'images_preview')
    fieldsets = (
        (
            'Approval',
            {
                'fields': ('property', 'status', 'created_at', 'updated_at'),
            },
        ),
        (
            'Owner Contact',
            {
                'fields': ('owner_name', 'owner_mobile', 'owner_whatsapp', 'address'),
            },
        ),
        (
            'Submitted Images',
            {
                'fields': ('images_preview',),
                'description': 'Images uploaded to Supabase Storage with this '
                               'submission. They become the property gallery '
                               'once approved.',
            },
        ),
    )
    actions = ('approve_submissions', 'reject_submissions')

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related('property')
            .prefetch_related('property__images')
        )

    @admin.display(description='Property', ordering='property__title')
    def title(self, obj):
        return obj.property.title if obj.property else '—'

    @admin.display(description='Type', ordering='property__property_type')
    def property_type(self, obj):
        if not obj.property:
            return '—'
        return obj.property.get_property_type_display()

    @admin.display(description='Price', ordering='property__price')
    def price(self, obj):
        return obj.property.price if obj.property else '—'

    @admin.display(description='Status')
    def status_badge(self, obj):
        colors = {
            SubmissionStatus.PENDING: '#b45309',
            SubmissionStatus.APPROVED: '#15803d',
            SubmissionStatus.REJECTED: '#b3261e',
        }
        color = colors.get(obj.status, '#555')
        return format_html(
            '<span style="font-weight:600;color:{};">{}</span>',
            color,
            obj.get_status_display(),
        )

    @admin.display(description='Images')
    def images_preview(self, obj):
        if not obj.property:
            return '—'
        images = obj.property.images.all()
        if not images:
            return '—'
        thumbs = ''.join(
            format_html(
                '<img src="{}" alt="" style="width:72px;height:56px;'
                'object-fit:cover;border-radius:4px;margin:2px;'
                'border:1px solid #ddd;">',
                image.image.url,
            )
            for image in images
        )
        return format_html(
            '<div>{}</div><p style="margin:.4em 0 0;color:#555;">'
            '{} image(s)</p>',
            thumbs,
            images.count(),
        )

    @admin.action(description='Approve selected submissions')
    def approve_submissions(self, request, queryset):
        approved = sum(1 for sub in queryset if self._approve(sub))
        self.message_user(
            request,
            f'{approved} submission(s) approved and published.',
        )

    @admin.action(description='Reject selected submissions')
    def reject_submissions(self, request, queryset):
        rejected = sum(1 for sub in queryset if self._reject(sub))
        self.message_user(
            request,
            f'{rejected} submission(s) rejected.',
        )

    def _approve(self, submission):
        """Publish the linked property and mark the submission approved."""
        if (
            submission.status != SubmissionStatus.PENDING
            or submission.property is None
        ):
            return False
        prop = submission.property
        prop.is_published = True
        prop.status = PropertyStatus.AVAILABLE
        prop.save(update_fields=['is_published', 'status', 'updated_at'])
        submission.status = SubmissionStatus.APPROVED
        submission.save(update_fields=['status', 'updated_at'])
        return True

    def _reject(self, submission):
        """Reject the submission and remove the unpublished property.

        The submission record is kept (for the audit trail); the linked
        pending property and its Supabase objects are deleted.
        """
        if submission.status != SubmissionStatus.PENDING:
            return False
        prop = submission.property
        submission.property = None
        submission.status = SubmissionStatus.REJECTED
        submission.save(update_fields=['property', 'status', 'updated_at'])
        if prop is not None:
            for image in prop.images.all():
                if image.image and image.image.name:
                    try:
                        default_storage.delete(image.image.name)
                    except Exception:
                        pass
            prop.delete()
        return True

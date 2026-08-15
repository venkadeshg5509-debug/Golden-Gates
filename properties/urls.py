from django.urls import path

from . import views

app_name = 'properties'

urlpatterns = [
    path('', views.home, name='home'),
    path('properties/', views.property_list, name='properties'),
    path('properties/<int:pk>/', views.property_detail, name='property_detail'),
    path(
        'properties/<int:pk>/<slug:slug>/',
        views.property_detail,
        name='property_detail_slug',
    ),
    path('about/', views.about, name='about'),
    path('contact/', views.contact, name='contact'),
    path('sell-property/', views.sell_property, name='sell_property'),
]

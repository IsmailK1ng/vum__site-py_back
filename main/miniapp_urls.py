from django.urls import path

from . import views_miniapp as views

urlpatterns = [
    path('bootstrap/', views.bootstrap, name='miniapp_bootstrap'),
    path('products/<int:product_id>/', views.product, name='miniapp_product'),
    path('news/', views.news_list, name='miniapp_news'),
    path('news/<int:news_id>/', views.news_item, name='miniapp_news_item'),
    path('img/', views.image, name='miniapp_image'),

    path('lead/', views.lead, name='miniapp_lead'),
    path('leasing/', views.leasing, name='miniapp_leasing'),
    path('test-drive/', views.test_drive, name='miniapp_test_drive'),
    path('test-drive/cancel/', views.test_drive_cancel, name='miniapp_test_drive_cancel'),
    path('partner/', views.partner, name='miniapp_partner'),
    path('profile/', views.profile, name='miniapp_profile'),
    path('language/', views.language, name='miniapp_language'),
    path('wishlist/', views.wishlist, name='miniapp_wishlist'),
]

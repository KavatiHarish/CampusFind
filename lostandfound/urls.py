from django.urls import path
from . import views
urlpatterns=[
    path('',views.registration,name='register'),
    path('login/',views.login,name='login'),

    path('home/',views.Home,name='home'),
    path('browse/',views.Browse,name='browse'),
    path('dashboard/',views.Dashboard,name='dashboard'),
    path('report/',views.Report,name='report'),
    path('logout/', views.logout_view, name='logout'),
    path(
    'claim/<int:match_id>/',
    views.create_claim,
    name='create_claim'
),

path(
    'accept-claim/<int:claim_id>/',
    views.accept_claim,
    name='accept_claim'
),

path(
    'reject-claim/<int:claim_id>/',
    views.reject_claim,
    name='reject_claim'
),

path(
    'confirm-handover/<int:claim_id>/',
    views.confirm_handover,
    name='confirm_handover'
),
path(
    'delete-item/<int:item_id>/',
    views.delete_item,
    name='delete_item'
),

path(
    'update-handover-location/<int:claim_id>/',
    views.update_handover_location,
    name='update_handover_location'
),
]

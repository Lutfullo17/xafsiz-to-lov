from django.urls import path
from .views import CardListView, CardDetailView

urlpatterns = [
    path('', CardListView.as_view(), name='card-list'),
    path('<uuid:id>/', CardDetailView.as_view(), name='card-detail'),
]

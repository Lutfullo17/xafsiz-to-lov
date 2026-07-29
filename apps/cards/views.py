from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema
from .models import Card
from .serializers import CardSerializer, CardDetailSerializer


@extend_schema(
    summary="List user's cards",
    responses={200: CardSerializer(many=True)}
)
class CardListView(generics.ListAPIView):
    serializer_class = CardSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return Card.objects.filter(user=self.request.user)


@extend_schema(
    summary="Get card details",
    responses={200: CardDetailSerializer}
)
class CardDetailView(generics.RetrieveAPIView):
    serializer_class = CardDetailSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'id'
    
    def get_queryset(self):
        return Card.objects.filter(user=self.request.user)

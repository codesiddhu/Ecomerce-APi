from django.shortcuts import render

# Create your views here.
from django.db import transaction  # Add this import
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from products.models import Product  # Add this import for cancel order
from .models import Order
from .serializers import OrderListSerializer, OrderDetailSerializer, OrderCreateSerializer
from .services import OrderService

class OrderListView(generics.ListAPIView):
    serializer_class = OrderListSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Order.objects.filter(user=self.request.user)

class OrderDetailView(generics.RetrieveAPIView):
    serializer_class = OrderDetailSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        return Order.objects.filter(user=self.request.user)
    
    def get_object(self):
        return get_object_or_404(Order, order_number=self.kwargs['order_number'])

class CreateOrderView(generics.CreateAPIView):
    serializer_class = OrderCreateSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        try:
            order = OrderService.create_order_from_cart(
                request.user, 
                serializer.validated_data
            )
            return Response(
                OrderDetailSerializer(order).data,
                status=status.HTTP_201_CREATED
            )
        except ValueError as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

class CancelOrderView(generics.UpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request, order_number):
        order = get_object_or_404(Order, order_number=order_number, user=request.user)
        
        if order.status in [Order.OrderStatus.SHIPPED, Order.OrderStatus.DELIVERED]:
            return Response(
                {"error": "Cannot cancel shipped or delivered order"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if order.status == Order.OrderStatus.CANCELLED:
            return Response(
                {"error": "Order already cancelled"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Restore stock when cancelling
        with transaction.atomic():
            order.status = Order.OrderStatus.CANCELLED
            order.save()
            
            # Restore product stocks
            for item in order.items.all():
                product = Product.objects.select_for_update().get(id=item.product.id)
                product.stock += item.quantity
                product.save()
        
        return Response({"message": "Order cancelled successfully"})
from rest_framework import serializers
from django.core.exceptions import ValidationError
from .models import Cart, CartItem
from products.serializers import ProductListSerializer

class CartItemSerializer(serializers.ModelSerializer):
    product = ProductListSerializer(read_only=True)
    product_id = serializers.IntegerField(write_only=True)
    variant_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    unit_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    
    class Meta:
        model = CartItem
        fields = ['id', 'product', 'product_id', 'variant_id', 'quantity', 
                 'unit_price', 'total_price', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def validate(self, data):
        request = self.context.get('request')
        cart = request.user.cart
        
        product_id = data.get('product_id')
        variant_id = data.get('variant_id')
        quantity = data.get('quantity', 1)
        
        try:
            from products.models import Product, ProductVariant
            product = Product.objects.get(id=product_id, is_active=True)
        except Product.DoesNotExist:
            raise serializers.ValidationError("Product not found")
        
        # Check if item already exists in cart
        existing_item = CartItem.objects.filter(
            cart=cart,
            product_id=product_id,
            variant_id=variant_id
        ).first()
        
        if existing_item:
            total_quantity = existing_item.quantity + quantity
        else:
            total_quantity = quantity
        
        # Validate stock
        if variant_id:
            try:
                variant = ProductVariant.objects.get(id=variant_id, product=product)
                if total_quantity > variant.stock:
                    raise serializers.ValidationError(
                        f"Only {variant.stock} items available"
                    )
            except ProductVariant.DoesNotExist:
                raise serializers.ValidationError("Variant not found")
        else:
            if total_quantity > product.stock:
                raise serializers.ValidationError(
                    f"Only {product.stock} items available"
                )
        
        data['product'] = product
        if variant_id:
            data['variant'] = variant
        
        return data
    
    def create(self, validated_data):
        validated_data.pop('product_id')
        validated_data.pop('variant_id', None)
        return super().create(validated_data)

class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_items = serializers.IntegerField(read_only=True)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    
    class Meta:
        model = Cart
        fields = ['id', 'items', 'total_items', 'subtotal', 'total', 
                 'created_at', 'updated_at']
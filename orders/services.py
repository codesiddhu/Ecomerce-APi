from django.db import transaction
from django.utils import timezone
from cart.models import Cart
from products.models import Product, ProductVariant
from .models import Order, OrderItem

class OrderService:
    @staticmethod
    def create_order_from_cart(user, order_data):
        """
        Create an order from user's cart with atomic transaction
        """
        with transaction.atomic():
            # Get user's cart
            try:
                cart = Cart.objects.get(user=user)
            except Cart.DoesNotExist:
                raise ValueError("Cart is empty")
            
            if not cart.items.exists():
                raise ValueError("Cart is empty")
            
            # Verify stock and prepare order items
            order_items_data = []
            subtotal = 0
            
            for cart_item in cart.items.all():
                product = cart_item.product
                variant = cart_item.variant
                quantity = cart_item.quantity
                
                # Lock the product row to prevent race conditions
                product = Product.objects.select_for_update().get(id=product.id)
                
                # Check stock
                if variant:
                    variant = ProductVariant.objects.select_for_update().get(id=variant.id)
                    if variant.stock < quantity:
                        raise ValueError(f"Insufficient stock for {product.name} - {variant.value}")
                    variant.stock -= quantity
                    variant.save()
                    price = product.price + variant.price_adjustment
                    variant_name = f"{variant.name}: {variant.value}"
                else:
                    if product.stock < quantity:
                        raise ValueError(f"Insufficient stock for {product.name}")
                    product.stock -= quantity
                    product.save()
                    price = product.price
                    variant_name = ""
                
                item_total = price * quantity
                subtotal += item_total
                
                order_items_data.append({
                    'product': product,
                    'product_name': product.name,
                    'product_sku': product.sku,
                    'variant_name': variant_name,
                    'quantity': quantity,
                    'price': price,
                    'total': item_total
                })
            
            # Calculate totals
            shipping_cost = 0  # Add shipping logic based on user location/weight
            tax = subtotal * 0.10  # 10% tax example
            total = subtotal + shipping_cost + tax
            
            # Create order
            order = Order.objects.create(
                user=user,
                status=Order.OrderStatus.PENDING,
                shipping_address=order_data['shipping_address'],
                shipping_city=order_data['shipping_city'],
                shipping_country=order_data['shipping_country'],
                shipping_postal_code=order_data['shipping_postal_code'],
                payment_method=order_data['payment_method'],
                subtotal=subtotal,
                shipping_cost=shipping_cost,
                tax=tax,
                total=total,
                notes=order_data.get('notes', '')
            )
            
            # Create order items
            for item_data in order_items_data:
                OrderItem.objects.create(order=order, **item_data)
            
            # Clear the cart
            cart.items.all().delete()
            
            return order
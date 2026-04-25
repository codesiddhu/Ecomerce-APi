from django.db import models

# Create your models here.

from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError  # Add this import

class Cart(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='cart')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'cart'
    
    def __str__(self):
        return f"Cart for {self.user.email}"
    
    @property
    def total_items(self):
        return self.items.count()
    
    @property
    def subtotal(self):
        return sum(item.total_price for item in self.items.all())
    
    @property
    def total(self):
        return self.subtotal  # Add tax/shipping logic later

class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey('products.Product', on_delete=models.CASCADE)
    variant = models.ForeignKey('products.ProductVariant', on_delete=models.CASCADE,
                                null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'cart_item'
        unique_together = ['cart', 'product', 'variant']
    
    def __str__(self):
        return f"{self.quantity} x {self.product.name}"
    
    @property
    def unit_price(self):
        if self.variant:
            return self.product.price + self.variant.price_adjustment
        return self.product.price
    
    @property
    def total_price(self):
        return self.unit_price * self.quantity
    
    def clean(self):
        """Validate stock availability"""
        if self.variant:
            if self.quantity > self.variant.stock:
                raise ValidationError(f"Only {self.variant.stock} items available")
        else:
            if self.quantity > self.product.stock:
                raise ValidationError(f"Only {self.product.stock} items available")
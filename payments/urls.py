from django.urls import path
from . import views

urlpatterns = [
    path('create-payment-intent/<str:order_number>/', 
         views.CreatePaymentIntentView.as_view(), name='create-payment-intent'),
    path('stripe-webhook/', 
         views.StripeWebhookView.as_view(), name='stripe-webhook'),
]
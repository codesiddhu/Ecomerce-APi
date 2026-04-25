import stripe
from django.conf import settings
from rest_framework import status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.db import transaction
from orders.models import Order
from .models import Payment
from .serializers import PaymentIntentSerializer

# Configure Stripe
stripe.api_key = settings.STRIPE_SECRET_KEY

class CreatePaymentIntentView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request, order_number):
        order = get_object_or_404(Order, order_number=order_number, user=request.user)
        
        if order.payment_status:
            return Response(
                {"error": "Payment already completed"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            # Create Stripe Payment Intent
            intent = stripe.PaymentIntent.create(
                amount=int(order.total * 100),  # Convert to cents
                currency='usd',
                metadata={
                    'order_id': order.id,
                    'order_number': order.order_number,
                    'user_id': order.user.id
                }
            )
            
            # Create payment record
            payment = Payment.objects.create(
                order=order,
                user=request.user,
                stripe_payment_intent_id=intent.id,
                amount=order.total,
                currency='usd',
                payment_method='card'
            )
            
            serializer = PaymentIntentSerializer({
                'client_secret': intent.client_secret,
                'payment_intent_id': intent.id
            })
            
            return Response(serializer.data, status=status.HTTP_201_CREATED)
            
        except stripe.error.StripeError as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": f"An unexpected error occurred: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class StripeWebhookView(APIView):
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        payload = request.body
        sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
        webhook_secret = getattr(settings, 'STRIPE_WEBHOOK_SECRET', '')
        
        if not webhook_secret:
            return Response({"error": "Webhook secret not configured"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, webhook_secret
            )
        except ValueError:
            return Response({"error": "Invalid payload"}, status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.SignatureVerificationError:
            return Response({"error": "Invalid signature"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Handle the event
        if event['type'] == 'payment_intent.succeeded':
            payment_intent = event['data']['object']
            self.handle_payment_success(payment_intent)
        elif event['type'] == 'payment_intent.payment_failed':
            payment_intent = event['data']['object']
            self.handle_payment_failure(payment_intent)
        
        return Response(status=status.HTTP_200_OK)
    
    def handle_payment_success(self, payment_intent):
        payment_intent_id = payment_intent['id']
        
        try:
            payment = Payment.objects.get(stripe_payment_intent_id=payment_intent_id)
            
            with transaction.atomic():
                payment.status = Payment.PaymentStatus.SUCCESS
                payment.save()
                
                # Update order payment status
                order = payment.order
                order.payment_status = True
                order.payment_id = payment_intent_id
                order.status = Order.OrderStatus.PROCESSING
                order.save()
                
        except Payment.DoesNotExist:
            # Log this error in production
            print(f"Payment not found for intent: {payment_intent_id}")
        except Exception as e:
            # Log the error
            print(f"Error handling payment success: {str(e)}")
    
    def handle_payment_failure(self, payment_intent):
        payment_intent_id = payment_intent['id']
        failure_message = payment_intent.get('last_payment_error', {}).get('message', '')
        
        try:
            payment = Payment.objects.get(stripe_payment_intent_id=payment_intent_id)
            payment.status = Payment.PaymentStatus.FAILED
            payment.failure_message = failure_message
            payment.save()
        except Payment.DoesNotExist:
            print(f"Payment not found for intent: {payment_intent_id}")
        except Exception as e:
            print(f"Error handling payment failure: {str(e)}")
from rest_framework import serializers

class PaymentIntentSerializer(serializers.Serializer):
    client_secret = serializers.CharField()
    payment_intent_id = serializers.CharField()

class PaymentConfirmationSerializer(serializers.Serializer):
    payment_intent_id = serializers.CharField()
    order_id = serializers.IntegerField()
import random

from django.core.cache import cache
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User
from .serializers import UserSerializer


def get_tokens(user):
    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.role
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


class RequestOTPView(APIView):
    permission_classes = []

    def post(self, request):
        phone = request.data.get("phone", "").strip()
        if not phone or len(phone) < 10:
            return Response({"error": "Valid phone required"}, status=400)
        otp = str(random.randint(100000, 999999))
        cache.set(f"otp:{phone}", otp, timeout=300)
        print(f"[DEV] OTP for {phone}: {otp}")
        return Response({"message": "OTP sent"})


class VerifyOTPView(APIView):
    permission_classes = []

    def post(self, request):
        phone = request.data.get("phone", "").strip()
        otp = request.data.get("otp", "").strip()
        role = request.data.get("role", "customer")
        full_name = request.data.get("full_name", "")

        cached = cache.get(f"otp:{phone}")
        if not cached or cached != otp:
            return Response({"error": "Invalid or expired OTP"}, status=400)

        cache.delete(f"otp:{phone}")

        user, created = User.objects.get_or_create(
            phone=phone,
            defaults={"role": role, "full_name": full_name},
        )

        needs_merchant_setup = created and role == "merchant"

        return Response(
            {
                **get_tokens(user),
                "user": UserSerializer(user).data,
                "needs_merchant_setup": needs_merchant_setup,
            }
        )

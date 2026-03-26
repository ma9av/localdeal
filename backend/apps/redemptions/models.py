import uuid

from django.db import models

from apps.accounts.models import User
from apps.coupons.models import Coupon


class ClaimedCoupon(models.Model):
    STATUS_CHOICES = [
        ("claimed", "Claimed"),
        ("redeemed", "Redeemed"),
        ("expired", "Expired"),
    ]
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="claimed_coupons")
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name="claims")
    qr_token = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True, editable=False)
    status = models.CharField(choices=STATUS_CHOICES, default="claimed", max_length=10)
    claimed_at = models.DateTimeField(auto_now_add=True)
    redeemed_at = models.DateTimeField(null=True, blank=True)
    redeemed_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="redemptions_made",
    )

    class Meta:
        unique_together = ("customer", "coupon")

    def __str__(self):
        return f"{self.customer_id}:{self.coupon_id}"

from django.db import models

from apps.accounts.models import MerchantProfile


class Coupon(models.Model):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("active", "Active"),
        ("paused", "Paused"),
        ("expired", "Expired"),
    ]
    DISCOUNT_CHOICES = [("percent", "Percent"), ("flat", "Flat Amount")]

    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name="coupons")
    title = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    discount_type = models.CharField(choices=DISCOUNT_CHOICES, max_length=10)
    discount_value = models.DecimalField(max_digits=6, decimal_places=2)
    min_order_value = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total_stock = models.PositiveIntegerField()
    claimed_count = models.PositiveIntegerField(default=0)
    redeemed_count = models.PositiveIntegerField(default=0)
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    status = models.CharField(choices=STATUS_CHOICES, default="draft", max_length=10)
    terms = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def is_available(self):
        from django.utils import timezone

        now = timezone.now()
        return (
            self.status == "active"
            and self.claimed_count < self.total_stock
            and self.valid_from <= now <= self.valid_until
        )

    @property
    def discount_label(self):
        if self.discount_type == "percent":
            return f"{int(self.discount_value)}% OFF"
        return f"\u20b9{int(self.discount_value)} OFF"

    def __str__(self):
        return self.title

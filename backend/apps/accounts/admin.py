from django.contrib import admin

from .models import MerchantProfile, User


admin.site.register(User)
admin.site.register(MerchantProfile)

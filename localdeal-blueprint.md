 # LocalDeal — Single App Blueprint
### For Cursor + Sonnet 4.6 · Django 5 + React Native (Expo)

---

## 0. Overview

One React Native app. One Django API. Role is set at signup.
- **Customer view** — Browse deals, claim coupons, show QR at store
- **Merchant view** — Create coupons, scan customer QR, see stats
- Role switch is permanent. No admin approval needed for v1.

**Design language:** Monochrome base · `#FF5733` accent · DM Sans font · lots of whitespace

---

## 1. Monorepo Structure

```
localdeal/
├── backend/
│   ├── localdeal/
│   │   ├── settings/
│   │   │   ├── base.py
│   │   │   ├── dev.py
│   │   │   └── prod.py
│   │   ├── urls.py
│   │   └── wsgi.py
│   ├── apps/
│   │   ├── accounts/          # User model, OTP auth, merchant profile
│   │   ├── coupons/           # Coupon CRUD + publish
│   │   └── redemptions/       # Claim, QR token, scan
│   ├── core/                  # Shared permissions, base models, utils
│   ├── requirements.txt
│   └── manage.py
│
└── mobile/                    # Single Expo app (both roles)
    ├── app/
    │   ├── (auth)/
    │   │   ├── welcome.tsx        # Splash / landing
    │   │   ├── phone.tsx          # Enter phone number
    │   │   ├── otp.tsx            # OTP verification
    │   │   └── role-select.tsx    # "I'm a Customer" / "I'm a Merchant"
    │   │
    │   ├── (customer)/            # Customer tab group
    │   │   ├── _layout.tsx        # Bottom tabs: Discover | My Coupons | Profile
    │   │   ├── discover.tsx
    │   │   ├── my-coupons.tsx
    │   │   └── profile.tsx
    │   │
    │   ├── (merchant)/            # Merchant tab group
    │   │   ├── _layout.tsx        # Bottom tabs: Dashboard | Coupons | Scan
    │   │   ├── dashboard.tsx
    │   │   ├── coupons.tsx
    │   │   └── scan.tsx
    │   │
    │   ├── coupon/[id].tsx        # Coupon detail (customer)
    │   ├── qr/[claimId].tsx       # Full-screen QR display (customer)
    │   ├── coupon-form.tsx        # Create/edit coupon (merchant)
    │   └── _layout.tsx            # Root layout with auth guard
    │
    ├── components/
    │   ├── ui/
    │   │   ├── Button.tsx
    │   │   ├── Input.tsx
    │   │   ├── Badge.tsx
    │   │   └── Card.tsx
    │   ├── CouponCard.tsx
    │   ├── StatCard.tsx
    │   ├── OTPInput.tsx
    │   └── ScanResult.tsx
    │
    ├── hooks/
    │   ├── useAuth.ts
    │   └── useApi.ts
    │
    ├── services/
    │   ├── api.ts             # Axios instance + JWT interceptor
    │   ├── auth.ts
    │   ├── coupons.ts
    │   └── redemptions.ts
    │
    ├── store/
    │   └── authStore.ts       # Zustand: user, role, tokens
    │
    ├── constants/
    │   └── theme.ts           # Colors, spacing, typography
    │
    └── app.json
```

---

## 2. Design System

```typescript
// mobile/constants/theme.ts

export const theme = {
  colors: {
    accent:      '#FF5733',
    black:       '#0A0A0A',
    white:       '#FFFFFF',
    gray100:     '#F5F5F5',
    gray200:     '#E8E8E8',
    gray400:     '#A0A0A0',
    gray600:     '#4A4A4A',
    success:     '#22C55E',
    error:       '#EF4444',
  },
  font: {
    // Use expo-font with DM Sans
    regular:   'DMSans_400Regular',
    medium:    'DMSans_500Medium',
    bold:      'DMSans_700Bold',
  },
  radius: {
    sm: 8,
    md: 12,
    lg: 20,
    full: 999,
  },
  spacing: {
    xs: 4, sm: 8, md: 16, lg: 24, xl: 32, xxl: 48,
  },
}

// Merchant role = '#FF5733' accent tabs
// Customer role = same accent, different tab icons
```

---

## 3. All Data Models (Backend)

```python
# ── accounts/models.py ────────────────────────────────────────────

class User(AbstractBaseUser, PermissionsMixin):
    phone      = models.CharField(max_length=15, unique=True)
    email      = models.EmailField(blank=True)
    role       = models.CharField(
                   choices=[('customer','Customer'),('merchant','Merchant')],
                   max_length=10
                 )
    full_name  = models.CharField(max_length=100, blank=True)
    is_active  = models.BooleanField(default=True)
    is_staff   = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD  = 'phone'
    REQUIRED_FIELDS = []

    objects = UserManager()  # Custom manager with create_user/create_superuser


class MerchantProfile(models.Model):
    CATEGORY_CHOICES = [
        ('restaurant', 'Restaurant'),
        ('pub',        'Pub & Bar'),
        ('cafe',       'Café'),
        ('food_parlour','Food Parlour'),
        ('event',      'Event'),
        ('other',      'Other'),
    ]
    user          = models.OneToOneField(User, on_delete=models.CASCADE, related_name='merchant')
    business_name = models.CharField(max_length=120)
    category      = models.CharField(choices=CATEGORY_CHOICES, max_length=20)
    address       = models.TextField()
    city          = models.CharField(max_length=60)
    latitude      = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude     = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    logo_url      = models.URLField(blank=True)
    is_verified   = models.BooleanField(default=True)  # Auto-approved for v1
    created_at    = models.DateTimeField(auto_now_add=True)


# ── coupons/models.py ─────────────────────────────────────────────

class Coupon(models.Model):
    STATUS_CHOICES = [
        ('draft',   'Draft'),
        ('active',  'Active'),
        ('paused',  'Paused'),
        ('expired', 'Expired'),
    ]
    DISCOUNT_CHOICES = [('percent','Percent'), ('flat','Flat Amount')]

    merchant        = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name='coupons')
    title           = models.CharField(max_length=80)          # "20% off your first visit"
    description     = models.TextField(blank=True)
    discount_type   = models.CharField(choices=DISCOUNT_CHOICES, max_length=10)
    discount_value  = models.DecimalField(max_digits=6, decimal_places=2)
    min_order_value = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total_stock     = models.PositiveIntegerField()
    claimed_count   = models.PositiveIntegerField(default=0)
    redeemed_count  = models.PositiveIntegerField(default=0)
    valid_from      = models.DateTimeField()
    valid_until     = models.DateTimeField()
    status          = models.CharField(choices=STATUS_CHOICES, default='draft', max_length=10)
    terms           = models.TextField(blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)

    @property
    def is_available(self):
        from django.utils import timezone
        now = timezone.now()
        return (
            self.status == 'active' and
            self.claimed_count < self.total_stock and
            self.valid_from <= now <= self.valid_until
        )

    @property
    def discount_label(self):
        if self.discount_type == 'percent':
            return f"{int(self.discount_value)}% OFF"
        return f"₹{int(self.discount_value)} OFF"


# ── redemptions/models.py ─────────────────────────────────────────

import uuid

class ClaimedCoupon(models.Model):
    STATUS_CHOICES = [
        ('claimed',  'Claimed'),
        ('redeemed', 'Redeemed'),
        ('expired',  'Expired'),
    ]
    customer    = models.ForeignKey(User, on_delete=models.CASCADE, related_name='claimed_coupons')
    coupon      = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name='claims')
    qr_token    = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True, editable=False)
    status      = models.CharField(choices=STATUS_CHOICES, default='claimed', max_length=10)
    claimed_at  = models.DateTimeField(auto_now_add=True)
    redeemed_at = models.DateTimeField(null=True, blank=True)
    redeemed_by = models.ForeignKey(
                    User, null=True, blank=True,
                    on_delete=models.SET_NULL,
                    related_name='redemptions_made'
                  )

    class Meta:
        unique_together = ('customer', 'coupon')  # Core fraud check #1
```

---

## 4. All API Endpoints

```
BASE: /api/v1/

── AUTH (public) ──────────────────────────────────────────────────
POST  /auth/request-otp/           body: { phone }
POST  /auth/verify-otp/            body: { phone, otp, role, full_name }
                                   → returns: { access, refresh, user }
POST  /auth/token/refresh/         body: { refresh }
GET   /auth/me/                    → current user + merchant profile if merchant

── MERCHANT SETUP ─────────────────────────────────────────────────
POST  /merchant/setup/             body: { business_name, category, address, city }
                                   → creates MerchantProfile for user
GET   /merchant/dashboard/         → { active_coupons, redeemed_today, total_redeemed }

── COUPONS (merchant) ─────────────────────────────────────────────
GET   /coupons/mine/               → merchant's own coupons
POST  /coupons/                    → create coupon (draft)
GET   /coupons/{id}/               → coupon detail
PATCH /coupons/{id}/               → edit coupon
POST  /coupons/{id}/publish/       → set status = active
POST  /coupons/{id}/pause/         → set status = paused
POST  /coupons/{id}/delete/        → soft delete (status = expired)
GET   /coupons/{id}/redemptions/   → list of who redeemed

── DISCOVERY (customer) ───────────────────────────────────────────
GET   /discover/                   → active coupons list
                                     ?city=Surat&category=restaurant&search=pizza
GET   /discover/{id}/              → public coupon detail (no auth needed)

── CLAIMS (customer) ──────────────────────────────────────────────
POST  /coupons/{id}/claim/         → claim → returns ClaimedCoupon with qr_token
GET   /my-coupons/                 → customer's claimed coupons
GET   /my-coupons/{id}/            → single claim detail + qr_token

── SCAN (merchant) ────────────────────────────────────────────────
POST  /scan/{qr_token}/            → validate + mark redeemed
                                     returns: { success, discount_label,
                                               customer_name, redeemed_at }
                                     or error: { error, already_redeemed_at }
```

---

## 5. All Backend Logic

### OTP Auth

```python
# accounts/views.py
import random
from django.core.cache import cache
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

def get_tokens(user):
    refresh = RefreshToken.for_user(user)
    refresh['role'] = user.role          # Embed role in JWT
    return {'refresh': str(refresh), 'access': str(refresh.access_token)}


class RequestOTPView(APIView):
    permission_classes = []

    def post(self, request):
        phone = request.data.get('phone', '').strip()
        if not phone or len(phone) < 10:
            return Response({'error': 'Valid phone required'}, status=400)
        otp = str(random.randint(100000, 999999))
        cache.set(f'otp:{phone}', otp, timeout=300)   # 5-minute window
        # DEV: just print. PROD: call Fast2SMS/MSG91 here.
        print(f"[DEV] OTP for {phone}: {otp}")
        return Response({'message': 'OTP sent'})


class VerifyOTPView(APIView):
    permission_classes = []

    def post(self, request):
        phone     = request.data.get('phone', '').strip()
        otp       = request.data.get('otp', '').strip()
        role      = request.data.get('role', 'customer')
        full_name = request.data.get('full_name', '')

        cached = cache.get(f'otp:{phone}')
        if not cached or cached != otp:
            return Response({'error': 'Invalid or expired OTP'}, status=400)

        cache.delete(f'otp:{phone}')

        user, created = User.objects.get_or_create(
            phone=phone,
            defaults={'role': role, 'full_name': full_name}
        )

        # New user who selected merchant → needs to complete merchant setup
        needs_merchant_setup = created and role == 'merchant'

        return Response({
            **get_tokens(user),
            'user': UserSerializer(user).data,
            'needs_merchant_setup': needs_merchant_setup,
        })
```

### Permissions

```python
# core/permissions.py
from rest_framework.permissions import BasePermission

class IsCustomer(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'customer'

class IsMerchant(BasePermission):
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and
            request.user.role == 'merchant' and
            hasattr(request.user, 'merchant')
        )
```

### Claim Coupon

```python
# redemptions/views.py
from django.db import transaction
from django.db.models import F

class ClaimCouponView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, coupon_id):
        # Already claimed?
        if ClaimedCoupon.objects.filter(customer=request.user, coupon_id=coupon_id).exists():
            # Return the existing claim so app can navigate to QR
            claim = ClaimedCoupon.objects.get(customer=request.user, coupon_id=coupon_id)
            return Response(ClaimedCouponSerializer(claim).data)

        coupon = get_object_or_404(Coupon, id=coupon_id)
        if not coupon.is_available:
            return Response({'error': 'Coupon is not available'}, status=400)

        with transaction.atomic():
            coupon = Coupon.objects.select_for_update().get(id=coupon_id)
            if coupon.claimed_count >= coupon.total_stock:
                return Response({'error': 'All coupons have been claimed'}, status=400)
            coupon.claimed_count = F('claimed_count') + 1
            coupon.save(update_fields=['claimed_count'])
            claim = ClaimedCoupon.objects.create(customer=request.user, coupon=coupon)

        return Response(ClaimedCouponSerializer(claim).data, status=201)
```

### Scan & Redeem

```python
# redemptions/views.py
class ScanQRView(APIView):
    permission_classes = [IsMerchant]

    def post(self, request, qr_token):
        try:
            claim = ClaimedCoupon.objects.select_related(
                'coupon', 'customer', 'coupon__merchant'
            ).get(qr_token=qr_token)
        except (ClaimedCoupon.DoesNotExist, ValueError):
            return Response({'error': 'QR code not recognised'}, status=404)

        # Fraud check: already used
        if claim.status == 'redeemed':
            return Response({
                'error': 'This coupon has already been redeemed',
                'redeemed_at': claim.redeemed_at,
            }, status=400)

        # Fraud check: coupon expired or paused
        if claim.coupon.status != 'active':
            return Response({'error': 'This coupon is no longer active'}, status=400)

        with transaction.atomic():
            claim.status      = 'redeemed'
            claim.redeemed_at = timezone.now()
            claim.redeemed_by = request.user
            claim.save()
            Coupon.objects.filter(id=claim.coupon_id).update(
                redeemed_count=F('redeemed_count') + 1
            )

        return Response({
            'success':       True,
            'coupon_title':  claim.coupon.title,
            'discount':      claim.coupon.discount_label,
            'customer_name': claim.customer.full_name or f"User ···{claim.customer.phone[-4:]}",
            'redeemed_at':   claim.redeemed_at,
        })
```

### Dashboard Stats

```python
# accounts/views.py
class MerchantDashboardView(APIView):
    permission_classes = [IsMerchant]

    def get(self, request):
        from django.utils import timezone
        today  = timezone.now().date()
        merchant = request.user.merchant

        active_coupons   = Coupon.objects.filter(merchant=merchant, status='active').count()
        redeemed_today   = ClaimedCoupon.objects.filter(
                             coupon__merchant=merchant,
                             status='redeemed',
                             redeemed_at__date=today
                           ).count()
        total_redeemed   = ClaimedCoupon.objects.filter(
                             coupon__merchant=merchant, status='redeemed'
                           ).count()
        recent = ClaimedCoupon.objects.filter(
                   coupon__merchant=merchant, status='redeemed'
                 ).select_related('customer','coupon').order_by('-redeemed_at')[:10]

        return Response({
            'active_coupons':  active_coupons,
            'redeemed_today':  redeemed_today,
            'total_redeemed':  total_redeemed,
            'recent_redemptions': RedemptionSummarySerializer(recent, many=True).data,
        })
```

---

## 6. Mobile App — Complete Screen Map

### Auth Flow (shared, role-aware)

```
welcome.tsx
  ↓ "Get Started"
phone.tsx          → enter phone → POST /auth/request-otp/
  ↓
otp.tsx            → 6-digit OTP → POST /auth/verify-otp/
  ↓ (new user only)
role-select.tsx    → "I'm a Customer" | "I'm a Merchant"
  ↓ merchant
merchant-setup.tsx → business_name, category, address, city → POST /merchant/setup/
  ↓
  → navigate to (merchant) tabs
  → navigate to (customer) tabs
```

### Customer Tabs

```
Tab 1: Discover (discover.tsx)
  - Search bar at top
  - Horizontal category chips: All | Restaurant | Café | Pub | Event
  - Vertical FlatList of CouponCards
  - Tap card → coupon/[id].tsx (detail + Claim button)
  - Claim → navigates to qr/[claimId].tsx

Tab 2: My Coupons (my-coupons.tsx)
  - Two sections: "Active" and "Used"
  - Tap any active coupon → qr/[claimId].tsx

Tab 3: Profile (profile.tsx)
  - Name, phone (read-only)
  - "Switch to Merchant" button (goes to role-select)
  - Logout
```

### Merchant Tabs

```
Tab 1: Dashboard (dashboard.tsx)
  - 3 stat cards: Active Coupons | Redeemed Today | Total Redeemed
  - "Recent Redemptions" list (name, coupon, time)

Tab 2: Coupons (coupons.tsx)
  - List of merchant's coupons with status badge
  - Swipe right: Publish/Pause toggle
  - FAB (+) → coupon-form.tsx (create)
  - Tap coupon → coupon-form.tsx (edit, pre-filled)

Tab 3: Scan (scan.tsx)
  - Full-screen camera view using expo-camera
  - Scanning crosshair overlay
  - On successful scan → shows ScanResult overlay
    ✓ Green card: customer name, discount, timestamp
    ✗ Red card: error message
  - "Scan Another" button resets camera
```

---

## 7. Mobile App — Key Component Code

### `store/authStore.ts`

```typescript
import { create } from 'zustand'
import { persist, createJSONStorage } from 'zustand/middleware'
import AsyncStorage from '@react-native-async-storage/async-storage'

interface User {
  id: number
  phone: string
  full_name: string
  role: 'customer' | 'merchant'
}

interface AuthStore {
  user: User | null
  accessToken: string | null
  refreshToken: string | null
  setAuth: (user: User, access: string, refresh: string) => void
  clearAuth: () => void
}

export const useAuthStore = create<AuthStore>()(
  persist(
    (set) => ({
      user: null,
      accessToken: null,
      refreshToken: null,
      setAuth: (user, accessToken, refreshToken) =>
        set({ user, accessToken, refreshToken }),
      clearAuth: () =>
        set({ user: null, accessToken: null, refreshToken: null }),
    }),
    {
      name: 'localdeal-auth',
      storage: createJSONStorage(() => AsyncStorage),
    }
  )
)
```

### `services/api.ts`

```typescript
import axios from 'axios'
import AsyncStorage from '@react-native-async-storage/async-storage'

export const API_URL = process.env.EXPO_PUBLIC_API_URL || 'http://10.0.2.2:8000/api/v1'

const api = axios.create({ baseURL: API_URL, timeout: 10000 })

// Attach access token to every request
api.interceptors.request.use(async (config) => {
  const raw = await AsyncStorage.getItem('localdeal-auth')
  if (raw) {
    const { state } = JSON.parse(raw)
    if (state?.accessToken) {
      config.headers.Authorization = `Bearer ${state.accessToken}`
    }
  }
  return config
})

// Auto-refresh on 401
api.interceptors.response.use(
  (r) => r,
  async (error) => {
    const original = error.config
    if (error.response?.status === 401 && !original._retry) {
      original._retry = true
      const raw = await AsyncStorage.getItem('localdeal-auth')
      if (raw) {
        const { state } = JSON.parse(raw)
        try {
          const { data } = await axios.post(`${API_URL}/auth/token/refresh/`, {
            refresh: state.refreshToken,
          })
          // Update store
          const updated = { ...JSON.parse(raw), state: { ...state, accessToken: data.access } }
          await AsyncStorage.setItem('localdeal-auth', JSON.stringify(updated))
          original.headers.Authorization = `Bearer ${data.access}`
          return api(original)
        } catch {
          // Refresh failed → force logout
          await AsyncStorage.removeItem('localdeal-auth')
        }
      }
    }
    return Promise.reject(error)
  }
)

export default api
```

### `app/_layout.tsx` — Root Auth Guard

```typescript
import { useEffect } from 'react'
import { Slot, useRouter, useSegments } from 'expo-router'
import { useAuthStore } from '@/store/authStore'
import { useFonts, DMSans_400Regular, DMSans_500Medium, DMSans_700Bold } from '@expo-google-fonts/dm-sans'

export default function RootLayout() {
  const { user } = useAuthStore()
  const router   = useRouter()
  const segments = useSegments()

  const [fontsLoaded] = useFonts({ DMSans_400Regular, DMSans_500Medium, DMSans_700Bold })

  useEffect(() => {
    if (!fontsLoaded) return
    const inAuth = segments[0] === '(auth)'

    if (!user && !inAuth) {
      router.replace('/(auth)/welcome')
    } else if (user && inAuth) {
      if (user.role === 'merchant') router.replace('/(merchant)/dashboard')
      else router.replace('/(customer)/discover')
    }
  }, [user, segments, fontsLoaded])

  if (!fontsLoaded) return null
  return <Slot />
}
```

### `components/CouponCard.tsx`

```typescript
import { View, Text, TouchableOpacity, StyleSheet } from 'react-native'
import { theme } from '@/constants/theme'

interface Props {
  title: string
  businessName: string
  category: string
  discountLabel: string        // "20% OFF"
  validUntil: string
  remaining: number
  onPress: () => void
}

export function CouponCard({ title, businessName, category, discountLabel, validUntil, remaining, onPress }: Props) {
  const isLow = remaining <= 5

  return (
    <TouchableOpacity style={styles.card} onPress={onPress} activeOpacity={0.85}>
      {/* Left accent bar */}
      <View style={styles.accentBar} />

      <View style={styles.body}>
        {/* Top row: business + category */}
        <View style={styles.row}>
          <Text style={styles.business} numberOfLines={1}>{businessName}</Text>
          <Text style={styles.category}>{category}</Text>
        </View>

        {/* Title */}
        <Text style={styles.title} numberOfLines={2}>{title}</Text>

        {/* Bottom row: valid until + remaining */}
        <View style={[styles.row, { marginTop: theme.spacing.sm }]}>
          <Text style={styles.meta}>Until {validUntil}</Text>
          <View style={[styles.pill, isLow && styles.pillLow]}>
            <Text style={[styles.pillText, isLow && styles.pillTextLow]}>
              {remaining} left
            </Text>
          </View>
        </View>
      </View>

      {/* Discount badge */}
      <View style={styles.badge}>
        <Text style={styles.badgeText}>{discountLabel}</Text>
      </View>
    </TouchableOpacity>
  )
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: theme.colors.white,
    borderRadius: theme.radius.md,
    marginHorizontal: theme.spacing.md,
    marginBottom: theme.spacing.sm,
    flexDirection: 'row',
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: theme.colors.gray200,
  },
  accentBar: {
    width: 4,
    backgroundColor: theme.colors.accent,
  },
  body: {
    flex: 1,
    padding: theme.spacing.md,
  },
  badge: {
    backgroundColor: theme.colors.accent,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.md,
    minWidth: 80,
  },
  badgeText: {
    color: theme.colors.white,
    fontFamily: theme.font.bold,
    fontSize: 13,
    textAlign: 'center',
  },
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  business: {
    fontFamily: theme.font.bold,
    fontSize: 13,
    color: theme.colors.black,
    flex: 1,
  },
  category: {
    fontFamily: theme.font.regular,
    fontSize: 11,
    color: theme.colors.gray400,
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  title: {
    fontFamily: theme.font.medium,
    fontSize: 15,
    color: theme.colors.gray600,
    marginTop: theme.spacing.xs,
    lineHeight: 21,
  },
  meta: {
    fontFamily: theme.font.regular,
    fontSize: 12,
    color: theme.colors.gray400,
  },
  pill: {
    backgroundColor: theme.colors.gray100,
    borderRadius: theme.radius.full,
    paddingHorizontal: 8,
    paddingVertical: 2,
  },
  pillLow: { backgroundColor: '#FEF2F2' },
  pillText: {
    fontSize: 11,
    fontFamily: theme.font.medium,
    color: theme.colors.gray600,
  },
  pillTextLow: { color: theme.colors.error },
})
```

### `components/OTPInput.tsx`

```typescript
import { useRef, useState } from 'react'
import { View, TextInput, StyleSheet, NativeSyntheticEvent, TextInputKeyPressEventData } from 'react-native'
import { theme } from '@/constants/theme'

interface Props {
  length?: number
  onComplete: (otp: string) => void
}

export function OTPInput({ length = 6, onComplete }: Props) {
  const [values, setValues] = useState<string[]>(Array(length).fill(''))
  const inputs = useRef<(TextInput | null)[]>([])

  const handleChange = (text: string, index: number) => {
    const digit = text.replace(/[^0-9]/g, '').slice(-1)
    const next  = [...values]
    next[index] = digit
    setValues(next)
    if (digit && index < length - 1) inputs.current[index + 1]?.focus()
    if (next.every(Boolean)) onComplete(next.join(''))
  }

  const handleKeyPress = (e: NativeSyntheticEvent<TextInputKeyPressEventData>, index: number) => {
    if (e.nativeEvent.key === 'Backspace' && !values[index] && index > 0) {
      inputs.current[index - 1]?.focus()
    }
  }

  return (
    <View style={styles.row}>
      {Array.from({ length }).map((_, i) => (
        <TextInput
          key={i}
          ref={(r) => (inputs.current[i] = r)}
          style={[styles.box, values[i] ? styles.boxFilled : null]}
          value={values[i]}
          onChangeText={(t) => handleChange(t, i)}
          onKeyPress={(e) => handleKeyPress(e, i)}
          keyboardType="number-pad"
          maxLength={1}
          textAlign="center"
          selectionColor={theme.colors.accent}
        />
      ))}
    </View>
  )
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    gap: 10,
    justifyContent: 'center',
  },
  box: {
    width: 48,
    height: 56,
    borderRadius: theme.radius.sm,
    borderWidth: 1.5,
    borderColor: theme.colors.gray200,
    backgroundColor: theme.colors.gray100,
    fontSize: 22,
    fontFamily: theme.font.bold,
    color: theme.colors.black,
  },
  boxFilled: {
    borderColor: theme.colors.accent,
    backgroundColor: theme.colors.white,
  },
})
```

### `app/(merchant)/scan.tsx`

```typescript
import { useState, useRef } from 'react'
import { View, Text, StyleSheet, TouchableOpacity } from 'react-native'
import { CameraView, useCameraPermissions } from 'expo-camera'
import api from '@/services/api'
import { theme } from '@/constants/theme'

type ScanState = 'idle' | 'loading' | 'success' | 'error'

export default function ScanScreen() {
  const [permission, requestPermission] = useCameraPermissions()
  const [scanState, setScanState]   = useState<ScanState>('idle')
  const [result, setResult]          = useState<any>(null)
  const scanned = useRef(false)

  const handleBarCodeScanned = async ({ data }: { data: string }) => {
    if (scanned.current || scanState === 'loading') return
    scanned.current = true
    setScanState('loading')

    try {
      const response = await api.post(`/scan/${data}/`)
      setResult(response.data)
      setScanState('success')
    } catch (err: any) {
      setResult({ error: err.response?.data?.error || 'Scan failed' })
      setScanState('error')
    }
  }

  const reset = () => {
    scanned.current = false
    setScanState('idle')
    setResult(null)
  }

  if (!permission?.granted) {
    return (
      <View style={styles.center}>
        <Text style={styles.permText}>Camera access needed to scan coupons</Text>
        <TouchableOpacity style={styles.btn} onPress={requestPermission}>
          <Text style={styles.btnText}>Grant Permission</Text>
        </TouchableOpacity>
      </View>
    )
  }

  return (
    <View style={styles.container}>
      {scanState === 'idle' || scanState === 'loading' ? (
        <>
          <CameraView
            style={StyleSheet.absoluteFill}
            onBarcodeScanned={handleBarCodeScanned}
            barcodeScannerSettings={{ barcodeTypes: ['qr'] }}
          />
          {/* Crosshair overlay */}
          <View style={styles.overlay}>
            <View style={styles.crosshair} />
            <Text style={styles.hint}>
              {scanState === 'loading' ? 'Verifying…' : 'Point at customer QR code'}
            </Text>
          </View>
        </>
      ) : (
        <View style={styles.resultContainer}>
          <View style={[styles.resultCard, scanState === 'success' ? styles.successCard : styles.errorCard]}>
            <Text style={styles.resultIcon}>{scanState === 'success' ? '✓' : '✕'}</Text>
            {scanState === 'success' ? (
              <>
                <Text style={styles.resultTitle}>{result.discount}</Text>
                <Text style={styles.resultSub}>Applied for {result.customer_name}</Text>
                <Text style={styles.resultMeta}>{result.coupon_title}</Text>
              </>
            ) : (
              <Text style={styles.resultTitle}>{result?.error}</Text>
            )}
          </View>
          <TouchableOpacity style={styles.btn} onPress={reset}>
            <Text style={styles.btnText}>Scan Another</Text>
          </TouchableOpacity>
        </View>
      )}
    </View>
  )
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#000' },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center', padding: theme.spacing.lg, backgroundColor: theme.colors.white },
  overlay: { flex: 1, justifyContent: 'center', alignItems: 'center' },
  crosshair: {
    width: 220, height: 220,
    borderWidth: 2, borderColor: theme.colors.accent,
    borderRadius: theme.radius.sm,
  },
  hint: {
    color: theme.colors.white,
    fontFamily: theme.font.medium,
    fontSize: 14,
    marginTop: theme.spacing.lg,
    textAlign: 'center',
  },
  resultContainer: {
    flex: 1, backgroundColor: theme.colors.white,
    justifyContent: 'center', alignItems: 'center',
    padding: theme.spacing.xl,
  },
  resultCard: {
    width: '100%', borderRadius: theme.radius.lg,
    padding: theme.spacing.xl, alignItems: 'center',
    marginBottom: theme.spacing.lg,
  },
  successCard: { backgroundColor: '#F0FDF4' },
  errorCard:   { backgroundColor: '#FEF2F2' },
  resultIcon:  { fontSize: 48, marginBottom: theme.spacing.sm },
  resultTitle: { fontFamily: theme.font.bold, fontSize: 22, color: theme.colors.black, textAlign: 'center' },
  resultSub:   { fontFamily: theme.font.medium, fontSize: 16, color: theme.colors.gray600, marginTop: 4 },
  resultMeta:  { fontFamily: theme.font.regular, fontSize: 13, color: theme.colors.gray400, marginTop: 8 },
  permText:    { fontFamily: theme.font.regular, fontSize: 15, color: theme.colors.gray600, textAlign: 'center', marginBottom: theme.spacing.lg },
  btn: {
    backgroundColor: theme.colors.accent,
    borderRadius: theme.radius.full,
    paddingVertical: theme.spacing.md,
    paddingHorizontal: theme.spacing.xl,
  },
  btnText: { color: theme.colors.white, fontFamily: theme.font.bold, fontSize: 15 },
})
```

---

## 8. Fraud Protection (v1 — 4 rules only)

| # | Rule | Enforced by |
|---|------|-------------|
| 1 | One claim per user per coupon | `unique_together = ('customer', 'coupon')` in DB |
| 2 | QR token is a random UUID (unguessable) | `uuid.uuid4()` at creation |
| 3 | QR token single-use | API checks `status == 'redeemed'` before marking |
| 4 | Stock limit enforced atomically | `select_for_update()` on Coupon row during claim |

---

## 9. Dependencies

### Backend `requirements.txt`
```
django==5.0.4
djangorestframework==3.15.1
djangorestframework-simplejwt==5.3.1
django-cors-headers==4.3.1
django-redis==5.4.0
dj-database-url==2.1.0
psycopg2-binary==2.9.9
python-decouple==3.8
django-filter==24.2
gunicorn==21.2.0
whitenoise==6.6.0
```

### Mobile `package.json` (key deps)
```json
{
  "dependencies": {
    "expo": "~51.0.0",
    "expo-router": "~3.5.0",
    "expo-camera": "~15.0.0",
    "expo-font": "~12.0.0",
    "@expo-google-fonts/dm-sans": "^0.2.3",
    "zustand": "^4.5.0",
    "@react-native-async-storage/async-storage": "^1.23.0",
    "axios": "^1.6.0",
    "react-native-qrcode-svg": "^6.3.0",
    "nativewind": "^4.0.0"
  }
}
```

---

## 10. Environment Variables

```bash
# backend/.env
SECRET_KEY=your-secret-key-here
DEBUG=True
DATABASE_URL=postgresql://postgres:password@localhost:5432/localdeal
REDIS_URL=redis://localhost:6379/0
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:8081

# mobile/.env
EXPO_PUBLIC_API_URL=http://10.0.2.2:8000/api/v1   # Android emulator
# EXPO_PUBLIC_API_URL=http://localhost:8000/api/v1  # iOS simulator
# EXPO_PUBLIC_API_URL=http://192.168.x.x:8000/api/v1  # Physical device (your LAN IP)
```

---

## 11. Phased Build Plan

### Phase 1 — Backend Core (Week 1–2)
```
Cursor prompt to use:
"Set up Django 5 project called localdeal.
- Custom User model: phone as USERNAME_FIELD, role field ('customer'|'merchant'), full_name
- Apps: accounts, coupons, redemptions, core
- Install and configure: DRF, SimpleJWT, django-cors-headers, django-redis, dj-database-url
- Create all models exactly as in the blueprint
- Run migrations
- Register all models in Django admin
- Add OTP request + verify endpoints
- Add custom UserManager with create_user and create_superuser"
```
Checkpoint: `POST /api/v1/auth/request-otp/` prints OTP to console. `POST /api/v1/auth/verify-otp/` returns JWT.

---

### Phase 2 — All API Endpoints (Week 3)
```
Cursor prompt:
"Add all remaining API endpoints to localdeal Django backend:
- Merchant setup: POST /api/v1/merchant/setup/
- Merchant dashboard: GET /api/v1/merchant/dashboard/
- Coupon CRUD for merchants with publish/pause actions
- Discover endpoint with django-filter (city, category, search)
- Claim endpoint with select_for_update race condition protection
- My-coupons list endpoint for customers
- Scan endpoint with all 3 fraud checks
- IsMerchant and IsCustomer permission classes in core/permissions.py
- Wire up all URLs in localdeal/urls.py"
```
Checkpoint: Test all endpoints with Postman or HTTPie. Full round-trip: claim → get QR token → scan → success.

---

### Phase 3 — Mobile Auth Flow (Week 4)
```
Cursor prompt:
"Create Expo 51 React Native app in /mobile with expo-router.
- Install all deps from blueprint package.json
- Create authStore with zustand + AsyncStorage persistence
- Create axios api.ts with JWT interceptor and auto-refresh
- Build 4 auth screens: welcome, phone, otp, role-select
- Build merchant-setup screen
- Root _layout.tsx with auth guard: redirect based on user.role
- Load DM Sans font in root layout
- theme.ts with all design tokens from blueprint"
```
Checkpoint: Full auth flow works on both Android emulator and iOS simulator.

---

### Phase 4 — Customer Screens (Week 5)
```
Cursor prompt:
"Build all customer screens in /mobile/app/(customer)/:
- discover.tsx: FlatList of CouponCards, category chip filter, search bar
- my-coupons.tsx: two sections (Active, Used), tap to open QR
- profile.tsx: phone display, logout button
- coupon/[id].tsx: full coupon detail + Claim button
- qr/[claimId].tsx: full-screen QR using react-native-qrcode-svg, coupon info below
- CouponCard component with accent bar and discount badge (from blueprint)
- OTPInput component (from blueprint)
Wire to real API endpoints."
```
Checkpoint: Customer can browse deals, claim one, see QR code.

---

### Phase 5 — Merchant Screens (Week 6)
```
Cursor prompt:
"Build all merchant screens in /mobile/app/(merchant)/:
- dashboard.tsx: 3 StatCards (active coupons, today, total), recent redemptions list
- coupons.tsx: merchant's coupon list, FAB to create, swipe to publish/pause
- scan.tsx: full-screen QR scanner (from blueprint) with success/error overlay
- coupon-form.tsx: create/edit form with all coupon fields, date pickers
- StatCard component: large number, label, accent top border
- ScanResult overlay component
Wire to real API endpoints."
```
Checkpoint: Full merchant flow — create coupon, publish it, scan customer QR, see dashboard update.

---

### Phase 6 — Polish + Deploy (Week 7–8)
```
Cursor prompt:
"Prepare localdeal for production:
Backend:
- Dockerfile + docker-compose.yml (django + postgres + redis services)
- WhiteNoise for static files
- gunicorn config with 4 workers
- .env.example file
- Production settings (DEBUG=False, proper ALLOWED_HOSTS)

Mobile:
- app.json with correct bundleIdentifier and package name
- eas.json for EAS Build (development + production profiles)
- Splash screen and app icon placeholders"
```
Deploy backend to Railway. Use Supabase for PostgreSQL. Use Upstash for Redis.
Build APK/IPA with `eas build`.

---

## 12. Cursor Session Discipline

1. **Paste this entire blueprint** at the start of every new Cursor session.
2. **One phase per session.** Never ask for two phases at once.
3. **Always say:** "Read the existing files in the project first using @codebase, then implement only Phase X."
4. **After each phase:** commit with `git commit -m "phase-X: description"`.
5. **If Cursor goes off-blueprint:** paste the relevant model/endpoint section and say "match this exactly."

# System Design — Xavfsiz to'lov tizimi

## Maqsad va chegaralar

Tizim kichik bank API modeli bo'lib, autentifikatsiya, karta ko'rish, to'lov yaratish va OTP bilan tasdiqlashni bajaradi. Balansga ta'sir qiladigan har qanday operatsiya takror so'rov, parallel so'rov yoki xato tufayli ikki marta bajarilmasligi asosiy talabdir.

Bu hujjat koddan oldingi arxitektura qarorini ham, amaldagi implementatsiyani ham izohlaydi.

## Komponentlar va oqim

```text
  Client
    |
    | JWT + Idempotency-Key
    v
 Django REST API
    |-- accounts: register / login / JWT
    |-- cards: karta, PIN, limit, bloklash
    |-- payments: payment state machine, DB transaction
    |-- otp: OTP yaratish va tekshirish
    |-- audit: xavfsizlik izlari
    v
 PostgreSQL (production) / SQLite (local demo)
```

To'lov oqimi:

```text
POST /payments/card/ yoki /merchant/
  -> JWT va input tekshiruvi
  -> Idempotency-Key bo'yicha mavjud Payment qidirish
  -> yangi PENDING Payment + OTP
  -> client payment_id va OTP yuboradi

POST /payments/confirm/
  -> Payment qatorini lock qilish
  -> OTP ni bir martalik tekshirish
  -> yuboruvchi/qabul qiluvchi Card qatorlarini lock qilish
  -> limit va balansni qayta tekshirish
  -> debit/credit, SUCCESS, audit log
  -> commit; istalgan xatoda rollback
```

## Takroriy so'rovlar (idempotency)

Muammo: tarmoq uzilishi yoki client retry qilishi sabab `POST` so'rovi ikki marta yetib kelishi mumkin. Tasodifiy server yaratgan kalit bunga yechim emas, chunki retry'da client uni bilmaydi.

Yechim:

1. Client har bir to'lov yaratishda `Idempotency-Key` HTTP sarlavhasini yuboradi.
2. `Payment.idempotency_key` ustunida `UNIQUE` cheklov bor.
3. Servis `get_or_create()` ishlatadi: ayni kalit bo'lsa avvalgi payment ID va status qaytadi; OTP qaytadan yaratilmaydi.
4. Kalit boshqa foydalanuvchi paymentiga tegishli bo'lsa so'rov rad etiladi.

Natija: bitta biznes operatsiya uchun faqat bitta `Payment` yozuvi yaratiladi. Client kalitni UUID sifatida yaratib, so'rov muvaffaqiyatli javob olguncha o'sha kalitni saqlashi kerak.

## Ma'lumotlar bazasini himoyalash

### Yaxlitlik va parallel ishlash

- Pul summasi serializerda `min_value=1` bilan tekshiriladi: manfiy yoki nol payment rad etiladi.
- `confirm_payment()` `transaction.atomic()` ichida ishlaydi. Xato bo'lsa debit/credit qisman saqlanmaydi.
- Payment hamda tegishli card qatorlari `select_for_update()` bilan qulflanadi. Ikki karta UUID bo'yicha tartiblanib qulflanadi; bu parallel transferlarda deadlock ehtimolini kamaytiradi.
- Limit va balans to'lov yaratilganda ham, tasdiqlashda lock ostida ham tekshiriladi. Shu bois bir nechta `PENDING` payment limitni chetlab o'tolmaydi.
- DB darajasida phone, card number va idempotency key noyob; payment qidiruvlari uchun indeks mavjud.

### Kirish va maxfiy ma'lumotlar

- Django custom `User` modeli `AUTH_USER_MODEL` orqali yagona autentifikatsiya manbai sifatida sozlangan.
- Parol, PIN, OTP Django password hasher bilan hash qilinadi. Ular API javobi va loglarda berilmaydi.
- OTP 2 daqiqalik va bitta ishlatilishli; tekshirayotganda OTP qatori lock qilinadi.
- JWT access/refresh token ishlatiladi. Refresh rotation va blacklist yoqilgan.
- Protected endpointlar `IsAuthenticated`; ro'yxatdan o'tish/login `AllowAny`.
- API throttling global yoqilgan. Productionda uni Redis kabi umumiy backend bilan ishlatish kerak.

### Production talablari

- `DEBUG=False`, maxfiy `SECRET_KEY`, HTTPS, aniq `ALLOWED_HOSTS`.
- PostgreSQL foydalanuvchisiga faqat zarur DB ruxsatlari beriladi; admin akkaunti ilovaning DB akkaunti bo'lmasin.
- Avtomatik, shifrlangan backup va restore sinovi; log/monitoring; migrationlar deploydan oldin ishga tushiriladi.
- `X-Forwarded-For` faqat ishonchli reverse proxy ortida qabul qilinadi.
- OTP jo'natish SMS/e-mail provayderiga uzatiladi; u API yoki log orqali oshkor qilinmaydi.

## Payment holatlari

```text
PENDING --(OTP + balans/limit OK)--> SUCCESS
PENDING --(balans yoki limit yetarli emas)--> FAILED
PENDING --(bekor qilish qo'shilsa)---------> CANCELLED
SUCCESS / FAILED / CANCELLED -> yakuniy holat
```

Noto'g'ri OTP paymentni yakunlamaydi; user qayta yuborishi yoki yangi payment yaratishi mumkin. Karta uch marta xato PIN/OTP bo'lsa vaqtincha `BLOCKED` bo'ladi.

## Cheklovlar va keyingi qadamlar

- Merchantlar hozir DB katalogi emas, nom yoki ID ko'rinishida qabul qilinadi.
- Karta yaratish API'si yo'q; test/demo kartalari admin yoki shell orqali beriladi.
- SMS yetkazish, webhook/outbox, fraud scoring, role-based backoffice va monitoring production uchun keyingi qatlamlardir.
- Django'ning standart local-memory throttling'i ko'p instansiyali deployda yetarli emas; Redis qo'shilishi lozim.

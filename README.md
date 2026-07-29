# Xavfsiz to'lov tizimi

Bu Django REST Framework asosidagi o'quv loyihasi: foydalanuvchi telefonini OTP orqali tasdiqlaydi, karta bilan tizimga kiradi va karta-karta yoki merchant to'lovini ikki bosqichda bajaradi. Loyiha amaliyot suhbatida arxitektura, xavfsizlik va tranzaksiya yaxlitligini ko'rsatish uchun tuzilgan.

> Bu demo loyiha. Haqiqiy bank tizimi sifatida ishlatishdan oldin sertifikatlangan to'lov provayderi, HSM, PCI DSS nazoratlari, SMS/e-mail provayderi va production infratuzilmasi kerak bo'ladi.

## Asosiy imkoniyatlar

- telefon orqali ro'yxatdan o'tish va OTP tasdiqlash;
- karta raqami, amal muddati va PIN bilan kirish; keyin OTP orqali JWT olish;
- foydalanuvchining kartalari va to'lov tarixi;
- karta-karta hamda merchant to'lovlari;
- to'lovni OTP bilan yakunlash;
- `Idempotency-Key` orqali takroriy yaratish so'rovini bir marta bajarish;
- `transaction.atomic()` va `select_for_update()` bilan balansni xavfsiz yangilash;
- kunlik limit, noto'g'ri urinishlar hisoblagichi va vaqtinchalik bloklash;
- audit loglari, JWT refresh-token rotation va API throttling.

Arxitektura va qarorlarning batafsil sababi: [system_design.md](system_design.md).

## Texnologiyalar

- Python 3.13, Django 5, Django REST Framework
- PostgreSQL (Docker rejimida); SQLite faqat lokal tezkor ishga tushirish uchun
- Simple JWT, drf-spectacular, pytest
- Docker Compose

## Tez ishga tushirish

### Docker bilan

Docker Desktop ishga tushgan bo'lishi kerak.

```bash
docker compose up --build -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

Xizmatlar:

- API: `http://localhost:8000/api/`
- Swagger: `http://localhost:8000/api/docs/`
- ReDoc: `http://localhost:8000/api/redoc/`
- Admin: `http://localhost:8000/admin/`

### Mahalliy muhitda

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Bu usul standart holatda `db.sqlite3` dan foydalanadi. PostgreSQL uchun muhit o'zgaruvchilarini belgilang:

```powershell
$env:DB_ENGINE='django.db.backends.postgresql'
$env:DB_NAME='secure_payment'
$env:DB_USER='postgres'
$env:DB_PASSWORD='your-strong-password'
$env:DB_HOST='localhost'
$env:DB_PORT='5432'
python manage.py migrate
```

Production muhitda `DEBUG=False`, tasodifiy `SECRET_KEY`, aniq `ALLOWED_HOSTS` va kuchli DB paroli majburiy.

## API qisqacha

| Usul | Manzil | Tavsif |
|---|---|---|
| POST | `/api/auth/register/` | Ro'yxatdan o'tish, OTP yaratiladi |
| POST | `/api/auth/verify-phone/` | Telefonni OTP bilan tasdiqlash |
| POST | `/api/auth/login/` | Karta/PIN bilan login bosqichi |
| POST | `/api/auth/login/confirm/` | OTP orqali access/refresh JWT olish |
| GET | `/api/auth/profile/` | Joriy foydalanuvchi |
| GET | `/api/cards/` | Foydalanuvchi kartalari |
| GET | `/api/cards/{id}/` | Bitta karta tafsiloti |
| POST | `/api/payments/card/` | Karta-karta to'lovi yaratish |
| POST | `/api/payments/merchant/` | Merchant to'lovini yaratish |
| POST | `/api/payments/confirm/` | To'lovni OTP bilan tasdiqlash |
| GET | `/api/payments/history/` | Chiquvchi to'lovlar tarixi |
| GET | `/api/payments/{id}/` | To'lov detali |

Himoyalangan endpointlarda quyidagi sarlavha yuboriladi:

```http
Authorization: Bearer <access-token>
```

### To'lov yaratish namunasi

`POST /api/payments/card/` uchun `Idempotency-Key` majburiy. Bir xil kalit bilan qayta yuborilgan so'rov yangi to'lov yoki yangi OTP yaratmaydi; avvalgi to'lov qaytariladi.

```http
Authorization: Bearer <access-token>
Idempotency-Key: 5a2cc5fd-2de4-4b8e-a4ce-3ff53ef52ecb
Content-Type: application/json
```

```json
{
  "sender_card": "8600123412341234",
  "receiver_card": "8600999988887777",
  "amount": "50000.00"
}
```

`sender_card` ixtiyoriy, ammo foydalanuvchida bir nechta karta bo'lsa uni berish tavsiya qilinadi. `amount` musbat bo'lishi shart. Merchant to'lovida `receiver_card` o'rniga `merchant` yoki `merchant_id` yuboriladi.

Keyin `POST /api/payments/confirm/`:

```json
{
  "payment_id": "<UUID>",
  "code": "123456"
}
```

## Xavfsizlik eslatmalari

- Parol, PIN va OTP ochiq ko'rinishda saqlanmaydi; Django password hash ishlatiladi.
- OTP 2 daqiqa amal qiladi va faqat bir marta ishlatiladi.
- Karta raqami API javobida maskalanadi.
- Kunlik limit: 5 000 000 UZS; 3 xato urinish kartani 30 daqiqaga bloklaydi.
- To'lov tasdiqlanganda tegishli karta qatorlari qulflanadi va o'zgarishlar bitta DB tranzaksiyasida saqlanadi.
- Audit middleware autentifikatsiyalangan API so'rovlarini qayd etadi.

OTP yuborish qismi hozircha integratsiya nuqtasi: `OTPService.send_otp()` kodni yaratib saqlaydi, lekin SMS provayderga yubormaydi. Productionda aynan shu metod tasdiqlangan SMS/e-mail provayderi bilan almashtiriladi; OTP yoki PIN logga chiqarilmasligi kerak.

## Test va tekshiruv

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe manage.py check
.\venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

Testlar idempotency, majburiy sarlavha, manfiy summa rad etilishi va tasdiqlangan transferda ikkala balansning o'zgarishini tekshiradi.

## Loyiha tuzilishi

```text
apps/
  accounts/   # foydalanuvchi va autentifikatsiya
  cards/      # karta modeli va PIN/limit xizmati
  otp/        # OTP yaratish hamda tekshirish
  payments/   # payment API, idempotency va tranzaksiyalar
  audit/      # audit log va middleware
config/       # Django sozlamalari va URL'lar
system_design.md
```

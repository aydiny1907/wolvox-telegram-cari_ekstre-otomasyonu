# Wolvox Telegram Cari Ekstre Otomasyonu

**Telegram grubundan cari hesap ekstresi PDF'i üreten otomasyon aracı. Wolvox veritabanı entegrasyonu ile çalışır.**

---

## 🎯 Ne İşe Yarar?

Gruba cari adı yazarsan → Wolvox veritabanından verileri çeker → PDF formatında ekstreyi gruba gönderir.

**Örnek kullanım:**
```
gruba yaz: "çiçek" → bot arama sonuçlarını gösterir → seçim yap → PDF gelir
```

---

## ⚙️ Kurulum

### Gereksinimler

- Python 3.10+
- Firebird 3.0 client
- Wolvox veritabanı erişimi
- Telegram Bot Token

### Hızlı Kurulum

```bash
git clone https://github.com/KULLANICI/wolvox-telegram-cari_ekstre-otomasyonu.git
cd wolvox-telegram-cari_ekstre-otomasyonu
pip install fdb fpdf2 fonttools defusedxml

# İnteraktif kurulum:
bash setup.sh
```

### Adım Adım (Ubuntu/Debian)

```bash
# 1. Bağımlılıkları kur
sudo apt-get update
sudo apt-get install -y python3 python3-pip firebird3.0-server firebird3.0-client libfbclient2

# 2. pip paketleri
pip3 install fdb fpdf2 fonttools defusedxml

# 3. Projeyi indir
git clone https://github.com/KULLANICI/wolvox-telegram-cari_ekstre-otomasyonu.git
cd wolvox-telegram-cari_ekstre-otomasyonu

# 4. İnteraktif kurulum
bash setup.sh

# 5. Çalıştır
bash run_listener.sh
```

---

## 🔧 Yapılandırma

### setup.sh ile (Otomatik)

Kurulum scripti sırayla şunları sorar:
1. Telegram Bot Token
2. Grup ID
3. Sahip Telegram ID
4. Veritabanı Host/IP
5. Veritabanı dosya yolu
6. Veritabanı şifresi

### config.json (Manuel)

```json
{
  "telegram": {
    "bot_token": "BOT_TOKEN_GIR",
    "group_id": "-100XXXXXXXXX",
    "owner_id": "TELEGRAM_ID_GIR"
  },
  "database": {
    "host": "VERITABANI_IP",
    "port": 3050,
    "path": "/yol/WOLVOX.FDB",
    "user": "SYSDBA",
    "password": "SIFRE_GIR"
  }
}
```

---

## 🖥️ Komutlar

| Komut | Açıklama |
|-------|----------|
| `cari_adi` | Cari arama (örn: "çiç") |
| `/baslangic` | Arama moduna başla |
| `/bitir` | Aramayı iptal et |
| `/help` | Yardım menüsü |

---

## 🛠️ Geliştirme

```bash
# Test için:
python3 listener.py

# Log takibi:
tail -f /tmp/ekstre_listener_out.log
```

---

## 📂 Proje Yapısı

```
wolvox-telegram-cari_ekstre-otomasyonu/
├── listener.py          # Telegram dinleyici
├── ekstre.py           # PDF üretim
├── gruplar.json        # Kullanıcı yetkileri (setup.sh oluşturur)
├── config.json         # Yapılandırma (setup.sh oluşturur)
├── config.example.json # Örnek yapılandırma
├── setup.sh            # İnteraktif kurulum
├── run_listener.sh     # Arka plan çalıştırma
├── start_listener.sh   # Başlatıcı
├── README.md           # Bu dosya
└── LICENSE             # MIT Lisans
```

---

## ❓ SSS

**"Connection refused" hatası**
→ Veritabanı IP adresini kontrol et. Ağ erişimi aktif mi?

**"HTTP Error 409"**
→ Bot token birden fazla yerde kullanılıyor. Sadece bu uygulama kullanmalı.

**"PDF gönderilemiyor"**
→ Grup ID'yi doğru girdiğinden emin ol. Negatif değer olmalı: `-100...`

---

## 📜 Lisans

MIT License

---

_Wolvox Telegram Cari Ekstre Otomasyonu — Telegram + Wolvox entegrasyonu ile cari ekstresi PDF'i üretir._
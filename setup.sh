#!/bin/bash
#=================================================
# Wolvox Telegram Cari Ekstre Otomasyonu — İNTERAKTİF KURULUM
# Bu script sırayla gerekli bilgileri sorar
#=================================================

set -e

echo "================================================"
echo "  Misbeyaz Cari Ekstre — Kurulum"
echo "================================================"
echo ""

# Renk kodları
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# 1. Telegram Bot Token
echo -e "${YELLOW}1/6 — Telegram Bot Token${NC}"
echo "   @BotFather'dan alın. format: 123456789:ABCdef..."
echo -n "   Bot Token: "
read -r BOT_TOKEN
while [ -z "$BOT_TOKEN" ]; do
    echo -e "${RED}   Hata: Token boş olamaz!${NC}"
    echo -n "   Bot Token: "
    read -r BOT_TOKEN
done

# 2. Telegram Group ID
echo ""
echo -e "${YELLOW}2/6 — Telegram Grup ID${NC}"
echo "   Gruptaki mesajlardan @userinfobot ile alınabilir."
echo "   format: -100xxxxxxxxxx"
echo -n "   Grup ID: "
read -r GROUP_ID
while [ -z "$GROUP_ID" ]; do
    echo -e "${RED}   Hata: Grup ID boş olamaz!${NC}"
    echo -n "   Grup ID: "
    read -r GROUP_ID
done

# 3. Sahip (Owner) Telegram ID
echo ""
echo -e "${YELLOW}3/6 — Sahip Telegram ID${NC}"
echo "   Botun yanıt vereceği kullanıcı ID'si."
echo -n "   Sahip ID: "
read -r OWNER_ID
while [ -z "$OWNER_ID" ]; do
    echo -e "${RED}   Hata: Sahip ID boş olamaz!${NC}"
    echo -n "   Sahip ID: "
    read -r OWNER_ID
done

# 4. Veritabanı Host
echo ""
echo -e "${YELLOW}4/6 — Veritabanı Host/IP${NC}"
echo "   Wolvox sunucusunun IP adresi veya hostname."
echo -n "   Host [78.189.217.42]: "
read -r DB_HOST
DB_HOST=${DB_HOST:-78.189.217.42}

# 5. Veritabanı Yolu
echo ""
echo -e "${YELLOW}5/6 — Veritabanı Dosya Yolu${NC}"
echo "   Firebird veritabanı dosyasının tam yolu."
echo "   Örnek: /AKINSOFT/Wolvox9/Database_FB/001/2026/WOLVOX.FDB"
echo -n "   Veritabanı yolu: "
read -r DB_PATH
while [ -z "$DB_PATH" ]; do
    echo -e "${RED}   Hata: Veritabanı yolu boş olamaz!${NC}"
    echo -n "   Veritabanı yolu: "
    read -r DB_PATH
done

# 6. Veritabanı Şifresi
echo ""
echo -e "${YELLOW}6/6 — Veritabanı Şifresi${NC}"
echo "   SYSDBA kullanıcısının şifresi."
echo -n "   Veritabanı şifresi: "
read -r -s DB_PASSWORD
echo ""
while [ -z "$DB_PASSWORD" ]; do
    echo -e "${RED}   Hata: Şifre boş olamaz!${NC}"
    echo -n "   Veritabanı şifresi: "
    read -r -s DB_PASSWORD
    echo ""
done

# config.json oluştur
echo ""
echo -e "${YELLOW}config.json oluşturuluyor...${NC}"

cat > config.json << CONFIGEOF
{
  "telegram": {
    "bot_token": "${BOT_TOKEN}",
    "group_id": "${GROUP_ID}",
    "owner_id": "${OWNER_ID}"
  },
  "database": {
    "host": "${DB_HOST}",
    "port": 3050,
    "path": "${DB_PATH}",
    "user": "SYSDBA",
    "password": "${DB_PASSWORD}"
  },
  "firebird": {
    "lib_path": "/usr/lib/x86_64-linux-gnu/firebird/3.0/lib"
  }
}
CONFIGEOF

# gruplar.json oluştur
echo -e "${YELLOW}gruplar.json oluşturuluyor...${NC}"

cat > gruplar.json << GRUPJSONEOF
{
  "${OWNER_ID}": {
    "isim": "Sahip",
    "grup_kodu": null,
    "aciklama": "Yonetici - tum carileri gorur"
  }
}
GRUPJSONEOF

# Environment dosyası oluştur
echo -e "${YELLOW}environment dosyaları oluşturuluyor...${NC}"

cat > .env.telegram << ENVEOF
TELEGRAM_BOT_TOKEN=${BOT_TOKEN}
TELEGRAM_GROUP_ID=${GROUP_ID}
OWNER_CHAT_ID=${OWNER_ID}
ENVEOF

cat > .env.database << ENVEOF
FIREBIRD_HOST=${DB_HOST}
FIREBIRD_PORT=3050
FIREBIRD_PATH=${DB_PATH}
FIREBIRD_USER=SYSDBA
FIREBIRD_PASSWORD=${DB_PASSWORD}
ENVEOF

# chmod
chmod +x run_listener.sh start_listener.sh

echo ""
echo -e "${GREEN}================================================"
echo "  ✅ Kurulum tamamlandı!"
echo "================================================${NC}"
echo ""
echo "  Sonraki adımlar:"
echo "  1. sudo apt-get install -y firebird3.0-server firebird3.0-client libfbclient2"
echo "  2. pip3 install fdb fpdf2 fonttools defusedxml"
echo "  3. Başlat: bash run_listener.sh"
echo ""
echo "  Log takibi: tail -f /tmp/ekstre_listener_out.log"
echo ""
echo "  config.json ve gruplar.json dosyalarını kontrol et."
echo "  İstersen ek kullanıcı eklemek için gruplar.json dosyasını düzenle."
echo ""
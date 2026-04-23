#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Misbeyaz Cari Ekstre - Telegram Listener
Gruptan "ekstre" mesajlarini dinler, PDF uretir, gruba gonderir.
"""

import os
import sys
import logging
import subprocess
import json
import urllib.request
import urllib.parse
import time
import signal
import threading
from datetime import datetime

SCRIPT_DIR = '/media/aydin/yedek/Misbeyaz_Cari_Ekstre'
GRUPLAR_FILE = SCRIPT_DIR + '/gruplar.json'
EKSTRE_SCRIPT = SCRIPT_DIR + '/ekstre.py'
OFFSET_FILE = '/tmp/ekstre_offset.json'
RESULTS_FILE = '/tmp/ekstre_last_results.json'

BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
GROUP_CHAT_ID = os.environ.get('TELEGRAM_GROUP_ID')
OWNER_CHAT_ID = os.environ.get('TELEGRAM_OWNER_ID')

logging.basicConfig(
    format='%(asctime)s %(levelname)s %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler('/tmp/ekstre_listener.log'),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)

# Tarih girisi bekleyenler: {chat_id: {'cari_adi': ..., 'bas': ..., 'bit': ...}}
pending_dates = {}


def load_offset():
    try:
        with open(OFFSET_FILE) as f:
            return json.load(f).get('offset', 0)
    except:
        return 0


def save_offset(offset):
    with open(OFFSET_FILE, 'w') as f:
        json.dump({'offset': offset}, f)


def load_gruplar():
    try:
        with open(GRUPLAR_FILE) as f:
            return json.load(f)
    except:
        return {}

def get_user_grup(user_id):
    """Telegram user ID'den Wolvox grup kodunu dondur."""
    gruplar = load_gruplar()
    return gruplar.get(user_id, {}).get('grup_kodu')


def delete_message(chat_id, message_id):
    """Bir mesaji siler."""
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/deleteMessage"
        data = {'chat_id': chat_id, 'message_id': message_id}
        req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode())
        with urllib.request.urlopen(req, timeout=10) as r:
            result = json.loads(r.read())
            log.info(f"deleteMessage sonuc: {result}")
            return result
    except Exception as e:
        log.error(f"deleteMessage hata: {e}")
        return None


def send_message(chat_id, text, reply_to=None):
    time.sleep(0.5)
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = {'chat_id': chat_id, 'text': text}
    if reply_to:
        data['reply_to_message_id'] = reply_to
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode())
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def send_document(chat_id, file_path, caption=None, reply_to=None):
    boundary = 'Boundary----FormBoundary'
    file_name = os.path.basename(file_path)
    with open(file_path, 'rb') as f:
        file_data = f.read()

    body_parts = []
    for key, val in [('chat_id', chat_id)]:
        body_parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{val}'.encode())
    if caption:
        body_parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="caption"\r\n\r\n{caption}'.encode())
    if reply_to:
        body_parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="reply_to_message_id"\r\n\r\n{reply_to}'.encode())
    body_parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="{file_name}"\r\n'
        f'Content-Type: application/pdf\r\n\r\n'.encode() + file_data + f'\r\n--{boundary}--'.encode()
    )

    body = b'\r\n'.join(body_parts)
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument",
        data=body,
        headers={'Content-Type': f'multipart/form-data; boundary={boundary}'}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def run_ekstre(cari_adi, grup_kodu=None, cari_blkodu=None):
    env = {**os.environ, 'FIREBIRD': '/usr/lib/x86_64-linux-gnu/firebird/3.0/lib'}
    if grup_kodu:
        env['CARI_GRUBU'] = grup_kodu
    if cari_blkodu:
        env['CARI_BLKODU'] = str(cari_blkodu)
    try:
        result = subprocess.run(
            ['python3', EKSTRE_SCRIPT, cari_adi],
            capture_output=True, text=True, timeout=240,
            env=env
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return None, "Zaman asimi (4 dk)", -1



def handle_ekstre_result(stdout, stderr, rc, cari_adi, chat_id, message_id, user_name, wait_msg_id=None, result_msg_id=None):
    if rc == 0 and stdout.startswith('OK:'):
        pdf_yol = stdout[3:].strip()
        if os.path.exists(pdf_yol):
            result = send_document(chat_id, pdf_yol, caption=f"📊 {cari_adi} - Cari Hesap Ekstresi", reply_to=message_id)
            if result.get('ok'):
                if wait_msg_id:
                    log.info(f"Siliniyor: wait_msg_id={wait_msg_id}")
                    delete_message(chat_id, wait_msg_id)
                if result_msg_id:
                    log.info(f"Siliniyor: result_msg_id={result_msg_id}")
                    delete_message(chat_id, result_msg_id)
                # Arama sonuç dosyasındaki mesaj ID'sini sil
                try:
                    with open(RESULTS_FILE) as f:
                        data = json.load(f)
                    if data.get('result_msg_id'):
                        log.info(f"Siliniyor: dosyadaki result_msg_id={data['result_msg_id']}")
                        delete_message(chat_id, data['result_msg_id'])
                except:
                    pass
                pdf_ad = os.path.basename(pdf_yol).replace('.pdf','')
                send_message(OWNER_CHAT_ID, f"✅ {user_name}, {pdf_ad} gonderildi.")
                log.info(f"PDF gonderildi: {pdf_yol}")
            else:
                send_message(chat_id, "❌ PDF gonderilemedi.", reply_to=message_id)
        else:
            send_message(chat_id, "❌ PDF olusturulamadi.", reply_to=message_id)
    elif rc == 2:
        lines = stdout.strip().split('\n')
        eslesenler = [l for l in lines if l.startswith('[')]
        parsed_results = []
        for es in eslesenler:
            parts = es.strip().split('] ', 1)
            if len(parts) == 2:
                rest = parts[1]
                dash_idx = rest.find(' - ')
                if dash_idx > 0:
                    kod = rest[:dash_idx]
                    unvan = rest[dash_idx+3:]
                    parsed_results.append((kod, unvan))
        first_page = parsed_results[:10]
        total = len(parsed_results)
        total_pages = (total + 9) // 10
        msg_text = f"🔍 {total} eslesme bulundu. Sayfa 1/{total_pages}:\n\n"
        for i, r in enumerate(first_page, 1):
            msg_text += f"[{i}] {r[0]} - {r[1][:50]}\n"
        if total > 10:
            msg_text += f"\n→ Devam: 0 yaz"
        if parsed_results:
            r = send_message(chat_id, msg_text, reply_to=message_id)
            result_msg_id = r.get('result', {}).get('message_id')
            with open(RESULTS_FILE, 'w') as f:
                json.dump({'results': parsed_results, 'search': cari_adi, 'group_id': chat_id, 'time': time.time(), 'sayfa': 1, 'result_msg_id': result_msg_id}, f)
        else:
            send_message(chat_id, msg_text, reply_to=message_id)
    else:
        send_message(chat_id, "❌ Cari bulunamadi.", reply_to=message_id)
        try:
            send_message(OWNER_CHAT_ID, f"⚠️ <b>{user_name}</b>, <b>{cari_adi}</b> bulunamadi.")
        except:
            pass


def run_ekstre_async(cari_adi, chat_id, message_id, user_name, grup_kodu=None, cari_blkodu=None):
    wait_msg_id = None
    def _run():
        nonlocal wait_msg_id
        try:
            # hazirlaniyor mesaji kaldirildi
            stdout, stderr, rc = run_ekstre(cari_adi, grup_kodu, cari_blkodu)
            result_msg_id = None
            try:
                with open(RESULTS_FILE) as f:
                    data = json.load(f)
                    result_msg_id = data.get('result_msg_id')
            except:
                pass
            handle_ekstre_result(stdout, stderr, rc, cari_adi, chat_id, message_id, user_name, wait_msg_id, result_msg_id)
        except Exception as e:
            log.error(f"Ekstre thread hatasi: {e}")
            send_message(chat_id, f"❌ Sistem hatasi: {e}", reply_to=message_id)
    t = threading.Thread(target=_run, daemon=True)
    t.start()


def run_ekstre_async_tarih(cari_adi, bas_tarih, bit_tarih, chat_id, message_id, user_name, grup_kodu=None, cari_blkodu=None):
    wait_msg_id = None
    def _run():
        nonlocal wait_msg_id
        try:
            # hazirlaniyor mesaji kaldirildi
            env = {**os.environ, 'FIREBIRD': '/usr/lib/x86_64-linux-gnu/firebird/3.0/lib'}
            if cari_blkodu:
                env['CARI_BLKODU'] = str(cari_blkodu)
            from datetime import datetime as dt
            bas_str = dt.strptime(bas_tarih, '%Y-%m-%d').strftime('%d.%m.%Y')
            bit_str = dt.strptime(bit_tarih, '%Y-%m-%d').strftime('%d.%m.%Y')
            result = subprocess.run(
                ['python3', EKSTRE_SCRIPT, cari_adi, bas_str, bit_str],
                capture_output=True, text=True, timeout=240, env=env
            )
            result_msg_id = None
            try:
                with open(RESULTS_FILE) as f:
                    data = json.load(f)
                    result_msg_id = data.get('result_msg_id')
            except:
                pass
            handle_ekstre_result(result.stdout, result.stderr, result.returncode, cari_adi, chat_id, message_id, user_name, wait_msg_id, result_msg_id)
        except subprocess.TimeoutExpired:
            send_message(chat_id, "❌ Zaman asimi (4 dk).", reply_to=message_id)
        except Exception as e:
            log.error(f"Ekstre tarih thread hatasi: {e}")
            send_message(chat_id, f"❌ Sistem hatasi: {e}", reply_to=message_id)
    t = threading.Thread(target=_run, daemon=True)
    t.start()


def show_page(chat_id, results, saved_search, current_page, reply_to=None):
    """Belirtilen sayfayi goster."""
    page_size = 10
    total = len(results)
    total_pages = (total + page_size - 1) // page_size
    start = (current_page - 1) * page_size
    end = start + page_size
    page_results = results[start:end]

    if not page_results:
        send_message(chat_id, f"⚠️ Sayfa {current_page} yok. Toplam {total} sonuc, {total_pages} sayfa.", reply_to=reply_to)
        return

    msg_text = f"🔍 Sayfa {current_page}/{total_pages} — {saved_search.upper()} ({total} sonuc):\n\n"
    for i, r in enumerate(page_results, start + 1):
        msg_text += f"[{i}] {r[0]} - {r[1][:50]}\n"

    if current_page < total_pages:
        msg_text += f"\n→ Devam: 0 yaz"
    send_message(chat_id, msg_text, reply_to=reply_to)


def handle_ekstre_selection(text, chat_id, message_id, user_name):
    """Numara ile secim veya sayfa goster."""
    try:
        with open(RESULTS_FILE) as f:
            data = json.load(f)
    except:
        send_message(chat_id, "⚠️ Once 'ekstre <cari>' yazarak arama yap.", reply_to=message_id)
        return None

    results = data.get('results', [])
    saved_group = data.get('group_id', '')
    saved_time = data.get('time', 0)
    saved_search = data.get('search', '')
    current_page = data.get('sayfa', 1)

    # 10 dakika siniri
    if time.time() - saved_time > 600:
        send_message(chat_id, "⚠️ Arama suresi gecti. Yeniden 'ekstre <cari>' yaz.", reply_to=message_id)
        return None

    # Aynı grup kontrolu
    if saved_group != chat_id:
        send_message(chat_id, "⚠️ Once 'ekstre <cari>' yazarak arama yap.", reply_to=message_id)
        return None

    # Sifir mi? (sonraki sayfa)
    if text == '0':
        next_page = current_page + 1
        page_size = 10
        total = len(results)
        total_pages = (total + page_size - 1) // page_size
        if next_page > total_pages:
            send_message(chat_id, f"⚠️ Son sayfadasin ({total_pages}/{total_pages}).", reply_to=message_id)
            return None
        data['sayfa'] = next_page
        with open(RESULTS_FILE, 'w') as f:
            json.dump(data, f)
        show_page(chat_id, results, saved_search, next_page, message_id)
        return None

    # Numara ile secim
    try:
        secim = int(text)
    except:
        send_message(chat_id, f"⚠️ Gecerli bir numara gir. 1-{len(results)} arasinda.", reply_to=message_id)
        return None

    if secim < 1 or secim > len(results):
        send_message(chat_id, f"⚠️ Gecerli numara gir. 1-{len(results)} arasinda.", reply_to=message_id)
        return None

    idx = secim - 1
    cari_kod = results[idx][0]
    from ekstre import init_fdb, connect_db
    lib = init_fdb()
    conn = connect_db(lib)
    cur = conn.cursor()
    cur.execute('SELECT BLKODU FROM CARI WHERE AKTIF = 1 AND CARIKODU = ?', (cari_kod,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    cari_blkodu = row[0]
    log.info(f"Secim: {secim} -> CARIKODU={cari_kod}, BLKODU={cari_blkodu}")
    return cari_blkodu


def handle_message(update):
    msg = update.get('message', {})
    text = msg.get('text', '') or msg.get('caption', '')
    if not text:
        return
    chat_id = str(msg.get('chat', {}).get('id', ''))
    message_id = msg.get('message_id')
    from_user = msg.get('from', {})
    user_name = from_user.get('first_name', from_user.get('username', 'Bilinmeyen'))
    user_id = str(from_user.get('id', ''))

    if chat_id != GROUP_CHAT_ID:
        return

    cari_blkodu = None  # Initialize to avoid UnboundLocalError
    text = text.strip()
    text_lower = text.lower()

    # Tarih girisi bekleniyor mu?
    if chat_id in pending_dates:
        p = pending_dates[chat_id]
        tarih_parcalari = text.replace(',', '.').replace('/', '.').split('.')
        if len(tarih_parcalari) == 3:
            try:
                gun, ay, yil = int(tarih_parcalari[0]), int(tarih_parcalari[1]), int(tarih_parcalari[2])
                if yil < 100:
                    yil += 2000
                from datetime import date
                date(yil, ay, gun)
                if p.get('bas') is None:
                    p['bas'] = f'{yil}-{ay:02d}-{gun:02d}'
                    today = datetime.now().strftime('%d.%m.%Y')
                    send_message(chat_id, f"📅 Baslangic: {gun:02d}.{ay:02d}.{yil}\nBitis tarihini gir (GG.AA.YYYY):", reply_to=message_id)
                else:
                    p['bit'] = f'{yil}-{ay:02d}-{gun:02d}'
                    cari_adi = p['cari_adi']
                    bas_tarih = p['bas']
                    bit_tarih = p['bit']
                    del pending_dates[chat_id]
                    log.info(f"Ekstre istendi: '{cari_adi}' ({bas_tarih} - {bit_tarih}) by {user_name}")
                    run_ekstre_async_tarih(cari_adi, bas_tarih, bit_tarih, chat_id, message_id, user_name, get_user_grup(user_id), cari_blkodu=None)
                return
            except:
                send_message(chat_id, "⚠️ Gecersiz tarih. GG.AA.YYYY formatinda gir.", reply_to=message_id)
                return
        else:
            send_message(chat_id, "⚠️ Gecersiz tarih. GG.AA.YYYY formatinda gir.", reply_to=message_id)
            return

    # Ekstre komutu mu?
    if text_lower.startswith('ekstre') or text_lower.startswith('!ekstre') or text_lower.startswith('/ekstre'):
        parcalar = text.split(maxsplit=1)
        if len(parcalar) < 2:
            send_message(chat_id, "⚠️ Kullanim: /ekstre <cari adi>\nOrnek: /ekstre Yuce Gida\nTarih araligi icin: /ekstre Yuce Gida -", reply_to=message_id)
            return
        cari_adi = parcalar[1].strip()

        # Tarih araligi mi? (cari adi - ile bitiyor)
        if cari_adi.endswith('-'):
            cari_adi = cari_adi[:-1].strip()
            if not cari_adi:
                send_message(chat_id, "⚠️ Cari adi gerekli.", reply_to=message_id)
                return
            pending_dates[chat_id] = {'cari_adi': cari_adi, 'bas': None}
            today = datetime.now().strftime('%d.%m.%Y')
            send_message(chat_id, f"📅 Tarih araligi belirtilecek.\nBaslangic tarihini gir (GG.AA.YYYY):\n(Varsayilan: 01.01.2000 - {today})", reply_to=message_id)
            return
    else:
        # Ekstre komutu degil - numara veya sayfa kontrolu
        if text.isdigit():
            cari_blkodu = handle_ekstre_selection(text, chat_id, message_id, user_name)
            if cari_blkodu is None:
                return  # sayfa gösterimi veya hata
            # Get cari name from saved results
            cari_adi = None
            try:
                with open(RESULTS_FILE) as f:
                    data = json.load(f)
                cari_adi = data.get('search', None)
            except:
                pass
        else:
            return

    log.info(f"Ekstre istendi: '{cari_adi}' BLKODU={cari_blkodu} by {user_name}")

    run_ekstre_async(cari_adi, chat_id, message_id, user_name, get_user_grup(user_id), cari_blkodu)


def main():
    if not BOT_TOKEN:
        log.error("TELEGRAM_BOT_TOKEN ayarlanmamis!")
        sys.exit(1)

    log.info(f"Baslatiliyor... Group ID: {GROUP_CHAT_ID}")

    offset = load_offset()
    while True:
        try:
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates?offset={offset}&timeout=3"
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=5) as r:
                updates = json.loads(r.read())
                for update in updates.get('result', []):
                    offset = update['update_id'] + 1
                    handle_message(update)
            save_offset(offset)
        except Exception as e:
            log.error(f"Hata: {e}")
            time.sleep(2)

if __name__ == '__main__':
    main()
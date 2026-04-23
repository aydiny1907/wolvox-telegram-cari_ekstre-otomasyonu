#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Misbeyaz Cari Ekstre - Linux Uyarlamasi
Telegram grubundan cari hesap ekstresi uretir.
Font: Liberation Sans (Arial metric-compatible, Turkce destekli)
"""

import os
import sys
from datetime import datetime

# Font yollari
FONT_REGULAR = '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'
FONT_BOLD = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'

# --- AYARLAR ---
DB_HOST = os.environ.get('WOLVOX_DB_HOST')
DB_PATH = os.environ.get('WOLVOX_DB_PATH')
DB_USER = os.environ.get('WOLVOX_DB_USER')
DB_PASS = os.environ.get('WOLVOX_DB_PASS')


def init_fdb():
    """Firebird client ayarla."""
    lib_path = '/usr/lib/x86_64-linux-gnu/libfbclient.so.3.0.11'
    os.environ['FIREBIRD'] = os.path.dirname(lib_path)
    import fdb
    return fdb


def connect_db(fdb):
    dsn = f"{DB_HOST}:{DB_PATH}"
    return fdb.connect(dsn, user=DB_USER, password=DB_PASS, charset='UTF8')


def cari_bul(cur, arama):
    # CONTAINING case-insensitive ama Turkce karaktere ozel - tr_upper kullan
    arama_tr = tr_upper(arama)
    # once TICARI_UNVANI'nda ara
    cur.execute(
        "SELECT BLKODU, CARIKODU, TICARI_UNVANI FROM CARI WHERE AKTIF = 1 AND TICARI_UNVANI CONTAINING ?",
        (arama_tr,)
    )
    results = cur.fetchall()
    # ayrica CARIKODU'nda da ara (kod ile arama yapildiginda)
    # CARIKODU VARCHAR(8) oldugu icin sadece ilk 8 karakterle ara
    arama_kisa = arama_tr[:8]
    cur.execute(
        "SELECT BLKODU, CARIKODU, TICARI_UNVANI FROM CARI WHERE AKTIF = 1 AND CARIKODU CONTAINING ?",
        (arama_kisa,)
    )
    results.extend(cur.fetchall())
    # tekrarlari kaldir (BLKODU + CARIKODU benzersizligi)
    seen = set()
    unique = []
    for r in results:
        key = (r[0], r[1])
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return unique


def expand_turkce_variants(text):
    """Kullanici girdisindeki seslilerin Turkce versiyonlarini da dene.
    'yuce' -> ['yuce', 'yüce'], 'peynir' -> ['peynir', 'peynır']
    Cok buyuk sonuç donerse ilk 20 ile sinirla."""
    if not text:
        return [text]
    # Sesli harf eslestirmesi
    vowel_map = [
        ('u', ['u', 'ü']),
        ('i', ['i', 'ı', 'İ']),
        ('o', ['o', 'ö']),
        ('s', ['s', 'ş']),
        ('c', ['c', 'ç']),
        ('g', ['g', 'ğ']),
    ]
    variants = set()
    
    def recurse(idx, current):
        if idx >= len(current):
            variants.add(current)
            return
        ch = current[idx]
        lower_ch = ch.lower()
        # Turkce vowel var mi?
        for orig, turkish in vowel_map:
            if lower_ch == orig:
                for t in turkish:
                    recurse(idx + 1, current[:idx] + t + current[idx+1:])
                break
        if idx < len(current):
            recurse(idx + 1, current)
    
    recurse(0, text)
    return list(variants)


def cari_bul_genis(cur, arama, grup_kodu=None):
    """Arama: sesli harf variantlariyla dene.
    Kullanici 'yuce' yazdiginda 'yüce' versiyonu da denenecek.
    Hem TICARI_UNVANI hem de CARIKODU sutunlarinda arar.
    grup_kodu verilirse sadece o gruba ait carileri getirir."""
    variants = expand_turkce_variants(arama.upper())
    results = set()
    for variant in variants:
        # GRUBA GORE FILTRELEME
        grup_filter = ""
        params = [variant]
        if grup_kodu:
            grup_filter = " AND GRUBU = ?"
            params.append(grup_kodu)

        # TICARI_UNVANI'nda ara
        cur.execute(
            f"SELECT BLKODU, CARIKODU, TICARI_UNVANI FROM CARI WHERE AKTIF = 1 AND TICARI_UNVANI CONTAINING ?{grup_filter}",
            tuple(params)
        )
        results.update(cur.fetchall())

        # CARIKODU'nda da ara (kod ile arama yapildiginda) - VARCHAR(8) oldugu icin sinirla
        variant_kisa = variant[:8]
        params_kod = [variant_kisa]
        if grup_kodu:
            params_kod.append(grup_kodu)
        cur.execute(
            f"SELECT BLKODU, CARIKODU, TICARI_UNVANI FROM CARI WHERE AKTIF = 1 AND CARIKODU CONTAINING ?{grup_filter}",
            tuple(params_kod)
        )
        results.update(cur.fetchall())
        if len(results) >= 50:
            break
    return list(results)[:50]  # max 50 sonuc
    """Arama: once tr_upper ile dene, sonra ascii ile.
    Kullanici 'yuce' yazdiginda tr_upper('yuce')='YUCE' bulamaz,
    tr_ascii('yuce')='YUCE' da bulamaz. O yuzden once tr_upper,
    sonra ascii, sonra da ikiyin türkçeleştirilmis versiyonu denenmeli.
    
    Aslinda: tr_upper('yuce')='YUCE', database='YÜCE' - farkli.
    Cozum: her iki versiyonu ayri ayri dene."""
    arama_tr = tr_upper(arama)       # yüce gıda -> YÜCE GIDA
    arama_ascii = tr_ascii(arama)    # yüce gıda -> YUCE GIDA
    
    # Her iki versiyonu ayri ayri ara
    cur.execute(
        "SELECT BLKODU, CARIKODU, TICARI_UNVANI FROM CARI WHERE AKTIF = 1 AND TICARI_UNVANI CONTAINING ?",
        (arama_tr,)
    )
    set1 = set(cur.fetchall())
    
    cur.execute(
        "SELECT BLKODU, CARIKODU, TICARI_UNVANI FROM CARI WHERE AKTIF = 1 AND TICARI_UNVANI CONTAINING ?",
        (arama_ascii,)
    )
    set2 = set(cur.fetchall())
    
    # Eger aynilikarsa tek arama yeter
    if arama_tr == arama_ascii:
        return list(set1)
    
    return list(set1 | set2)


def turkce_cevir(text):
    """Turkce karakterleri ASCII karsiliklarina cevir (dosya adi icin)."""
    if not text:
        return ""
    # I->I, Ğ->G, Ü->U, Ş->S, Ö->O, Ç->C, İ->I, ı->i, ğ->g, ü->u, ş->s, ö->o, ç->c
    tr_map = str.maketrans('ĞÜŞÖÇİığüşöç', 'GUSOCIigusoc')
    return text.translate(tr_map)


def tr_upper(text):
    """Turkce-dostu upper().
    Veritabani WIN1254 ile kayitli, 'ı' ASCII 'I' olarak tutulmus.
    Bu yuzden ı->I (ASCII) yapmaliyiz, ı->İ degil."""
    if not text:
        return ""
    # ı->I, oteki Turkce karakterler Python upper() ile
    TTR = {'ı': 'I', 'ğ': 'Ğ', 'ü': 'Ü', 'ö': 'Ö', 'ş': 'Ş', 'ç': 'Ç'}
    return ''.join(TTR.get(ch, ch.upper()) for ch in text)


def tr_ascii(text):
    """Turkce karakterleri ASCII karsiliklarina cevir (arama icin)."""
    if not text:
        return ""
    TASCII = {
        'İ': 'I', 'Ğ': 'G', 'Ü': 'U', 'Ş': 'S', 'Ö': 'O', 'Ç': 'C',
        'ı': 'I', 'ğ': 'G', 'ü': 'U', 'ş': 'S', 'ö': 'O', 'ç': 'C'
    }
    return ''.join(TASCII.get(ch, ch) for ch in tr_upper(text))


def raporu_olustur(cari_adi, bas_tarih, bit_tarih, grup_kodu=None, cari_blkodu=None):
    """Ana fonksiyon: cari ara, PDF olustur, dosya yolunu dondur.
    cari_blkodu verilirse (direct selection) arama yapmadan direkt kullanilir."""
    from fpdf import FPDF
    from fpdf.enums import XPos, YPos

    LOGO_PATH = '/home/aydin/.openclaw/workspace/misbeyaz_logo.png'
    KASE_PATH = '/home/aydin/.openclaw/workspace/kase.jpg'

    class MyPDF(FPDF):
        def footer(self):
            pass  # Footer'i manuel ekleyecegiz

        def draw_header(self, cf, today_str):
            header_y = 10
            self.set_draw_color(60, 60, 60)
            self.set_line_width(0.4)
            # Logo
            self.image(LOGO_PATH, x=12, y=header_y + 2, w=22)
            # Sirket bilgileri
            self.set_xy(37, header_y + 2)
            self.set_font(cf, 'B', 10)
            self.set_text_color(0, 0, 0)
            self.cell(120, 5, 'MİSBEYAZ SÜT GIDA SAN.VE TİC.A.Ş')
            self.ln(5)
            self.set_x(37)
            self.set_font(cf, '', 6)
            self.cell(120, 4, 'Yenikaraman Mah. 5. Aksu Sk. No:6 Osmangazi/Bursa')
            self.ln(4)
            self.set_x(37)
            self.cell(120, 4, 'Tel: 02242370057  |  muhasebe@misbeyaz.com  |  www.misbeyaz.com')
            # Tarih / Sayfa (sag)
            self.set_xy(155, header_y + 2)
            self.set_font(cf, '', 7)
            self.cell(43, 4, f'Tarih: {today_str}', align='R')
            self.ln(4)
            self.set_x(155)
            # Sayfa no - alias calsin
            self.cell(43, 4, f'Sayfa: {self.page_no()}/{{nb}}', align='R')
            self.ln(4)
            self.set_x(155)
            self.set_font(cf, '', 6)
            self.set_text_color(120, 120, 120)
            self.cell(43, 3, f'Olusturma: {datetime.now().strftime("%d.%m.%Y %H:%M")}', align='R')
            self.set_text_color(0, 0, 0)
            self.ln(6)

            # Bos alan + cizgi
            self.ln(4)
            self.set_draw_color(60, 60, 60)
            self.line(10, self.get_y(), 200, self.get_y())
            self.ln(6)

    fdb_mod = init_fdb()
    conn = connect_db(fdb_mod)
    cur = conn.cursor()

    # Direct selection (BLKODU known) - skip search
    if cari_blkodu:
        cur.execute('SELECT BLKODU, CARIKODU, TICARI_UNVANI FROM CARI WHERE BLKODU = ?', (cari_blkodu,))
        cari = cur.fetchone()
        if not cari:
            conn.close()
            return None, None, "Cari bulunamadi"
        c_bl, c_kod, c_unvan = cari
    else:
        # Cari bul (genis - hem turkce hem ascii)
        cariler = cari_bul_genis(cur, cari_adi, grup_kodu)
        if not cariler:
            conn.close()
            return None, None, "Cari bulunamadi"

        if len(cariler) == 1:
            c_bl, c_kod, c_unvan = cariler[0]
        else:
            conn.close()
            return None, cariler, f"Birden fazla eslesme: {len(cariler)}"

    # PDF olustur
    sql = """
    SELECT CH.TARIHI, CH.EVRAK_NO, CH.ISLEM_TURU, CH.ACIKLAMA, CH.KPB_BTUT, CH.KPB_ATUT,
    (SELECT FIRST 1 CS.VADESI FROM CEK_SENET CS, CEK_SENET_DT DT
     WHERE CS.BLKODU=DT.BLCSKODU AND DT.BAG_NO='CH' || CAST(CH.BLKODU AS VARCHAR(15))) as VADE,
    CH.BANKA_ADI as CS_BANKA
    FROM CARIHR CH
    WHERE CH.BLCRKODU = ? AND CH.SILINDI = 0
    AND CAST(CH.TARIHI AS DATE) BETWEEN ? AND ?
    ORDER BY CH.TARIHI, CH.KAYIT_TARIHI, CH.BLKODU
    """
    cur.execute(sql, (c_bl, bas_tarih, bit_tarih))
    rows = cur.fetchall()

    pdf = MyPDF()
    pdf.add_font('ArialTR', '', FONT_REGULAR, uni=True)
    pdf.add_font('ArialTR', 'B', FONT_BOLD, uni=True)
    pdf.alias_nb_pages()
    pdf.add_page()
    cf = 'ArialTR'
    today_str = datetime.now().strftime('%d.%m.%Y')

    # ===== HEADER =====
    pdf.draw_header(cf, today_str)

    # Cari Hesap Ekstresi basligi
    pdf.set_font(cf, 'B', 13)
    pdf.set_text_color(20, 20, 80)
    pdf.cell(0, 7, 'Cari Hesap Ekstresi', new_x=XPos.LMARGIN, new_y=YPos.NEXT, align='C')
    pdf.set_text_color(0, 0, 0)
    pdf.ln(3)

    # Cari bilgileri
    bas_g = datetime.strptime(bas_tarih, '%Y-%m-%d').strftime('%d.%m.%Y')
    bit_g = datetime.strptime(bit_tarih, '%Y-%m-%d').strftime('%d.%m.%Y')
    pdf.set_font(cf, 'B', 9)
    pdf.cell(0, 5, f'Firma: {c_unvan}', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(cf, '', 8)
    pdf.cell(0, 4, f'Cari Kodu: {c_kod}  |  Donem: {bas_g} - {bit_g}', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    # ===== TABLO =====
    pdf.set_x(15)  # Sol kenardan 15mm iceriden basla
    pdf.set_fill_color(230, 230, 240)
    pdf.set_font(cf, 'B', 8)
    # Toplam 180mm, sagdan da 15mm pay birakarak
    w = [18, 26, 82, 18, 18, 18]  # Toplam 180mm
    h_cols = ['Tarih', 'Belge No', 'Belge Tipi / Aciklam', 'Borc', 'Alacak', 'Bakiye']
    for i, h in enumerate(h_cols):
        pdf.cell(w[i], 8, h, 1, 0, 'C', fill=True)
    pdf.ln()

    # Satirlar
    pdf.set_font(cf, '', 7)
    tb, ta, bak = 0.0, 0.0, 0.0

    for r in rows:
        b = float(r[4] or 0)
        a = float(r[5] or 0)
        tb += b
        ta += a
        bak += (b - a)

        t_kod = str(r[2])
        evr = str(r[1] or '')
        acik_orj = str(r[3] or '').upper()
        pdf.set_x(15)
        v_date = r[6].strftime('%d.%m.%Y') if r[6] else ''
        cs_banka = str(r[7] or '')

        # Islem turu siniflandirma
        if t_kod == '9':
            acik = "Fatura"
        elif t_kod == '11' or 'POS' in acik_orj:
            acik = f"Pos - {acik_orj}"
        elif 'K.KARTI' in acik_orj or 'KREDI KARTI' in acik_orj or t_kod == '5':
            acik = f"Kredi Karti - {acik_orj}" if acik_orj and 'None' not in acik_orj else f"Kredi Karti{(' - ' + cs_banka) if cs_banka and cs_banka != 'None' else ''}"
        elif t_kod == '3' or 'DEKONT' in acik_orj:
            acik = f"Virman - {acik_orj}" if acik_orj and 'None' not in acik_orj else "Virman"
        elif t_kod == '2':
            acik = "Nakit"
        elif t_kod == '4':
            if cs_banka and cs_banka != 'None':
                acik = f"Dekont - {cs_banka} ({evr})"
            else:
                acik = f"Dekont - {evr}"
        elif t_kod == '7':
            acik = f"Cek - {v_date}" if v_date else "Cek"
        elif t_kod == '6':
            acik = f"Senet - {v_date}" if v_date else f"Kredi Karti - {acik_orj}"
        else:
            acik = acik_orj

        # Satir yazdir
        pdf.cell(w[0], 7, r[0].strftime('%d.%m.%Y'), 1, 0, 'C')
        pdf.cell(w[1], 7, ' ' + evr[:17], 1)
        pdf.cell(w[2], 7, ' ' + acik[:57], 1)
        pdf.cell(w[3], 7, f" {b:,.2f}", 1, 0, 'R')
        pdf.cell(w[4], 7, f" {a:,.2f}", 1, 0, 'R')
        pdf.cell(w[5], 7, f" {bak:,.2f}", 1, 1, 'R')

    # ===== OZET KUTUSU =====
    pdf.ln(5)
    pdf.set_x(15)
    pdf.set_font(cf, 'B', 9)
    pdf.set_fill_color(220, 220, 235)
    # Row 1: Toplam Borc
    pdf.cell(90, 7, ' Toplam Borc', 1, 0, 'L', fill=True)
    pdf.set_fill_color(255, 255, 255)
    pdf.cell(90, 7, f'{tb:,.2f}', 1, 0, 'R', fill=True)
    pdf.ln()
    # Row 2: Toplam Alacak
    pdf.set_x(15)
    pdf.set_fill_color(220, 220, 235)
    pdf.cell(90, 7, ' Toplam Alacak', 1, 0, 'L', fill=True)
    pdf.set_fill_color(255, 255, 255)
    pdf.cell(90, 7, f'{ta:,.2f}', 1, 0, 'R', fill=True)
    pdf.ln()
    # Row 3: Genel Bakiye
    pdf.set_x(15)
    pdf.set_fill_color(180, 180, 210)
    durum = " (Borc)" if bak > 0 else " (Alacak)"
    pdf.set_font(cf, 'B', 9)
    pdf.cell(90, 7, ' Genel Bakiye', 1, 0, 'L', fill=True)
    pdf.set_fill_color(180, 180, 210)
    pdf.cell(90, 7, f'{abs(bak):,.2f}{durum}', 1, 0, 'R', fill=True)
    pdf.ln()

    # ===== BANKA KUTUSU + KASE =====
    pdf.ln(5)
    # Sayfanin altina kucuk bir footer bilgisi + kase
    # Kase icin yer var mi?
    available_y = 297 - 10  # 10mm pay
    current_y = pdf.get_y()
    kase_space = 35  # kase height
    if current_y + kase_space > available_y:
        pdf.add_page()
        pdf.draw_header(cf, today_str)

    # Banka bilgisi kutusu (kase SOLUNDA, yani ortada)
    box_x = 15
    box_w = 140
    box_h = 24
    box_y = pdf.get_y()
    pdf.set_draw_color(30, 30, 100)
    pdf.set_line_width(0.6)
    pdf.rect(box_x, box_y, box_w, box_h)

    # Banka bilgileri (kutunun sol tarafindan baslayarak)
    pdf.set_xy(box_x + 4, box_y + 3)
    pdf.set_font(cf, 'B', 8)
    pdf.set_text_color(20, 20, 80)
    pdf.cell(box_w - 8, 5, 'MİSBEYAZ SUT GIDA SAN. VE TİC. A.S.')
    pdf.ln(5)
    pdf.set_x(box_x + 4)
    pdf.set_font(cf, '', 7)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(box_w - 8, 4, 'VAKIFLAR BANKASI  |  IBAN: TR18 0001 5001 5800 7309 9767 51')
    pdf.ln(4)
    pdf.set_x(box_x + 4)
    pdf.set_font(cf, '', 6)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(box_w - 8, 3, 'Osmangazi V.D. 622 087 4682')
    pdf.set_text_color(0, 0, 0)

    # Kaşe (banka kutusunun saginda, ortalanmis)
    kase_h = 30
    kase_w = 35
    kase_x = box_x + box_w + 5
    kase_y = box_y + (box_h - kase_h) / 2
    pdf.image(KASE_PATH, x=kase_x, y=kase_y, w=kase_w)

    # Dosya kaydet
    rt = datetime.now().strftime('%d.%m.%Y')
    fn = f"/tmp/{turkce_cevir(c_unvan.replace(' ', ''))[:7].upper()}{rt.replace(".","")}.pdf"
    pdf.output(fn)
    conn.close()
    return fn, None, None


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Kullanim: python3 ekstre.py <cari_adi> [bas_tarih GG.AA.YYYY] [bit_tarih GG.AA.YYYY]")
        sys.exit(1)

    cari_adi = sys.argv[1]
    bugun = datetime.now()
    grup_kodu = os.environ.get('CARI_GRUBU')  # Kullanici grubundan gelen filtre
    cari_blkodu = os.environ.get('CARI_BLKODU')     # Direct selection (BLKODU integer)

    if len(sys.argv) >= 3:
        bas_tarih = datetime.strptime(sys.argv[2], '%d.%m.%Y').strftime('%Y-%m-%d')
    else:
        bas_tarih = f"{bugun.year}-01-01"

    if len(sys.argv) >= 4:
        bit_tarih = datetime.strptime(sys.argv[3], '%d.%m.%Y').strftime('%Y-%m-%d')
    else:
        bit_tarih = bugun.strftime('%Y-%m-%d')

    pdf_yol, cariler, hata = raporu_olustur(cari_adi, bas_tarih, bit_tarih, grup_kodu, cari_blkodu)

    if pdf_yol:
        print(f"OK:{pdf_yol}")
        sys.exit(0)
    elif cariler:
        print(f"BIRDEN FAZLA ESLESME:")
        for i, c in enumerate(cariler, 1):
            print(f"[{i}] {c[1]} - {c[2]}")
        print(f"SEKIL:|{cari_adi}|{bas_tarih}|{bit_tarih}|{len(cariler)}")
        sys.exit(2)
    else:
        print(f"HATA: {hata}")
        sys.exit(1)

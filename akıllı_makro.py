import telebot
import sqlite3
import schedule
import time
from threading import Thread

TOKEN = "BURAYA_TOKEN_GELECEK"
bot = telebot.TeleBot(TOKEN)

# ==========================================
# VERİTABANI İŞLEMLERİ (SQLite)
# ==========================================
def veritabani_kur():
    """Veritabanını ve gerekli tabloları oluşturur."""
    conn = sqlite3.connect("asistan.db")
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS kullanicilar (
            kullanici_id INTEGER PRIMARY KEY,
            kalori INTEGER DEFAULT 0,
            protein INTEGER DEFAULT 0,
            karb INTEGER DEFAULT 0,
            yag INTEGER DEFAULT 0,
            omega3 INTEGER DEFAULT 0,
            d3k2 INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

def kullanici_getir_veya_olustur(kullanici_id):
    """Kullanıcı veritabanında yoksa ekler, varsa verilerini getirir.
       Not: SQL Injection riskine karşı parametreli sorgu (?) kullanılmıştır."""
    conn = sqlite3.connect("asistan.db")
    c = conn.cursor()
    c.execute("SELECT * FROM kullanicilar WHERE kullanici_id = ?", (kullanici_id,))
    kullanici = c.fetchone()
    
    if not kullanici:
        c.execute("INSERT INTO kullanicilar (kullanici_id) VALUES (?)", (kullanici_id,))
        conn.commit()
        kullanici = (kullanici_id, 0, 0, 0, 0, 0, 0)
    
    conn.close()
    return kullanici

def makro_guncelle(kullanici_id, kal, pro, karb, yag):
    """Kullanıcının makro değerlerini üzerine ekleyerek günceller."""
    conn = sqlite3.connect("asistan.db")
    c = conn.cursor()
    c.execute('''
        UPDATE kullanicilar 
        SET kalori = kalori + ?, protein = protein + ?, karb = karb + ?, yag = yag + ?
        WHERE kullanici_id = ?
    ''', (kal, pro, karb, yag, kullanici_id))
    conn.commit()
    conn.close()

def takviye_guncelle(kullanici_id, omega3_durum, d3k2_durum):
    """Takviye durumlarını günceller (1: Alındı, 0: Alınmadı)."""
    conn = sqlite3.connect("asistan.db")
    c = conn.cursor()
    c.execute("UPDATE kullanicilar SET omega3 = ?, d3k2 = ? WHERE kullanici_id = ?", 
              (omega3_durum, d3k2_durum, kullanici_id))
    conn.commit()
    conn.close()

# ==========================================
# TELEGRAM BOT KOMUTLARI
# ==========================================
@bot.message_handler(commands=['start'])
def karsilama(message):
    kullanici_getir_veya_olustur(message.chat.id)
    bot.reply_to(message, "🚀 Gelişmiş Asistan devrede! Verilerin güvenli bir şekilde veritabanında tutuluyor.\nKullanım: /ekle <kalori> <protein> <karb> <yağ>")

@bot.message_handler(commands=['ekle'])
def veri_ekle(message):
    try:
        degerler = message.text.split()[1:]
        if len(degerler) != 4:
            bot.reply_to(message, "Hata! Doğru kullanım: /ekle 500 40 50 15")
            return
        
        kal, pro, karb, yag = map(int, degerler)
        makro_guncelle(message.chat.id, kal, pro, karb, yag)
        bot.reply_to(message, f"✅ Kaydedildi! +{pro}g protein eklendi.")
    except ValueError:
        bot.reply_to(message, "Lütfen sadece sayısal değerler girin.")

@bot.message_handler(commands=['durum'])
def durum_raporu(message):
    veri = kullanici_getir_veya_olustur(message.chat.id)
    # veri tuple'ı: (id, kalori, protein, karb, yag, omega3, d3k2)
    omega = "✅" if veri[5] == 1 else "❌"
    d3k2 = "✅" if veri[6] == 1 else "❌"
    
    rapor = (
        f"📊 **Güncel Raporun**\n"
        f"Kalori: {veri[1]} kcal\n"
        f"Protein: {veri[2]}g\n"
        f"Karb: {veri[3]}g | Yağ: {veri[4]}g\n\n"
        f"💊 **Takviyeler**\n"
        f"Omega-3: {omega}\n"
        f"D3K2: {d3k2}"
    )
    bot.reply_to(message, rapor, parse_mode="Markdown")

@bot.message_handler(commands=['takviye'])
def takviye_isaretle(message):
    takviye_guncelle(message.chat.id, 1, 1) # İkisini de alındı (1) olarak işaretle
    bot.reply_to(message, "💊 Omega-3 ve D3K2 veritabanına 'alındı' olarak işlendi.")

# ==========================================
# ZAMANLANMIŞ GÖREVLER (ARKA PLAN)
# ==========================================
def hatirlatici_gonder():
    """Her akşam çalışan hatırlatıcı fonksiyonu."""
    conn = sqlite3.connect("asistan.db")
    c = conn.cursor()
    # Takviyelerinden herhangi birini almayan kullanıcıları bul
    c.execute("SELECT kullanici_id FROM kullanicilar WHERE omega3 = 0 OR d3k2 = 0")
    eksik_kullanicilar = c.fetchall()
    conn.close()

    for k in eksik_kullanicilar:
        try:
            bot.send_message(k[0], "🔔 Akşam oldu! Bugün Omega-3 veya D3K2 takviyelerini henüz almadın. Almayı unutma!")
        except:
            pass # Kullanıcı botu engellemiş olabilir

def zamanlayiciyi_calistir():
    """Arka planda zamanı kontrol eden döngü."""
    schedule.every().day.at("21:00").do(hatirlatici_gonder)
    while True:
        schedule.run_pending()
        time.sleep(1)

# ==========================================
# ANA ÇALIŞTIRMA BLOĞU
# ==========================================
if __name__ == "__main__":
    veritabani_kur()
    print("[SİSTEM] Veritabanı aktif.")
    
    # Zamanlayıcıyı ayrı bir thread (iş parçacığı) olarak başlat
    Thread(target=zamanlayiciyi_calistir, daemon=True).start()
    print("[SİSTEM] Otomatik hatırlatıcılar aktif.")
    
    print("[SİSTEM] Bot dinlemede...")
    bot.polling(none_stop=True)
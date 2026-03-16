# -*- coding: utf-8 -*-
import os
import logging
import asyncio
import json
import re
from datetime import datetime, timedelta
from typing import Optional, Tuple, List, Dict, Any
from contextlib import closing

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes
)
from telegram.constants import ParseMode
import aiohttp
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import SimpleConnectionPool

# ----------------------
# YAPILANDIRMA
# ----------------------
TOKEN = os.getenv("TELEGRAM_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "8419862392"))
LOG_CHANNEL_ID = int(os.getenv("LOG_CHANNEL_ID", "-1003617454138"))
DATABASE_URL = os.getenv("DATABASE_URL")

# Zorunlu kanallar (kullanıcı adı veya ID)
REQUIRED_CHANNELS = [
    "@bleakchecker",
    "@bleaksorgu",
    "@bleakyedek",
    "@bleakkanit"
]

# API listesi (sadece gerçek API'si olanlar)
APIS = {
    "adsoyad": "http://188.132.130.66:5000/adsoyad?adi={}&soyadi={}&il={}",
    "tc": "http://188.132.130.66:5000/tc?tc={}",
    "adres": "http://188.132.130.66:5000/adres?tc={}",
    "tcgsm": "http://188.132.130.66:5000/tc-gsm?tc={}",
    "gsmtc": "http://188.132.130.66:5000/gsm-tc?gsm={}",
    "isyeri": "http://188.132.130.66:5000/isyeri?tc={}",
    "sulale": "http://188.132.130.66:5000/sulale?tc={}",
    "kisi": "http://188.132.130.66:5000/sulale/kendisi?tc={}",
    "cocuk": "http://188.132.130.66:5000/sulale/cocuk?tc={}",
    "es": "http://188.132.130.66:5000/sulale/es?tc={}",
    "anne": "http://188.132.130.66:5000/sulale/anne?tc={}",
    "baba": "http://188.132.130.66:5000/sulale/baba?tc={}",
    "kardes": "http://188.132.130.66:5000/sulale/kardes?tc={}",
    "anneanne": "http://188.132.130.66:5000/sulale/anneanne?tc={}",
    "babanne": "http://188.132.130.66:5000/sulale/babanne?tc={}",
    "dede": "http://188.132.130.66:5000/sulale/dede?tc={}",
    "amcahala": "http://188.132.130.66:5000/sulale/amca-hala?tc={}",
    "dayiteyze": "http://188.132.130.66:5000/sulale/dayi-teyze?tc={}",
    "kuzen": "http://188.132.130.66:5000/sulale/kuzen?tc={}",
    "tumsulale": "http://188.132.130.66:5000/sulale/tumu?tc={}",
    "plaka": "http://188.132.130.66:5000/plaka?plaka={}",
    "plakaad": "http://188.132.130.66:5000/plaka-adsoyad?ad={}",
    "plakaadsoyad": "http://188.132.130.66:5000/plaka-adsoyad?ad={}&soyad={}",
    "serino_tc": "http://188.132.130.66:5000/serino?tc={}",
    "serino_ad": "http://188.132.130.66:5000/serino?ad={}",
    "serino_soyad": "http://188.132.130.66:5000/serino?soyad={}",
    "serino_no": "http://188.132.130.66:5000/serino?seri_no={}",
    "vergi_isim": "http://188.132.130.66:5000/vergi?isim={}",
    "vergi_daire": "http://188.132.130.66:5000/vergi?ilce={}&vergi_dairesi={}",
    "vergi_no": "http://188.132.130.66:5000/vergi?vergi_no={}",
    "ogretmen_ilce": "http://188.132.130.66:5000/ogretmen?ilce={}&limit=10",
    "ogretmen_ilbrans": "http://188.132.130.66:5000/ogretmen?il={}&brans={}",
    "ogretmen_isim": "http://188.132.130.66:5000/ogretmen?isim={}",
    "eczane_il": "http://188.132.130.66:5000/eczane?il={}",
    "eczane_ad": "http://188.132.130.66:5000/eczane?ad={}",
    "eczane_ilad": "http://188.132.130.66:5000/eczane?il={}&ad={}",
    "papara_no": "http://188.132.130.66:5000/papara?paparano={}",
    "papara_adsoyad": "http://188.132.130.66:5000/papara?ad={}&soyad={}",
    "papara_ad": "http://188.132.130.66:5000/papara?ad={}",
    "full_sorgu": "http://188.132.130.66:5000/ara?tip=sulale&tc={}"
}

# ----------------------
# TÜM KOMUTLARIN METADATASI
# ----------------------
COMMANDS = [
    # TC Sorguları
    {"name": "tc", "category": "🇹🇷 TC", "params": ["tc"], "free": True, "api": "tc", "desc": "T.C. kimlik numarası ile temel bilgi sorgulama"},
    {"name": "tcpro", "category": "🇹🇷 TC", "params": ["tc"], "free": False, "api": None, "desc": "T.C. ile profesyonel (detaylı) sorgu"},
    {"name": "tcgsm", "category": "🇹🇷 TC", "params": ["tc"], "free": False, "api": "tcgsm", "desc": "T.C. ile GSM numaralarını getir"},
    {"name": "tcadres", "category": "🇹🇷 TC", "params": ["tc"], "free": False, "api": "adres", "desc": "T.C. ile adres sorgula"},
    # GSM Sorguları
    {"name": "gsm", "category": "📱 GSM", "params": ["gsm"], "free": False, "api": None, "desc": "GSM numarası detayları"},
    {"name": "gsmtc", "category": "📱 GSM", "params": ["gsm"], "free": False, "api": "gsmtc", "desc": "GSM'den T.C. bul"},
    {"name": "operator", "category": "📱 GSM", "params": ["gsm"], "free": False, "api": None, "desc": "GSM operatör bilgisi"},
    {"name": "imei", "category": "📱 GSM", "params": ["imei"], "free": False, "api": None, "desc": "IMEI numarası sorgula"},
    # Ad Soyad
    {"name": "adsoyad", "category": "👤 Ad Soyad", "params": ["ad", "soyad"], "free": True, "api": "adsoyad", "desc": "Ad ve soyad ile sorgu (il eklenebilir)"},
    {"name": "adsoyadil", "category": "👤 Ad Soyad", "params": ["ad", "soyad", "il"], "free": True, "api": "adsoyad", "desc": "Ad, soyad ve il ile sorgu"},
    {"name": "adil", "category": "👤 Ad Soyad", "params": ["ad", "il"], "free": False, "api": None, "desc": "Ad ve il ile kişi ara"},
    {"name": "soyadil", "category": "👤 Ad Soyad", "params": ["soyad", "il"], "free": False, "api": None, "desc": "Soyad ve il ile kişi ara"},
    # Aile / Sülale
    {"name": "aile", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": True, "api": None, "desc": "Aile bilgileri (temel)"},
    {"name": "sulale", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": True, "api": "sulale", "desc": "Sülale sorgula"},
    {"name": "anne", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": False, "api": "anne", "desc": "Anne bilgileri"},
    {"name": "baba", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": False, "api": "baba", "desc": "Baba bilgileri"},
    {"name": "kardes", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": False, "api": "kardes", "desc": "Kardeşler"},
    {"name": "cocuk", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": False, "api": "cocuk", "desc": "Çocuklar"},
    {"name": "kuzen", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": False, "api": "kuzen", "desc": "Kuzenler"},
    {"name": "anneanne", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": False, "api": "anneanne", "desc": "Anneanne"},
    {"name": "babanne", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": False, "api": "babanne", "desc": "Babanne"},
    {"name": "dede", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": False, "api": "dede", "desc": "Dede"},
    {"name": "amcahala", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": False, "api": "amcahala", "desc": "Amca ve Hala"},
    {"name": "dayiteyze", "category": "👨‍👩‍👧‍👦 Aile", "params": ["tc"], "free": False, "api": "dayiteyze", "desc": "Dayı ve Teyze"},
    # Plaka
    {"name": "plaka", "category": "🚗 Plaka", "params": ["plaka"], "free": False, "api": "plaka", "desc": "Plaka sorgula"},
    {"name": "plakaad", "category": "🚗 Plaka", "params": ["ad"], "free": False, "api": "plakaad", "desc": "Ada göre plaka bul"},
    {"name": "plakaadsoyad", "category": "🚗 Plaka", "params": ["ad", "soyad"], "free": False, "api": "plakaadsoyad", "desc": "Ad soyad ile plaka"},
    {"name": "plakaborc", "category": "🚗 Plaka", "params": ["plaka"], "free": False, "api": None, "desc": "Plaka borç sorgula"},
    # Tapu / Adres
    {"name": "tapu", "category": "🏠 Tapu", "params": ["tc"], "free": False, "api": None, "desc": "Tapu kaydı sorgula"},
    {"name": "adres", "category": "🏠 Tapu", "params": ["tc"], "free": False, "api": "adres", "desc": "Adres sorgula"},
    {"name": "parsel", "category": "🏠 Tapu", "params": ["il", "ilce", "mahalle", "ada", "parsel"], "free": False, "api": None, "desc": "Tapu parsel sorgu"},
    # Vergi / Şirket
    {"name": "vergi", "category": "💼 Vergi", "params": ["vergi_no"], "free": False, "api": "vergi_no", "desc": "Vergi numarası sorgula"},
    {"name": "isyeri", "category": "💼 Vergi", "params": ["tc"], "free": False, "api": "isyeri", "desc": "İşyeri bilgileri"},
    {"name": "sirket", "category": "💼 Vergi", "params": ["sirket_adi"], "free": False, "api": None, "desc": "Şirket bilgileri"},
    # Eğitim
    {"name": "ogretmen", "category": "🎓 Eğitim", "params": ["isim"], "free": False, "api": "ogretmen_isim", "desc": "Öğretmen sorgula"},
    {"name": "universite", "category": "🎓 Eğitim", "params": ["tc"], "free": False, "api": None, "desc": "Üniversite bilgileri"},
    {"name": "eokul", "category": "🎓 Eğitim", "params": ["tc"], "free": False, "api": None, "desc": "E-okul bilgileri"},
    # Sağlık
    {"name": "muayene", "category": "⚕️ Sağlık", "params": ["tc"], "free": False, "api": None, "desc": "Muayene kayıtları"},
    {"name": "asi", "category": "⚕️ Sağlık", "params": ["tc"], "free": False, "api": None, "desc": "Aşı bilgileri"},
    # Sosyal Medya
    {"name": "instagram", "category": "📱 Sosyal Medya", "params": ["kullanici"], "free": False, "api": None, "desc": "Instagram sızma (VIP)"},
    {"name": "whatsapp", "category": "📱 Sosyal Medya", "params": ["gsm"], "free": False, "api": None, "desc": "WhatsApp sızma (VIP)"},
    # Araçlar
    {"name": "ip", "category": "🛠️ Araçlar", "params": ["ip"], "free": False, "api": None, "desc": "IP adresi sorgula"},
    {"name": "proxy", "category": "🛠️ Araçlar", "params": [], "free": False, "api": None, "desc": "Proxy listesi"},
    {"name": "iban", "category": "🛠️ Araçlar", "params": ["iban"], "free": False, "api": None, "desc": "IBAN sorgula"},
    # Diğer
    {"name": "yas", "category": "🌟 Diğer", "params": ["tc"], "free": False, "api": None, "desc": "Yaş sorgula"},
    {"name": "burc", "category": "🌟 Diğer", "params": ["tc"], "free": False, "api": None, "desc": "Burç sorgula"},
    {"name": "askerlik", "category": "🌟 Diğer", "params": ["tc"], "free": False, "api": None, "desc": "Askerlik durumu"},
]

# Kategorileri benzersiz olarak al
CATEGORIES = sorted(set(cmd["category"] for cmd in COMMANDS))

# Loglama
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ----------------------
# VERİTABANI BAĞLANTI HAVUZU
# ----------------------
class Database:
    def __init__(self, dsn):
        self.dsn = dsn
        self.pool = None

    async def init_pool(self):
        loop = asyncio.get_event_loop()
        self.pool = await loop.run_in_executor(None, lambda: SimpleConnectionPool(1, 20, dsn=self.dsn))
        await self.create_tables()

    async def create_tables(self):
        async with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        user_id BIGINT PRIMARY KEY,
                        role TEXT DEFAULT 'free',
                        vip_until TIMESTAMP,
                        admin_until TIMESTAMP,
                        joined_channels BOOLEAN DEFAULT FALSE,
                        last_check TIMESTAMP
                    )
                """)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS pending_actions (
                        id SERIAL PRIMARY KEY,
                        admin_id BIGINT,
                        target_id BIGINT,
                        action TEXT,
                        created_at TIMESTAMP DEFAULT NOW()
                    )
                """)
                conn.commit()

    def get_connection(self):
        return closing(self.pool.getconn())

    async def get_user(self, user_id: int) -> Optional[Dict]:
        async with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
                return cur.fetchone()

    async def update_user(self, user_id: int, **kwargs):
        async with self.get_connection() as conn:
            with conn.cursor() as cur:
                fields = ", ".join(f"{k} = %s" for k in kwargs)
                values = list(kwargs.values()) + [user_id]
                cur.execute(f"UPDATE users SET {fields} WHERE user_id = %s", values)
                if cur.rowcount == 0:
                    placeholders = ", ".join(["%s"] * (len(kwargs) + 1))
                    keys = ["user_id"] + list(kwargs.keys())
                    values = [user_id] + list(kwargs.values())
                    cur.execute(f"INSERT INTO users ({', '.join(keys)}) VALUES ({placeholders})", values)
                conn.commit()

    async def add_pending(self, admin_id: int, target_id: int, action: str):
        async with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO pending_actions (admin_id, target_id, action) VALUES (%s, %s, %s) RETURNING id",
                    (admin_id, target_id, action)
                )
                pending_id = cur.fetchone()[0]
                conn.commit()
                return pending_id

    async def get_pending(self, pending_id: int) -> Optional[Dict]:
        async with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM pending_actions WHERE id = %s", (pending_id,))
                return cur.fetchone()

    async def delete_pending(self, pending_id: int):
        async with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM pending_actions WHERE id = %s", (pending_id,))
                conn.commit()

db = Database(DATABASE_URL)

# ----------------------
# YARDIMCI FONKSİYONLAR
# ----------------------
async def check_channel_membership(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Kullanıcının tüm zorunlu kanallara üye olup olmadığını kontrol eder."""
    for channel in REQUIRED_CHANNELS:
        try:
            member = await context.bot.get_chat_member(chat_id=channel, user_id=user_id)
            if member.status in ['left', 'kicked']:
                return False
        except Exception as e:
            logger.error(f"Kanal kontrol hatası {channel}: {e}")
            return False
    return True

async def ensure_channels(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Kanal kontrolü yapar, katılmamışsa butonlu mesaj gönderir ve False döndürür."""
    user_id = update.effective_user.id
    if await check_channel_membership(user_id, context):
        # Kullanıcının joined_channels durumunu güncelle
        await db.update_user(user_id, joined_channels=True, last_check=datetime.now())
        return True
    else:
        # Kanal listesini butonlarla göster
        keyboard = []
        for channel in REQUIRED_CHANNELS:
            keyboard.append([InlineKeyboardButton(f"📢 {channel}", url=f"https://t.me/{channel.lstrip('@')}")])
        keyboard.append([InlineKeyboardButton("✅ Kontrol Et", callback_data="check_channels")])
        await update.effective_message.reply_text(
            "🚫 Botu kullanabilmek için aşağıdaki kanallara katılmanız gerekiyor:\n\n"
            "Katıldıktan sonra 'Kontrol Et' butonuna tıklayın.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return False

def parse_user_input(text: str) -> Tuple[Optional[int], Optional[str]]:
    """Kullanıcı adı veya ID'den user_id ve mention döndürür."""
    text = text.strip()
    if text.isdigit():
        return int(text), None
    elif text.startswith('@'):
        return None, text[1:]
    else:
        return None, text

async def get_user_id_from_username(context: ContextTypes.DEFAULT_TYPE, username: str) -> Optional[int]:
    """Kullanıcı adından user_id bulmaya çalışır."""
    try:
        chat = await context.bot.get_chat(f"@{username}")
        return chat.id
    except:
        return None

def parse_date(date_str: str) -> Optional[datetime]:
    """Tarih stringini datetime'a çevirir (GG.AA.YYYY veya YYYY-AA-GG)."""
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(date_str, fmt)
        except:
            pass
    return None

async def query_api(url: str) -> dict | list:
    """API'ye GET isteği yapar, JSON veya raw metin döndürür."""
    timeout = aiohttp.ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        try:
            async with session.get(url) as resp:
                text = await resp.text(encoding='utf-8')
                try:
                    return json.loads(text)
                except:
                    return {"raw": text}
        except Exception as e:
            logger.exception(f"API hatası: {url}")
            return {"error": str(e)}

def build_plain_text(data) -> str:
    """API yanıtını okunabilir metne dönüştürür."""
    if isinstance(data, dict):
        if 'data' in data:
            data = data['data']
        if isinstance(data, dict):
            return '\n'.join(f"• {k}: {v}" for k, v in data.items())
        if isinstance(data, list):
            lines = []
            for i, item in enumerate(data, 1):
                if isinstance(item, dict):
                    lines.append(f"── Sonuç {i} ──")
                    lines.extend(f"• {k}: {v}" for k, v in item.items())
                else:
                    lines.append(str(item))
            return '\n'.join(lines)
        return json.dumps(data, ensure_ascii=False, indent=2)
    elif isinstance(data, list):
        return build_plain_text({"data": data})
    return str(data)

def is_user_vip(user: dict) -> bool:
    if not user:
        return False
    role = user.get('role')
    if role == 'vip':
        until = user.get('vip_until')
        if until is None or until > datetime.now():
            return True
    return role in ('admin', 'owner')

def is_user_admin(user: dict) -> bool:
    if not user:
        return False
    role = user.get('role')
    if role == 'admin':
        until = user.get('admin_until')
        if until is None or until > datetime.now():
            return True
    return role == 'owner'

def is_user_owner(user: dict) -> bool:
    return user and user.get('role') == 'owner'

# ----------------------
# KOMUT HANDLERLARI
# ----------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await db.update_user(user.id, last_check=datetime.now())
    
    # Kanal kontrolü
    if not await ensure_channels(update, context):
        return
    
    text = (
        f"👋 Merhaba {user.first_name}!\n"
        "Ben **MısırTaht Sorgu Botu**.\n\n"
        "🔍 **Ne Yapabilirim?**\n"
        "• 100'den fazla sorgu türü\n"
        "• TC, GSM, Adres, Tapu, Aile, Sülale, Plaka, Vergi ve daha fazlası.\n"
        "• Sonuçları her zaman .txt dosyası olarak iletirim.\n\n"
        "bot developer by @bleakds\n\n"
        "Aşağıdan bir kategori seçerek başlayabilirsiniz."
    )
    keyboard = [
        [InlineKeyboardButton("📚 Komut Kategorileri", callback_data="main_menu")],
        [InlineKeyboardButton("ℹ️ Hakkında", callback_data="about")],
        [InlineKeyboardButton("🛒 Satın Al", url="https://t.me/cenkbarlas0")]
    ]
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=InlineKeyboardMarkup(keyboard))

async def komutlar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await ensure_channels(update, context):
        return
    await show_category_menu(update.effective_message)

async def show_category_menu(message, edit=False):
    """Kategori menüsünü gösterir."""
    keyboard = []
    row = []
    for i, cat in enumerate(CATEGORIES):
        row.append(InlineKeyboardButton(cat, callback_data=f"cat_{cat}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("🔙 Ana Menü", callback_data="main_menu")])
    if edit:
        await message.edit_text("🔍 **KOMUT KATEGORİLERİ**\n\nAşağıdaki butonlardan bir kategori seçin:", parse_mode=ParseMode.MARKDOWN, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await message.reply_text("🔍 **KOMUT KATEGORİLERİ**\n\nAşağıdaki butonlardan bir kategori seçin:", parse_mode=ParseMode.MARKDOWN, reply_markup=InlineKeyboardMarkup(keyboard))

async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await ensure_channels(update, context):
        return
    text = (
        "ℹ️ **MısırTaht Sorgu Botu**\n\n"
        "• Gelişmiş sorgulama araçları\n"
        "• VIP üyelik sistemi\n"
        "• Anlık güncellemeler\n\n"
        "📢 **Resmi Kanallar:**\n" +
        '\n'.join(f"• {ch}" for ch in REQUIRED_CHANNELS) +
        "\n\n👨‍💻 Developer: @bleakds"
    )
    keyboard = [[InlineKeyboardButton("🔙 Ana Menü", callback_data="main_menu")]]
    await update.effective_message.reply_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=InlineKeyboardMarkup(keyboard))

async def yetkilikomut(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = await db.get_user(user_id)
    if not user or not (is_user_admin(user) or is_user_owner(user)):
        await update.message.reply_text("❌ Bu komutu kullanma yetkiniz yok.")
        return
    
    text = "**👑 Yetkili Komutları**\n\n"
    if is_user_owner(user):
        text += "**Owner:**\n"
        text += "/adminekle <kullanıcı> <tarih> - Admin ekle\n"
        text += "/adminsil <kullanıcı> - Admin sil\n"
        text += "/vipver <kullanıcı> <tarih> - VIP ver\n"
        text += "/vipsil <kullanıcı> - VIP sil (onaylı)\n"
    if is_user_admin(user):
        text += "**Admin:**\n"
        text += "/vipver <kullanıcı> <tarih> - VIP ver\n"
        text += "/vipsil <kullanıcı> - VIP sil (owner onayı gerekir)\n"
    text += "\n🔹 Not: Tarih formatı: GG.AA.YYYY veya YYYY-AA-GG"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)

async def profil(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = await db.get_user(user_id)
    if not user:
        role = "free"
        vip_until = None
    else:
        role = user['role']
        vip_until = user.get('vip_until')
        admin_until = user.get('admin_until')
    
    text = f"**Profil Bilgileri**\n\nID: `{user_id}`\nRol: **{role}**"
    if vip_until:
        text += f"\nVIP Bitiş: {vip_until.strftime('%d.%m.%Y')}"
    if admin_until:
        text += f"\nAdmin Bitiş: {admin_until.strftime('%d.%m.%Y')}"
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)

# Admin komutları
async def adminekle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = await db.get_user(user_id)
    if not is_user_owner(user):
        await update.message.reply_text("❌ Bu komutu sadece owner kullanabilir.")
        return
    
    args = context.args
    if len(args) < 2:
        await update.message.reply_text("Kullanım: /adminekle <kullanıcı_adı/ID> <tarih> (örn: 2026-12-31)")
        return
    
    target_input = args[0]
    date_str = args[1]
    until = parse_date(date_str)
    if not until:
        await update.message.reply_text("❌ Geçersiz tarih formatı. GG.AA.YYYY veya YYYY-AA-GG kullanın.")
        return
    
    target_id, username = parse_user_input(target_input)
    if target_id is None and username:
        target_id = await get_user_id_from_username(context, username)
        if not target_id:
            await update.message.reply_text("❌ Kullanıcı bulunamadı.")
            return
    
    await db.update_user(target_id, role='admin', admin_until=until)
    await update.message.reply_text(f"✅ {target_id} ID'li kullanıcıya admin yetkisi verildi (bitiş: {until.strftime('%d.%m.%Y')}).")
    # Log kanalına bildir
    await context.bot.send_message(LOG_CHANNEL_ID, f"👤 Owner {user_id} admin yetkisi verdi:\nHedef: {target_id}\nBitiş: {until}")

async def adminsil(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = await db.get_user(user_id)
    if not is_user_owner(user):
        await update.message.reply_text("❌ Bu komutu sadece owner kullanabilir.")
        return
    
    args = context.args
    if not args:
        await update.message.reply_text("Kullanım: /adminsil <kullanıcı_adı/ID>")
        return
    
    target_input = args[0]
    target_id, username = parse_user_input(target_input)
    if target_id is None and username:
        target_id = await get_user_id_from_username(context, username)
        if not target_id:
            await update.message.reply_text("❌ Kullanıcı bulunamadı.")
            return
    
    await db.update_user(target_id, role='free', admin_until=None)
    await update.message.reply_text(f"✅ {target_id} ID'li kullanıcının admin yetkisi alındı.")
    await context.bot.send_message(LOG_CHANNEL_ID, f"👤 Owner {user_id} admin yetkisini aldı: {target_id}")

async def vipver(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = await db.get_user(user_id)
    if not (is_user_admin(user) or is_user_owner(user)):
        await update.message.reply_text("❌ Bu komutu kullanma yetkiniz yok.")
        return
    
    args = context.args
    if len(args) < 2:
        await update.message.reply_text("Kullanım: /vipver <kullanıcı_adı/ID> <tarih> (örn: 2026-12-31)")
        return
    
    target_input = args[0]
    date_str = args[1]
    until = parse_date(date_str)
    if not until:
        await update.message.reply_text("❌ Geçersiz tarih formatı. GG.AA.YYYY veya YYYY-AA-GG kullanın.")
        return
    
    target_id, username = parse_user_input(target_input)
    if target_id is None and username:
        target_id = await get_user_id_from_username(context, username)
        if not target_id:
            await update.message.reply_text("❌ Kullanıcı bulunamadı.")
            return
    
    await db.update_user(target_id, role='vip', vip_until=until)
    await update.message.reply_text(f"✅ {target_id} ID'li kullanıcıya VIP verildi (bitiş: {until.strftime('%d.%m.%Y')}).")
    await context.bot.send_message(LOG_CHANNEL_ID, f"👤 {user_id} VIP verdi: {target_id} (bitiş: {until})")

async def vipsil(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = await db.get_user(user_id)
    if not (is_user_admin(user) or is_user_owner(user)):
        await update.message.reply_text("❌ Bu komutu kullanma yetkiniz yok.")
        return
    
    args = context.args
    if not args:
        await update.message.reply_text("Kullanım: /vipsil <kullanıcı_adı/ID>")
        return
    
    target_input = args[0]
    target_id, username = parse_user_input(target_input)
    if target_id is None and username:
        target_id = await get_user_id_from_username(context, username)
        if not target_id:
            await update.message.reply_text("❌ Kullanıcı bulunamadı.")
            return
    
    # Eğer owner ise direkt sil
    if is_user_owner(user):
        await db.update_user(target_id, role='free', vip_until=None)
        await update.message.reply_text(f"✅ {target_id} ID'li kullanıcının VIP üyeliği alındı.")
        await context.bot.send_message(LOG_CHANNEL_ID, f"👤 Owner {user_id} VIP sildi: {target_id}")
        return
    
    # Admin ise onay kuyruğuna ekle
    pending_id = await db.add_pending(user_id, target_id, 'remove_vip')
    # Log kanalına onay mesajı gönder
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Onayla", callback_data=f"approve_{pending_id}"),
            InlineKeyboardButton("❌ Reddet", callback_data=f"reject_{pending_id}")
        ]
    ])
    await context.bot.send_message(
        LOG_CHANNEL_ID,
        f"🆕 **VIP Silme Talebi**\nAdmin: {user_id}\nHedef: {target_id}\nOnaylıyor musunuz?",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=keyboard
    )
    await update.message.reply_text("✅ Silme talebi owner'a iletildi. Onaylandığında işlem gerçekleşecek.")

async def approve_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    if data.startswith("approve_"):
        pending_id = int(data.split('_')[1])
    elif data.startswith("reject_"):
        pending_id = int(data.split('_')[1])
    else:
        return
    
    user_id = query.from_user.id
    user = await db.get_user(user_id)
    if not is_user_owner(user):
        await query.edit_message_text("❌ Bu işlem için yetkiniz yok.")
        return
    
    pending = await db.get_pending(pending_id)
    if not pending:
        await query.edit_message_text("❌ Talep bulunamadı veya daha önce işlem görmüş.")
        return
    
    if data.startswith("approve_"):
        # İşlemi onayla
        target_id = pending['target_id']
        await db.update_user(target_id, role='free', vip_until=None)
        await db.delete_pending(pending_id)
        await query.edit_message_text(f"✅ {target_id} ID'li kullanıcının VIP üyeliği silindi.")
        # Admin'e bildir
        try:
            await context.bot.send_message(pending['admin_id'], f"✅ {target_id} ID'li kullanıcının VIP silme talebiniz onaylandı.")
        except:
            pass
    else:
        # Reddet
        await db.delete_pending(pending_id)
        await query.edit_message_text(f"❌ Talep reddedildi.")
        try:
            await context.bot.send_message(pending['admin_id'], f"❌ {pending['target_id']} ID'li kullanıcının VIP silme talebiniz reddedildi.")
        except:
            pass

async def check_channels_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    if await check_channel_membership(user_id, context):
        await db.update_user(user_id, joined_channels=True, last_check=datetime.now())
        await query.edit_message_text("✅ Kanallara katılımınız doğrulandı! Artık botu kullanabilirsiniz.\n/start ile ana menüye dönün.")
    else:
        await query.edit_message_text("❌ Hala bazı kanallara katılmamışsınız. Lütfen tüm kanallara katılıp tekrar 'Kontrol Et' butonuna tıklayın.")

async def main_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await start(update, context)  # start fonksiyonunu çağır ama mesajı düzenle? Aslında start mesajı gönderir. Ama burada ana menü butonu için özel mesaj gönderebiliriz.
    # Daha iyisi: Ana menü mesajını göster
    user = update.effective_user
    text = (
        f"👋 Merhaba {user.first_name}!\n"
        "Ben **MısırTaht Sorgu Botu**.\n\n"
        "🔍 **Ne Yapabilirim?**\n"
        "• 100'den fazla sorgu türü\n"
        "• TC, GSM, Adres, Tapu, Aile, Sülale, Plaka, Vergi ve daha fazlası.\n"
        "• Sonuçları her zaman .txt dosyası olarak iletirim.\n\n"
        "bot developer by @bleakds\n\n"
        "Aşağıdan bir kategori seçerek başlayabilirsiniz."
    )
    keyboard = [
        [InlineKeyboardButton("📚 Komut Kategorileri", callback_data="main_menu")],
        [InlineKeyboardButton("ℹ️ Hakkında", callback_data="about")],
        [InlineKeyboardButton("🛒 Satın Al", url="https://t.me/cenkbarlas0")]
    ]
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=InlineKeyboardMarkup(keyboard))

async def about_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await about(update, context)

async def category_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    cat = query.data[4:]  # "cat_" sonrası
    commands_in_cat = [cmd for cmd in COMMANDS if cmd['category'] == cat]
    if not commands_in_cat:
        await query.edit_message_text("Bu kategoride komut bulunamadı.")
        return
    
    text = f"**{cat} Komutları**\n\n"
    for cmd in commands_in_cat:
        params = ' '.join([f"<{p}>" for p in cmd['params']])
        text += f"➤ `/{cmd['name']} {params}`\n   _ {cmd['desc']} _\n"
    text += "\nKomutları kullanmak için yazmanız yeterli."
    keyboard = [[InlineKeyboardButton("🔙 Kategorilere Dön", callback_data="back_to_categories")]]
    await query.edit_message_text(text, parse_mode=ParseMode.MARKDOWN, reply_markup=InlineKeyboardMarkup(keyboard))

async def back_to_categories_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await show_category_menu(query.message, edit=True)

# Sorgu komutları için tek handler
async def query_command_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tüm /komut isteklerini işler."""
    if not await ensure_channels(update, context):
        return
    
    user_id = update.effective_user.id
    user = await db.get_user(user_id)
    if not user:
        user = {'role': 'free', 'vip_until': None}
    
    command = update.message.text.split()[0][1:].lower()  # /tc gibi
    args = update.message.text.split()[1:]
    
    # Komut metadata'sını bul
    cmd_meta = next((c for c in COMMANDS if c['name'] == command), None)
    if not cmd_meta:
        await update.message.reply_text("❌ Bilinmeyen komut. /komutlar ile listeye bakın.")
        return
    
    # Parametre sayısını kontrol et
    if len(args) < len(cmd_meta['params']):
        params_str = ' '.join([f"<{p}>" for p in cmd_meta['params']])
        await update.message.reply_text(f"❌ Eksik parametre. Kullanım: `/{command} {params_str}`", parse_mode=ParseMode.MARKDOWN)
        return
    
    # Yetki kontrolü (ücretsiz mi, VIP mi)
    if not cmd_meta['free'] and not is_user_vip(user):
        await update.message.reply_text(
            "❌ Bu komut VIP üyelere özeldir. Satın almak için @cenkbarlas0 ile iletişime geçin.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🛒 Satın Al", url="https://t.me/cenkbarlas0")]])
        )
        return
    
    # API var mı kontrol et
    api_key = cmd_meta.get('api')
    if api_key and api_key in APIS:
        # API'yi çağır
        url_template = APIS[api_key]
        # Parametreleri yerleştir
        try:
            url = url_template.format(*args)
        except Exception as e:
            await update.message.reply_text(f"❌ URL oluşturma hatası: {e}")
            return
        
        # Sorgu mesajı gönder
        wait_msg = await update.message.reply_text("🔄 Sorgulanıyor, lütfen bekleyin...")
        try:
            result = await query_api(url)
        except Exception as e:
            await wait_msg.delete()
            await update.message.reply_text(f"🚨 API hatası: {e}")
            return
        
        await wait_msg.delete()
        
        # Sonucu dosyaya yaz
        plain = build_plain_text(result)
        filename = f"{command}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(plain)
        
        # Dosyayı gönder
        with open(filename, 'rb') as f:
            await update.message.reply_document(document=f, filename=filename, caption=f"📄 {command} sonucu")
        os.remove(filename)
    else:
        # API yoksa VIP mesajı (zaten yetki kontrolünden geçtiyse)
        if is_user_vip(user):
            await update.message.reply_text("🔧 Bu sorgu için API henüz eklenmemiş. Yakında aktif olacak.")
        else:
            # Buraya düşmemeli ama yine de
            await update.message.reply_text("❌ Bu komut VIP üyelere özeldir.")

# ----------------------
# ANA FONKSİYON
# ----------------------
async def post_init(application):
    await db.init_pool()
    logger.info("Veritabanı bağlantısı kuruldu.")

def main():
    application = ApplicationBuilder().token(TOKEN).post_init(post_init).build()
    
    # Handler'lar
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("komutlar", komutlar))
    application.add_handler(CommandHandler("yetkilikomut", yetkilikomut))
    application.add_handler(CommandHandler("profil", profil))
    application.add_handler(CommandHandler("adminekle", adminekle))
    application.add_handler(CommandHandler("adminsil", adminsil))
    application.add_handler(CommandHandler("vipver", vipver))
    application.add_handler(CommandHandler("vipsil", vipsil))
    
    # Callback handler'lar
    application.add_handler(CallbackQueryHandler(check_channels_callback, pattern="^check_channels$"))
    application.add_handler(CallbackQueryHandler(main_menu_callback, pattern="^main_menu$"))
    application.add_handler(CallbackQueryHandler(about_callback, pattern="^about$"))
    application.add_handler(CallbackQueryHandler(category_callback, pattern="^cat_"))
    application.add_handler(CallbackQueryHandler(back_to_categories_callback, pattern="^back_to_categories$"))
    application.add_handler(CallbackQueryHandler(approve_callback, pattern="^(approve_|reject_)"))
    
    # Tüm komutları yakalamak için (özel komutlar için)
    application.add_handler(MessageHandler(filters.COMMAND, query_command_handler))
    
    logger.info("Bot başlatılıyor...")
    application.run_polling()

if __name__ == "__main__":
    main()
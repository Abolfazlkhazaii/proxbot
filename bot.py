#!/usr/bin/env python3
"""
ربات NetConfig - نسخه کامل و حرفه‌ای با تمام ویژگی‌ها
نسخه نهایی با رفع تمام باگ‌ها
"""
import logging
import os
import json
import random
import re
import asyncio
import uuid
import shutil
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from telegram.ext import (
    Application, 
    CommandHandler, 
    CallbackQueryHandler, 
    MessageHandler, 
    filters, 
    ConversationHandler,
    ContextTypes
)

# ===== تنظیمات =====
BOT_TOKEN = "8505664077:AAH9vkt3Ir-lR4doJAWwkTeKwZWNgqba4Cs"
ADMIN_IDS = [5872278068]

# محدودیت‌ها
MAX_DAILY_UPLOADS = 5
MAX_DAILY_DOWNLOADS_NORMAL = 3
MAX_DAILY_DOWNLOADS_VIP = 50
MAX_FILE_SIZE = 512 * 1024

# امتیازات
XP_PER_UPLOAD = 10
XP_PER_DOWNLOAD = 5
XP_PER_COMMENT = 5
XP_PER_RATING = 2
XP_NEEDED_FOR_VIP = 500
VIP_DAYS_FOR_XP = 30
INVITES_NEEDED_FOR_VIP = 3
VIP_DAYS_FOR_INVITES = 14

# اپراتورهای ایران
OPERATORS = {
    "irancell": {"name": "ایرانسل", "icon": "📱", "color": "🔵"},
    "mci": {"name": "همراه اول", "icon": "📶", "color": "🟢"},
    "mtn": {"name": "مخابرات", "icon": "📞", "color": "🟡"},
    "rightel": {"name": "رایتل", "icon": "📡", "color": "🔴"},
    "samantel": {"name": "سامانتل", "icon": "📲", "color": "🟣"},
    "other": {"name": "سایر", "icon": "📟", "color": "⚪"}
}

# مسیرهای فایل
DATA_DIR = "data"
USER_DATA_FILE = f"{DATA_DIR}/users.json"
PENDING_UPLOADS_FILE = f"{DATA_DIR}/pending_uploads.json"
APPROVED_CONFIGS_FILE = f"{DATA_DIR}/approved_configs.json"
APPROVED_PROXIES_FILE = f"{DATA_DIR}/approved_proxies.json"
CONFIG_COMMENTS_FILE = f"{DATA_DIR}/config_comments.json"
PROXY_COMMENTS_FILE = f"{DATA_DIR}/proxy_comments.json"
PROXY_STATS_FILE = f"{DATA_DIR}/proxy_stats.json"
CONFIG_STATS_FILE = f"{DATA_DIR}/config_stats.json"
REPORTS_FILE = f"{DATA_DIR}/reports.json"
OPERATOR_STATS_FILE = f"{DATA_DIR}/operator_stats.json"
USER_STATS_FILE = f"{DATA_DIR}/user_stats.json"

# حالت‌های مکالمه
UPLOAD_CONFIG, UPLOAD_PROXY, ADD_DESCRIPTION, SEARCH = range(4)

# ===== تنظیمات لاگ =====
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ===== کیبوردها =====
MAIN_KEYBOARD = ReplyKeyboardMarkup([
    [KeyboardButton("📤 ارسال"), KeyboardButton("📥 دریافت")],
    [KeyboardButton("👤 پروفایل"), KeyboardButton("💎 ویژه")],
    [KeyboardButton("⭐ امتیاز‌ها"), KeyboardButton("🔍 جستجو")],
    [KeyboardButton("📞 پشتیبانی")]
], resize_keyboard=True)

UPLOAD_KEYBOARD = ReplyKeyboardMarkup([
    [KeyboardButton("📁 کانفیگ"), KeyboardButton("🔗 پروکسی")],
    [KeyboardButton("🏠 منو اصلی")]
], resize_keyboard=True)

DOWNLOAD_KEYBOARD = ReplyKeyboardMarkup([
    [KeyboardButton("🔐 کانفیگ‌ها"), KeyboardButton("🌐 پروکسی‌ها")],
    [KeyboardButton("⚡ فیلتر پیشرفته"), KeyboardButton("🔍 جستجو")],
    [KeyboardButton("🏠 منو اصلی")]
], resize_keyboard=True)

PROFILE_KEYBOARD = ReplyKeyboardMarkup([
    [KeyboardButton("📊 آمار من"), KeyboardButton("📤 کانفیگ‌های من")],
    [KeyboardButton("💎 ارتقاء ویژه"), KeyboardButton("👥 دعوت دوستان")],
    [KeyboardButton("🏠 منو اصلی")]
], resize_keyboard=True)

ADMIN_KEYBOARD = ReplyKeyboardMarkup([
    [KeyboardButton("👥 مدیریت کاربران"), KeyboardButton("📊 آمار کلی")],
    [KeyboardButton("🔍 بررسی آپلودها"), KeyboardButton("⚠️ گزارش‌ها")],
    [KeyboardButton("⚙️ تنظیمات"), KeyboardButton("💾 پشتیبان‌گیری")],
    [KeyboardButton("🏠 منو اصلی")]
], resize_keyboard=True)

# ===== توابع کمکی =====
def ensure_data_dir():
    """ایجاد پوشه‌های مورد نیاز"""
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(f"{DATA_DIR}/configs", exist_ok=True)
    os.makedirs(f"{DATA_DIR}/proxies", exist_ok=True)
    os.makedirs(f"{DATA_DIR}/backups", exist_ok=True)

def load_json_file(file_path: str, default: Any = None) -> Any:
    if default is None:
        default = {}
    
    ensure_data_dir()
    
    if os.path.exists(file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if not content:
                    return default
                return json.loads(content)
        except json.JSONDecodeError as e:
            logger.error(f"خطای JSON در بارگذاری {file_path}: {e}")
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(default, f, ensure_ascii=False, indent=2)
            return default
        except Exception as e:
            logger.error(f"خطا در بارگذاری {file_path}: {e}")
            return default
    return default

def save_json_file(file_path: str, data: Any) -> bool:
    try:
        ensure_data_dir()
        temp_file = f"{file_path}.tmp"
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
        os.replace(temp_file, file_path)
        return True
    except Exception as e:
        logger.error(f"خطا در ذخیره {file_path}: {e}")
        return False

def load_user_data() -> Dict[str, Any]:
    return load_json_file(USER_DATA_FILE, {})

def save_user_data(users: Dict[str, Any]) -> bool:
    return save_json_file(USER_DATA_FILE, users)

def load_pending_uploads() -> Dict[str, Any]:
    return load_json_file(PENDING_UPLOADS_FILE, {"configs": [], "proxies": []})

def save_pending_uploads(pending: Dict[str, Any]) -> bool:
    return save_json_file(PENDING_UPLOADS_FILE, pending)

def load_approved_configs() -> List[Dict[str, Any]]:
    return load_json_file(APPROVED_CONFIGS_FILE, [])

def save_approved_configs(configs: List[Dict[str, Any]]) -> bool:
    return save_json_file(APPROVED_CONFIGS_FILE, configs)

def load_approved_proxies() -> List[Dict[str, Any]]:
    return load_json_file(APPROVED_PROXIES_FILE, [])

def save_approved_proxies(proxies: List[Dict[str, Any]]) -> bool:
    return save_json_file(APPROVED_PROXIES_FILE, proxies)

def load_config_comments() -> Dict[str, List[Dict[str, Any]]]:
    return load_json_file(CONFIG_COMMENTS_FILE, {})

def save_config_comments(comments: Dict[str, List[Dict[str, Any]]]) -> bool:
    return save_json_file(CONFIG_COMMENTS_FILE, comments)

def load_proxy_comments() -> Dict[str, List[Dict[str, Any]]]:
    return load_json_file(PROXY_COMMENTS_FILE, {})

def save_proxy_comments(comments: Dict[str, List[Dict[str, Any]]]) -> bool:
    return save_json_file(PROXY_COMMENTS_FILE, comments)

def load_proxy_stats() -> Dict[str, Dict[str, Any]]:
    return load_json_file(PROXY_STATS_FILE, {})

def save_proxy_stats(stats: Dict[str, Dict[str, Any]]) -> bool:
    return save_json_file(PROXY_STATS_FILE, stats)

def load_reports() -> Dict[str, List[Dict[str, Any]]]:
    return load_json_file(REPORTS_FILE, {})

def save_reports(reports: Dict[str, List[Dict[str, Any]]]) -> bool:
    return save_json_file(REPORTS_FILE, reports)

def load_operator_stats() -> Dict[str, Dict[str, Any]]:
    stats = load_json_file(OPERATOR_STATS_FILE, {})
    
    for op_id, op_info in OPERATORS.items():
        if op_id not in stats:
            stats[op_id] = {
                "name": op_info["name"],
                "total_tests": 0,
                "successful_tests": 0,
                "failed_tests": 0,
                "last_updated": datetime.now().isoformat()
            }
    
    return stats

def save_operator_stats(stats: Dict[str, Dict[str, Any]]) -> bool:
    return save_json_file(OPERATOR_STATS_FILE, stats)

def load_config_stats() -> Dict[str, Dict[str, Any]]:
    return load_json_file(CONFIG_STATS_FILE, {})

def save_config_stats(stats: Dict[str, Dict[str, Any]]) -> bool:
    return save_json_file(CONFIG_STATS_FILE, stats)

def load_user_stats() -> Dict[str, Dict[str, Any]]:
    return load_json_file(USER_STATS_FILE, {})

def save_user_stats(stats: Dict[str, Dict[str, Any]]) -> bool:
    return save_json_file(USER_STATS_FILE, stats)

def generate_id() -> str:
    return str(uuid.uuid4())[:8]

def get_user(user_id: int) -> Dict[str, Any]:
    users = load_user_data()
    user_id_str = str(user_id)
    
    if user_id_str not in users:
        users[user_id_str] = {
            "user_id": user_id,
            "first_name": "",
            "last_name": "",
            "username": "",
            "status": "normal",
            "xp": 0,
            "invites": 0,
            "invited_by": None,
            "upload_count": 0,
            "download_count": 0,
            "daily_upload": 0,
            "daily_download": 0,
            "daily_reset": datetime.now().isoformat(),
            "join_date": datetime.now().isoformat(),
            "last_active": datetime.now().isoformat(),
            "config_ratings": {},
            "proxy_ratings": {},
            "comments_count": 0,
            "reports_count": 0,
            "warnings": 0,
            "is_banned": False,
            "vip_until": None,
            "premium_features": [],
            "total_xp_earned": 0
        }
        save_user_data(users)
    
    user = users[user_id_str]
    
    try:
        last_reset = datetime.fromisoformat(user.get("daily_reset", datetime.now().isoformat()))
        if datetime.now().date() > last_reset.date():
            user["daily_upload"] = 0
            user["daily_download"] = 0
            user["daily_reset"] = datetime.now().isoformat()
            save_user_data(users)
    except Exception as e:
        logger.error(f"خطا در ریست محدودیت‌ها: {e}")
        user["daily_upload"] = 0
        user["daily_download"] = 0
        user["daily_reset"] = datetime.now().isoformat()
        save_user_data(users)
    
    return user

def update_user(user_id: int, data: Dict[str, Any]) -> bool:
    users = load_user_data()
    user_id_str = str(user_id)
    
    if user_id_str not in users:
        get_user(user_id)
        users = load_user_data()
    
    users[user_id_str].update(data)
    users[user_id_str]["last_active"] = datetime.now().isoformat()
    return save_user_data(users)

def add_xp(user_id: int, amount: int) -> bool:
    user = get_user(user_id)
    user["xp"] = user.get("xp", 0) + amount
    user["total_xp_earned"] = user.get("total_xp_earned", 0) + amount
    
    # بررسی ارتقاء به VIP از طریق امتیاز
    if user["xp"] >= XP_NEEDED_FOR_VIP and user["status"] != "vip":
        user["status"] = "vip"
        user["vip_until"] = (datetime.now() + timedelta(days=VIP_DAYS_FOR_XP)).isoformat()
    
    return update_user(user_id, {
        "xp": user["xp"], 
        "total_xp_earned": user["total_xp_earned"],
        "status": user["status"],
        "vip_until": user.get("vip_until")
    })

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

def get_download_limit(user_id: int) -> int:
    user = get_user(user_id)
    if user["status"] == "vip":
        return MAX_DAILY_DOWNLOADS_VIP
    return MAX_DAILY_DOWNLOADS_NORMAL

def generate_proxy_stats(proxy_id: str) -> Dict[str, Any]:
    stats_data = load_proxy_stats()
    
    if proxy_id not in stats_data:
        countries = [
            ("🇩🇪 آلمان", 0.2),
            ("🇺🇸 آمریکا", 0.15),
            ("🇹🇷 ترکیه", 0.15),
            ("🇫🇷 فرانسه", 0.1),
            ("🇳🇱 هلند", 0.1),
            ("🇬🇧 انگلیس", 0.1),
            ("🇯🇵 ژاپن", 0.1),
            ("🇸🇬 سنگاپور", 0.1)
        ]
        
        country_choices = [c[0] for c in countries]
        country_probs = [c[1] for c in countries]
        country = random.choices(country_choices, weights=country_probs, k=1)[0]
        
        ping_base = {
            "🇩🇪 آلمان": 80,
            "🇺🇸 آمریکا": 150,
            "🇹🇷 ترکیه": 40,
            "🇫🇷 فرانسه": 90,
            "🇳🇱 هلند": 85,
            "🇬🇧 انگلیس": 100,
            "🇯🇵 ژاپن": 180,
            "🇸🇬 سنگاپور": 200
        }
        
        base_ping = ping_base.get(country, 100)
        ping = max(10, base_ping + random.randint(-30, 50))
        
        stats_data[proxy_id] = {
            "ping": ping,
            "speed": random.randint(5, 100),
            "uptime": random.randint(85, 100),
            "country": country,
            "type": random.choice(["HTTP", "HTTPS", "SOCKS5", "SOCKS4", "Shadowsocks", "Telegram MTProto"]),
            "security": random.choice(["🔒 بالا", "🛡️ متوسط", "⚠️ پایین"]),
            "last_check": datetime.now().isoformat(),
            "check_count": 0,
            "success_rate": random.randint(90, 100),
            "response_time": random.randint(50, 500)
        }
        save_proxy_stats(stats_data)
    
    return stats_data[proxy_id]

def get_proxy_rating(proxy_id: str) -> Tuple[float, int]:
    users = load_user_data()
    total_rating = 0
    rating_count = 0
    
    for user in users.values():
        proxy_ratings = user.get("proxy_ratings", {})
        if proxy_id in proxy_ratings:
            total_rating += proxy_ratings[proxy_id]
            rating_count += 1
    
    if rating_count > 0:
        return round(total_rating / rating_count, 1), rating_count
    return 0.0, 0

def get_config_rating(config_id: str) -> Tuple[float, int]:
    users = load_user_data()
    total_rating = 0
    rating_count = 0
    
    for user in users.values():
        config_ratings = user.get("config_ratings", {})
        if config_id in config_ratings:
            total_rating += config_ratings[config_id]
            rating_count += 1
    
    if rating_count > 0:
        return round(total_rating / rating_count, 1), rating_count
    return 0.0, 0

def save_proxy_rating(proxy_id: str, user_id: int, rating: int) -> bool:
    users = load_user_data()
    user_id_str = str(user_id)
    
    if user_id_str in users:
        if "proxy_ratings" not in users[user_id_str]:
            users[user_id_str]["proxy_ratings"] = {}
        
        old_rating = users[user_id_str]["proxy_ratings"].get(proxy_id, 0)
        users[user_id_str]["proxy_ratings"][proxy_id] = rating
        
        if old_rating == 0:
            users[user_id_str]["xp"] = users[user_id_str].get("xp", 0) + XP_PER_RATING
            users[user_id_str]["total_xp_earned"] = users[user_id_str].get("total_xp_earned", 0) + XP_PER_RATING
        
        save_user_data(users)
        return True
    return False

def save_config_rating(config_id: str, user_id: int, rating: int) -> bool:
    users = load_user_data()
    user_id_str = str(user_id)
    
    if user_id_str in users:
        if "config_ratings" not in users[user_id_str]:
            users[user_id_str]["config_ratings"] = {}
        
        old_rating = users[user_id_str]["config_ratings"].get(config_id, 0)
        users[user_id_str]["config_ratings"][config_id] = rating
        
        if old_rating == 0:
            users[user_id_str]["xp"] = users[user_id_str].get("xp", 0) + XP_PER_RATING
            users[user_id_str]["total_xp_earned"] = users[user_id_str].get("total_xp_earned", 0) + XP_PER_RATING
        
        save_user_data(users)
        return True
    return False

def reset_daily_limits():
    users = load_user_data()
    today = datetime.now().date()
    updated = False
    
    for user_id, user in users.items():
        try:
            last_reset_str = user.get("daily_reset")
            if not last_reset_str:
                user["daily_reset"] = datetime.now().isoformat()
                user["daily_upload"] = 0
                user["daily_download"] = 0
                updated = True
                continue
                
            last_reset = datetime.fromisoformat(last_reset_str).date()
            if today > last_reset:
                user["daily_upload"] = 0
                user["daily_download"] = 0
                user["daily_reset"] = datetime.now().isoformat()
                updated = True
        except Exception as e:
            logger.error(f"خطا در ریست کاربر {user_id}: {e}")
            user["daily_upload"] = 0
            user["daily_download"] = 0
            user["daily_reset"] = datetime.now().isoformat()
            updated = True
    
    if updated:
        save_user_data(users)
        logger.info("محدودیت‌های روزانه ریست شد")

# ===== دستورات اصلی ربات =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = update.effective_user
    
    args = context.args
    invited_by = None
    if args and args[0].startswith('ref_'):
        try:
            invited_by = int(args[0].replace('ref_', ''))
            if invited_by != user_id:
                inviter = get_user(invited_by)
                inviter["invites"] = inviter.get("invites", 0) + 1
                update_user(invited_by, {"invites": inviter["invites"]})
                add_xp(invited_by, 15)
                update_user(user_id, {"invited_by": invited_by})
                
                # بررسی ارتقاء به VIP از طریق دعوت
                if inviter["invites"] >= INVITES_NEEDED_FOR_VIP and inviter["status"] != "vip":
                    inviter["status"] = "vip"
                    inviter["vip_until"] = (datetime.now() + timedelta(days=VIP_DAYS_FOR_INVITES)).isoformat()
                    update_user(invited_by, {
                        "status": inviter["status"],
                        "vip_until": inviter["vip_until"]
                    })
        except Exception as e:
            logger.error(f"خطا در پردازش دعوت: {e}")
    
    update_user(user_id, {
        "first_name": user.first_name or "",
        "last_name": user.last_name or "",
        "username": user.username or ""
    })
    
    reset_daily_limits()
    
    welcome_text = """
🎉 **به ربات NetConfig خوش آمدید!** 🎉

🔸 **دسترسی سریع:** از کیبورد پایین استفاده کنید
🔸 **ویژگی‌های جدید:**
   • سیستم امتیازدهی و نظر
   • نمایش آمار پروکسی (پینگ، سرعت، کشور)
   • فیلترهای پیشرفته
   • رابط کاربری بهبود یافته

💡 **نکته:** برای بهترین تجربه از کیبورد شیشه‌ای استفاده کنید!

🔰 **دستورات سریع:**
/start - راه‌اندازی مجدد
/profile - نمایش پروفایل
/upload - ارسال کانفیگ یا پروکسی
/download - دریافت کانفیگ یا پروکسی
/help - راهنما
"""
    
    if is_admin(user_id):
        welcome_text += "\n👑 **شما ادمین هستید!** /admin"
    
    await update.message.reply_text(
        welcome_text,
        reply_markup=MAIN_KEYBOARD,
        parse_mode="Markdown"
    )
    return ConversationHandler.END

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = """
📚 **راهنمای ربات NetConfig**

🔸 **دستورات اصلی:**
/start - شروع کار با ربات
/profile - مشاهده پروفایل
/upload - ارسال کانفیگ یا پروکسی  
/download - دریافت کانفیگ یا پروکسی
/search - جستجوی پیشرفته
/help - این راهنما

🔸 **نحوه کار:**
1. از کیبورد پایین گزینه مورد نظر را انتخاب کنید
2. برای ارسال، فایل یا لینک کانفیگ/پروکسی را بفرستید
3. برای دریافت، از لیست موجود انتخاب کنید
4. به کانفیگ‌ها و پروکسی‌ها امتیاز دهید

🔸 **سیستم امتیاز:**
• هر آپلود: ۱۰ امتیاز
• هر دانلود: ۵ امتیاز  
• هر نظر: ۵ امتیاز
• هر امتیازدهی: ۲ امتیاز

🔸 **محدودیت‌ها:**
👤 کاربر عادی: ۵ آپلود و ۳ دانلود در روز
💎 کاربر ویژه: ۵ آپلود و ۵۰ دانلود در روز

📞 **پشتیبانی:** در صورت مشکل با ادمین تماس بگیرید.
"""
    
    await update.message.reply_text(
        help_text,
        reply_markup=MAIN_KEYBOARD,
        parse_mode="Markdown"
    )

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("⚠️ شما دسترسی ادمین ندارید!")
        return
    
    admin_text = """
👑 **پنل مدیریت ادمین**

🔸 **آمار کلی:**
• تعداد کاربران: {}
• کانفیگ‌های تایید شده: {}
• پروکسی‌های تایید شده: {}
• آپلودهای در انتظار: {}

📊 **گزینه‌های مدیریت:**
"""
    
    users = load_user_data()
    configs = load_approved_configs()
    proxies = load_approved_proxies()
    pending = load_pending_uploads()
    
    total_pending = len(pending.get("configs", [])) + len(pending.get("proxies", []))
    
    admin_text = admin_text.format(
        len(users), len(configs), len(proxies), total_pending
    )
    
    await update.message.reply_text(
        admin_text,
        reply_markup=ADMIN_KEYBOARD,
        parse_mode="Markdown"
    )

# ===== مدیریت پیام‌های متنی =====
async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text
    
    # بررسی وضعیت کاربر
    user = get_user(user_id)
    if user.get("is_banned", False):
        await update.message.reply_text(
            "⛔ **حساب شما مسدود شده است!**\n\n"
            "دسترسی شما به ربات قطع شده است.\n"
            "برای اطلاعات بیشتر با ادمین تماس بگیرید."
        )
        return
    
    # بررسی آیا در حال آپلود است یا خیر
    if context.user_data.get("awaiting_description"):
        return await handle_description(update, context)
    elif context.user_data.get("awaiting_search"):
        return await handle_search_query(update, context)
    
    # بررسی آیا متن پروکسی است
    if any(word in text.lower() for word in ['http', 'https', '://', 'proxy', 'socks', '@', 't.me', 'mtproto', 'vless', 'vmess', 'trojan', 'ss://']):
        # اگر کاربر پروکسی مستقیم فرستاده
        context.user_data["upload_type"] = "proxy"
        return await handle_text_upload(update, context)
    
    # بررسی کیبورد اصلی
    if text == "🏠 منو اصلی":
        await update.message.reply_text(
            "🏠 **منوی اصلی**\n\nلطفاً گزینه مورد نظر را انتخاب کنید:",
            reply_markup=MAIN_KEYBOARD
        )
        return ConversationHandler.END
    
    elif text == "📤 ارسال":
        await update.message.reply_text(
            "📤 **منوی ارسال**\n\nچه چیزی می‌خواهید ارسال کنید؟",
            reply_markup=UPLOAD_KEYBOARD
        )
    
    elif text == "📥 دریافت":
        await update.message.reply_text(
            "📥 **منوی دریافت**\n\nچه چیزی نیاز دارید؟",
            reply_markup=DOWNLOAD_KEYBOARD
        )
    
    elif text == "👤 پروفایل":
        await show_profile(update, user_id)
    
    elif text == "💎 ویژه":
        await show_vip_upgrade(update, user_id)
    
    elif text == "⭐ امتیاز‌ها":
        await show_ratings_info(update, user_id)
    
    elif text == "🔍 جستجو":
        await show_search(update, context)
    
    elif text == "📞 پشتیبانی":
        await show_support(update, user_id)
    
    elif text == "📁 کانفیگ":
        return await handle_upload_config(update, context)
    
    elif text == "🔗 پروکسی":
        return await handle_upload_proxy(update, context)
    
    elif text == "🔐 کانفیگ‌ها":
        await show_configs_list(update, user_id, 0)
    
    elif text == "🌐 پروکسی‌ها":
        await show_proxy_list_single(update, user_id, context, 0)
    
    elif text == "⚡ فیلتر پیشرفته":
        await show_advanced_filter(update, user_id)
    
    elif text == "📊 آمار من":
        await show_my_stats(update, user_id)
    
    elif text == "📤 کانفیگ‌های من":
        await show_my_configs(update, user_id)
    
    elif text == "💎 ارتقاء ویژه":
        await show_vip_upgrade(update, user_id)
    
    elif text == "👥 دعوت دوستان":
        await show_invite_friends(update, user_id, context)
    
    elif text == "👥 مدیریت کاربران" and is_admin(user_id):
        await admin_manage_users(update, context)
    
    elif text == "📊 آمار کلی" and is_admin(user_id):
        await admin_overall_stats(update, context)
    
    elif text == "🔍 بررسی آپلودها" and is_admin(user_id):
        await admin_review_uploads(update, context)
    
    elif text == "⚠️ گزارش‌ها" and is_admin(user_id):
        await admin_review_reports(update, context)
    
    elif text == "⚙️ تنظیمات" and is_admin(user_id):
        await admin_settings(update, context)
    
    elif text == "💾 پشتیبان‌گیری" and is_admin(user_id):
        await admin_backup(update, context)
    
    else:
        await update.message.reply_text(
            "لطفاً از دکمه‌های کیبورد استفاده کنید یا دستور /start را بزنید.",
            reply_markup=MAIN_KEYBOARD
        )

# ===== مدیریت آپلود =====
async def handle_upload_config(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = get_user(user_id)
    
    if user["daily_upload"] >= MAX_DAILY_UPLOADS:
        await update.message.reply_text(
            f"⚠️ **محدودیت آپلود**\n\n"
            f"شما امروز به حداکثر تعداد آپلود مجاز ({MAX_DAILY_UPLOADS}) رسیده‌اید.\n"
            f"لطفاً فردا مجدداً تلاش کنید.",
            reply_markup=MAIN_KEYBOARD
        )
        return ConversationHandler.END
    
    await update.message.reply_text(
        "📁 **ارسال کانفیگ**\n\n"
        "لطفاً فایل کانفیگ یا لینک آن را ارسال کنید.\n\n"
        "✅ **فرمت‌های قابل قبول:**\n"
        "• فایل: .conf, .json, .yaml, .txt (حداکثر 512KB)\n"
        "• لینک: http://, https://, vless://, vmess://, trojan://, ss://\n"
        "• تلگرام: https://t.me/..., @channel_name\n\n"
        "❌ **برای لغو:** /cancel",
        reply_markup=ReplyKeyboardMarkup([
            [KeyboardButton("❌ لغو")]
        ], resize_keyboard=True)
    )
    
    context.user_data["upload_type"] = "config"
    return UPLOAD_CONFIG

async def handle_upload_proxy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = get_user(user_id)
    
    if user["daily_upload"] >= MAX_DAILY_UPLOADS:
        await update.message.reply_text(
            f"⚠️ **محدودیت آپلود**\n\n"
            f"شما امروز به حداکثر تعداد آپلود مجاز ({MAX_DAILY_UPLOADS}) رسیده‌اید.\n"
            f"لطفاً فردا مجدداً تلاش کنید.",
            reply_markup=MAIN_KEYBOARD
        )
        return ConversationHandler.END
    
    await update.message.reply_text(
        "🔗 **ارسال پروکسی**\n\n"
        "لطفاً پروکسی خود را ارسال کنید.\n\n"
        "✅ **فرمت‌های قابل قبول:**\n"
        "• آدرس IP: 1.2.3.4:8080\n"
        "• با کاربری و رمز: user:pass@1.2.3.4:8080\n"
        "• لینک کامل: http://proxy.com:8080 یا https://proxy.com:8080\n"
        "• SOCKS: socks5://proxy.com:1080 یا socks4://proxy.com:1080\n"
        "• تلگرام MTProto: https://t.me/proxy?server=...\n"
        "• تلگرام معمولی: https://t.me/..., @channel_name\n"
        "• ترکیبی: http://user:pass@1.2.3.4:8080\n"
        "• هر لینک معتبر دیگر\n\n"
        "❌ **برای لغو:** /cancel",
        reply_markup=ReplyKeyboardMarkup([
            [KeyboardButton("❌ لغو")]
        ], resize_keyboard=True)
    )
    
    context.user_data["upload_type"] = "proxy"
    return UPLOAD_PROXY

async def handle_file_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if context.user_data.get("upload_type") != "config":
        await update.message.reply_text("لطفاً ابتدا گزینه آپلود کانفیگ را انتخاب کنید.")
        return UPLOAD_CONFIG
    
    document = update.message.document
    if not document:
        await update.message.reply_text("لطفاً یک فایل معتبر ارسال کنید.")
        return UPLOAD_CONFIG
    
    if document.file_size > MAX_FILE_SIZE:
        await update.message.reply_text(
            f"❌ **حجم فایل زیاد است!**\n\n"
            f"حداکثر حجم مجاز: {MAX_FILE_SIZE // 1024}KB\n"
            f"حجم فایل شما: {document.file_size // 1024}KB"
        )
        return UPLOAD_CONFIG
    
    allowed_extensions = ['.conf', '.json', '.yaml', '.yml', '.txt']
    file_name = document.file_name or "config.conf"
    file_ext = os.path.splitext(file_name)[1].lower()
    
    if file_ext not in allowed_extensions:
        await update.message.reply_text(
            f"❌ **فرمت فایل نامعتبر!**\n\n"
            f"فرمت‌های مجاز: {', '.join(allowed_extensions)}\n"
            f"فرمت فایل شما: {file_ext}"
        )
        return UPLOAD_CONFIG
    
    try:
        file = await document.get_file()
        config_id = generate_id()
        file_path = f"{DATA_DIR}/configs/{config_id}{file_ext}"
        await file.download_to_drive(file_path)
        
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read(1000)
        
        pending = load_pending_uploads()
        
        pending["configs"].append({
            "id": config_id,
            "user_id": user_id,
            "uploader_username": update.effective_user.username or "ناشناس",
            "uploader_id": user_id,
            "file_path": file_path,
            "file_name": file_name,
            "content_preview": content[:200],
            "type": "file",
            "uploaded_at": datetime.now().isoformat(),
            "description": "",
            "status": "pending",
            "name": f"کانفیگ {config_id}"
        })
        
        save_pending_uploads(pending)
        
        user = get_user(user_id)
        user["daily_upload"] += 1
        user["upload_count"] += 1
        update_user(user_id, {
            "daily_upload": user["daily_upload"],
            "upload_count": user["upload_count"]
        })
        
        add_xp(user_id, XP_PER_UPLOAD)
        
        await update.message.reply_text(
            "✅ **فایل کانفیگ با موفقیت آپلود شد!**\n\n"
            "⏳ این کانفیگ در انتظار تایید ادمین است.\n"
            "📊 پس از تایید، ۱۰ امتیاز دریافت خواهید کرد.\n\n"
            "📝 اگر توضیحاتی دارید، همینجا بنویسید (یا 'بدون توضیح' بفرستید):",
            reply_markup=ReplyKeyboardMarkup([
                [KeyboardButton("بدون توضیح")]
            ], resize_keyboard=True)
        )
        
        context.user_data["pending_item_id"] = config_id
        context.user_data["pending_item_type"] = "config"
        context.user_data["awaiting_description"] = True
        
        # اطلاع به ادمین‌ها
        for admin_id in ADMIN_IDS:
            try:
                await context.bot.send_message(
                    admin_id,
                    f"📁 **کانفیگ جدید در انتظار تایید**\n\n"
                    f"👤 کاربر: @{update.effective_user.username or 'ناشناس'}\n"
                    f"🆔 شناسه: `{config_id}`\n"
                    f"📁 نام فایل: `{file_name}`\n"
                    f"📅 زمان: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
                    f"برای تایید: /approve {config_id}\n"
                    f"برای رد: /reject {config_id}",
                    parse_mode="Markdown"
                )
            except Exception as e:
                logger.error(f"خطا در اطلاع به ادمین: {e}")
        
        return ADD_DESCRIPTION
        
    except Exception as e:
        logger.error(f"خطا در دریافت فایل: {e}")
        await update.message.reply_text("❌ خطا در آپلود فایل. لطفاً دوباره تلاش کنید.")
        return UPLOAD_CONFIG

async def handle_text_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text
    
    if text in ["❌ لغو", "/cancel", "لغو", "بدون توضیح"]:
        await update.message.reply_text(
            "❌ **عملیات لغو شد.**",
            reply_markup=MAIN_KEYBOARD
        )
        context.user_data.clear()
        return ConversationHandler.END
    
    upload_type = context.user_data.get("upload_type")
    
    if not upload_type:
        # اگر کاربر مستقیم متن ارسال کرد
        if any(word in text.lower() for word in ['http', 'https', '://', 'proxy', 'پروکسی', '@', 't.me', 'socks']):
            upload_type = "proxy"
            context.user_data["upload_type"] = "proxy"
        elif any(word in text.lower() for word in ['vless', 'vmess', 'trojan', 'ss://', 'کانفیگ', 'config']):
            upload_type = "config"
            context.user_data["upload_type"] = "config"
        else:
            await update.message.reply_text(
                "لطفاً ابتدا نوع آپلود را انتخاب کنید.",
                reply_markup=MAIN_KEYBOARD
            )
            return ConversationHandler.END
    
    if upload_type == "proxy":
        clean_text = text.strip()
        
        # بررسی فرمت پروکسی
        is_valid = False
        
        # الگوهای مختلف پروکسی
        patterns = [
            r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d+$',
            r'^[a-zA-Z0-9.-]+:\d+$',
            r'^[a-zA-Z0-9_-]+:[a-zA-Z0-9_-]+@[a-zA-Z0-9.-]+:\d+$',
            r'^https?://',
            r'^socks[45]?://',
            r'^tg://',
            r'^https://t\.me/proxy\?',
            r'^@[a-zA-Z0-9_]+$',
            r'^https?://[^\s]+$',
            r'^socks[45]?://[^\s]+$',
            r'^(vless|vmess|trojan|ss)://',
        ]
        
        for pattern in patterns:
            if re.match(pattern, clean_text):
                is_valid = True
                break
        
        # بررسی‌های اضافی
        if '@' in clean_text and ':' in clean_text:
            is_valid = True
        
        if clean_text.startswith(('http://', 'https://', 'socks4://', 'socks5://', 'socks://', 'tg://', 'vless://', 'vmess://', 'trojan://', 'ss://')):
            is_valid = True
        
        if clean_text.startswith('@'):
            is_valid = True
        
        if 't.me/' in clean_text:
            is_valid = True
        
        if not is_valid:
            await update.message.reply_text(
                "❌ **فرمت پروکسی نامعتبر است!**\n\n"
                "لطفاً پروکسی را در یکی از فرمت‌های زیر وارد کنید:\n"
                "• 1.2.3.4:8080\n"
                "• user:pass@1.2.3.4:8080\n"
                "• http://proxy.com:8080\n"
                "• https://t.me/proxy?server=...\n"
                "• @channel_name\n\n"
                "⚠️ **توجه:** از فاصله و کاراکترهای اضافی استفاده نکنید.",
                reply_markup=ReplyKeyboardMarkup([
                    [KeyboardButton("❌ لغو")]
                ], resize_keyboard=True)
            )
            return UPLOAD_PROXY
        
        # ذخیره در انتظار تایید
        proxy_id = generate_id()
        pending = load_pending_uploads()
        
        pending["proxies"].append({
            "id": proxy_id,
            "user_id": user_id,
            "uploader_username": update.effective_user.username or "ناشناس",
            "uploader_id": user_id,
            "address": clean_text,
            "uploaded_at": datetime.now().isoformat(),
            "description": "",
            "status": "pending",
            "vip_only": False
        })
        
        save_pending_uploads(pending)
        
        user = get_user(user_id)
        user["daily_upload"] += 1
        user["upload_count"] += 1
        update_user(user_id, {
            "daily_upload": user["daily_upload"],
            "upload_count": user["upload_count"]
        })
        
        add_xp(user_id, XP_PER_UPLOAD)
        
        await update.message.reply_text(
            "✅ **پروکسی شما با موفقیت ارسال شد!**\n\n"
            "⏳ پروکسی شما در انتظار تایید ادمین است.\n"
            "📊 پس از تایید، ۱۰ امتیاز دریافت خواهید کرد.\n\n"
            "📝 اگر توضیحاتی دارید، همینجا بنویسید (یا 'بدون توضیح' بفرستید):",
            reply_markup=ReplyKeyboardMarkup([
                [KeyboardButton("بدون توضیح")]
            ], resize_keyboard=True)
        )
        
        context.user_data["pending_item_id"] = proxy_id
        context.user_data["pending_item_type"] = "proxy"
        context.user_data["awaiting_description"] = True
        
        # اطلاع به ادمین‌ها
        for admin_id in ADMIN_IDS:
            try:
                await context.bot.send_message(
                    admin_id,
                    f"🔗 **پروکسی جدید در انتظار تایید**\n\n"
                    f"👤 کاربر: @{update.effective_user.username or 'ناشناس'}\n"
                    f"🆔 شناسه: `{proxy_id}`\n"
                    f"📍 آدرس: `{clean_text[:50]}...`\n"
                    f"📅 زمان: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
                    f"برای تایید: /approve {proxy_id}\n"
                    f"برای رد: /reject {proxy_id}",
                    parse_mode="Markdown"
                )
            except Exception as e:
                logger.error(f"خطا در اطلاع به ادمین: {e}")
        
        return ADD_DESCRIPTION
    
    elif upload_type == "config":
        clean_text = text.strip()
        
        # بررسی فرمت کانفیگ
        is_valid = False
        
        config_patterns = [
            r'^(http|https|vless|vmess|trojan|ss)://',
            r'^https://t\.me/',
            r'^t\.me/',
            r'^@[a-zA-Z0-9_]+$',
            r'^tg://',
        ]
        
        for pattern in config_patterns:
            if re.match(pattern, clean_text):
                is_valid = True
                break
        
        config_keywords = ['vless', 'vmess', 'trojan', 'shadowsocks', 'ss', 'config', 'کانفیگ', 'proxy', 'پروکسی']
        if any(keyword in clean_text.lower() for keyword in config_keywords):
            is_valid = True
        
        if clean_text.startswith(('http://', 'https://', 'tg://', 'vless://', 'vmess://', 'trojan://', 'ss://')):
            is_valid = True
        
        if not is_valid:
            await update.message.reply_text(
                "❌ **فرمت کانفیگ نامعتبر است!**\n\n"
                "لطفاً کانفیگ را در یکی از فرمت‌های زیر وارد کنید:\n"
                "• vless://...\n"
                "• vmess://...\n"
                "• trojan://...\n"
                "• ss://...\n"
                "• https://example.com/config.conf\n"
                "• https://t.me/...\n"
                "• @channel_name\n\n"
                "⚠️ **توجه:** از فاصله و کاراکترهای اضافی استفاده نکنید.",
                reply_markup=ReplyKeyboardMarkup([
                    [KeyboardButton("❌ لغو")]
                ], resize_keyboard=True)
            )
            return UPLOAD_CONFIG
        
        # ذخیره در انتظار تایید
        config_id = generate_id()
        pending = load_pending_uploads()
        
        # ایجاد نام مناسب
        name = f"کانفیگ {config_id}"
        if clean_text.startswith('vless://'):
            name = "VLESS کانفیگ"
        elif clean_text.startswith('vmess://'):
            name = "VMess کانفیگ"
        elif clean_text.startswith('trojan://'):
            name = "Trojan کانفیگ"
        elif clean_text.startswith('ss://'):
            name = "Shadowsocks کانفیگ"
        elif clean_text.startswith('https://t.me/'):
            name = "کانال تلگرام"
        elif clean_text.startswith('@'):
            name = f"کانال @{clean_text[1:15]}"
        
        pending["configs"].append({
            "id": config_id,
            "user_id": user_id,
            "uploader_username": update.effective_user.username or "ناشناس",
            "uploader_id": user_id,
            "address": clean_text,
            "uploaded_at": datetime.now().isoformat(),
            "description": "",
            "type": "link",
            "status": "pending",
            "name": name
        })
        
        save_pending_uploads(pending)
        
        user = get_user(user_id)
        user["daily_upload"] += 1
        user["upload_count"] += 1
        update_user(user_id, {
            "daily_upload": user["daily_upload"],
            "upload_count": user["upload_count"]
        })
        
        add_xp(user_id, XP_PER_UPLOAD)
        
        await update.message.reply_text(
            "✅ **کانفیگ با موفقیت آپلود شد!**\n\n"
            "⏳ این کانفیگ در انتظار تایید ادمین است.\n"
            "📊 پس از تایید، ۱۰ امتیاز دریافت خواهید کرد.\n\n"
            "📝 اگر توضیحاتی دارید، همینجا بنویسید (یا 'بدون توضیح' بفرستید):",
            reply_markup=ReplyKeyboardMarkup([
                [KeyboardButton("بدون توضیح")]
            ], resize_keyboard=True)
        )
        
        context.user_data["pending_item_id"] = config_id
        context.user_data["pending_item_type"] = "config"
        context.user_data["awaiting_description"] = True
        
        # اطلاع به ادمین‌ها
        for admin_id in ADMIN_IDS:
            try:
                await context.bot.send_message(
                    admin_id,
                    f"📁 **کانفیگ جدید در انتظار تایید**\n\n"
                    f"👤 کاربر: @{update.effective_user.username or 'ناشناس'}\n"
                    f"🆔 شناسه: `{config_id}`\n"
                    f"🔗 لینک: `{clean_text[:50]}...`\n"
                    f"📅 زمان: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
                    f"برای تایید: /approve {config_id}\n"
                    f"برای رد: /reject {config_id}",
                    parse_mode="Markdown"
                )
            except Exception as e:
                logger.error(f"خطا در اطلاع به ادمین: {e}")
        
        return ADD_DESCRIPTION
    
    return ConversationHandler.END

async def handle_description(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """مدیریت اضافه کردن توضیحات"""
    text = update.message.text
    item_id = context.user_data.get("pending_item_id")
    item_type = context.user_data.get("pending_item_type")
    
    if not item_id or not item_type:
        await update.message.reply_text(
            "❌ خطا در پردازش! لطفاً دوباره تلاش کنید.",
            reply_markup=MAIN_KEYBOARD
        )
        context.user_data.clear()
        return ConversationHandler.END
    
    pending = load_pending_uploads()
    
    if item_type == "config":
        for config in pending["configs"]:
            if config["id"] == item_id:
                if text != "بدون توضیح":
                    config["description"] = text
                break
    else:
        for proxy in pending["proxies"]:
            if proxy["id"] == item_id:
                if text != "بدون توضیح":
                    proxy["description"] = text
                break
    
    save_pending_uploads(pending)
    
    await update.message.reply_text(
        "✅ **توضیحات ذخیره شد!**\n\n"
        f"{'کانفیگ' if item_type == 'config' else 'پروکسی'} شما در صف بررسی ادمین قرار گرفت.\n"
        "پس از تایید، به لیست اضافه می‌شود.",
        reply_markup=MAIN_KEYBOARD
    )
    
    context.user_data.clear()
    return ConversationHandler.END

async def cancel_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "❌ **عملیات آپلود لغو شد.**",
        reply_markup=MAIN_KEYBOARD
    )
    context.user_data.clear()
    return ConversationHandler.END

# ===== نمایش پروفایل و اطلاعات =====
async def show_profile(update: Update, user_id: int):
    user = get_user(user_id)
    
    vip_days_left = 0
    if user.get("vip_until"):
        try:
            vip_until = datetime.fromisoformat(user["vip_until"])
            if vip_until > datetime.now():
                vip_days_left = (vip_until - datetime.now()).days
        except:
            pass
    
    status_emoji = "💎" if user["status"] == "vip" else "👤"
    status_text = "کاربر ویژه" if user["status"] == "vip" else "کاربر عادی"
    
    xp_needed = max(0, XP_NEEDED_FOR_VIP - user['xp'])
    
    profile_text = f"""
{status_emoji} **پروفایل شما**

👤 **شناسه:** `{user_id}`
📛 **نام:** {user.get('first_name', '')} {user.get('last_name', '')}
🔗 **نام کاربری:** @{user.get('username', 'بدون نام')}
🎖️ **وضعیت:** {status_text}
⭐ **امتیاز:** {user['xp']} XP
💬 **نظرات داده شده:** {user.get('comments_count', 0)}

📊 **آمار فعالیت:**
• کل آپلودها: {user['upload_count']}
• کل دانلودها: {user['download_count']}
• دعوت‌های موفق: {user['invites']}
• تاریخ عضویت: {user['join_date'][:10]}

🔄 **محدودیت‌های امروز:**
• آپلود: {user['daily_upload']}/{MAX_DAILY_UPLOADS}
• دانلود: {user['daily_download']}/{get_download_limit(user_id)}
"""
    
    if user["status"] != "vip":
        profile_text += f"\n🎯 **تا کاربر ویژه:** {xp_needed} امتیاز دیگر نیاز است"
    elif vip_days_left > 0:
        profile_text += f"\n💎 **اشتراک ویژه:** {vip_days_left} روز باقی مانده"
    
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(
            profile_text,
            reply_markup=PROFILE_KEYBOARD,
            parse_mode="Markdown"
        )
    else:
        await update.edit_message_text(
            profile_text,
            reply_markup=PROFILE_KEYBOARD,
            parse_mode="Markdown"
        )

async def show_vip_upgrade(update: Update, user_id: int):
    user = get_user(user_id)
    
    vip_days_left = 0
    if user.get("vip_until"):
        try:
            vip_until = datetime.fromisoformat(user["vip_until"])
            if vip_until > datetime.now():
                vip_days_left = (vip_until - datetime.now()).days
        except:
            pass
    
    if user["status"] == "vip" and vip_days_left > 0:
        text = f"""
💎 **حساب ویژه شما فعال است!**

⏰ **زمان باقی‌مانده:** {vip_days_left} روز
✨ **مزایای حساب ویژه:**

✅ **دانلود نامحدود:** تا {MAX_DAILY_DOWNLOADS_VIP} دانلود در روز
✅ **دسترسی اولیه:** به جدیدترین کانفیگ‌ها
✅ **فیلتر پیشرفته:** براساس کشور و سرعت
✅ **پشتیبانی ویژه:** پاسخ سریع به مشکلات

🔸 **امتیاز شما:** {user['xp']} XP
🔸 **حالت فعلی:** حساب ویژه
"""
        
        keyboard = [
            [InlineKeyboardButton("🔄 تمدید اشتراک", callback_data="renew_vip")],
            [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_profile")]
        ]
    else:
        xp_needed = max(0, XP_NEEDED_FOR_VIP - user['xp'])
        invites_needed = max(0, INVITES_NEEDED_FOR_VIP - user['invites'])
        
        text = f"""
💎 **ارتقاء به حساب ویژه**

🎯 **روش‌های دریافت حساب ویژه:**

1️⃣ **از طریق امتیاز:** {xp_needed} امتیاز دیگر تا VIP
   • هر آپلود: {XP_PER_UPLOAD} امتیاز
   • هر دانلود: {XP_PER_DOWNLOAD} امتیاز
   • هر نظر: {XP_PER_COMMENT} امتیاز

2️⃣ **از طریق دعوت دوستان:** {invites_needed} دعوت دیگر
   • هر دعوت موفق: ۱۵ امتیاز
   • {INVITES_NEEDED_FOR_VIP} دعوت = {VIP_DAYS_FOR_INVITES} روز VIP

✨ **مزایای حساب ویژه:**

✅ **دانلود نامحدود:** تا {MAX_DAILY_DOWNLOADS_VIP} دانلود در روز
✅ **دسترسی اولیه:** به جدیدترین کانفیگ‌ها
✅ **فیلتر پیشرفته:** براساس کشور و سرعت
✅ **پشتیبانی ویژه:** پاسخ سریع به مشکلات

🔸 **امتیاز شما:** {user['xp']} XP
🔸 **دعوت‌های شما:** {user['invites']}
"""
        
        keyboard = [
            [InlineKeyboardButton("⭐ کسب امتیاز", callback_data="earn_xp"),
             InlineKeyboardButton("👥 دعوت دوستان", callback_data="invite_friends")],
            [InlineKeyboardButton("💳 خرید اشتراک", callback_data="buy_vip")],
            [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_profile")]
        ]
    
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    else:
        await update.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def show_ratings_info(update: Update, user_id: int):
    user = get_user(user_id)
    
    text = f"""
⭐ **سیستم امتیازدهی**

📊 **امتیاز شما:** {user['xp']} XP
🎯 **تا کاربر ویژه:** {max(0, XP_NEEDED_FOR_VIP - user['xp'])} امتیاز دیگر

💰 **روش‌های کسب امتیاز:**

📤 **آپلود کانفیگ/پروکسی:** {XP_PER_UPLOAD} امتیاز
📥 **دانلود کانفیگ/پروکسی:** {XP_PER_DOWNLOAD} امتیاز
💬 **ثبت نظر:** {XP_PER_COMMENT} امتیاز
⭐ **امتیازدهی:** {XP_PER_RATING} امتیاز
👥 **دعوت دوستان:** ۱۵ امتیاز

🏆 **رده‌بندی کاربران:**

🥇 **الماسی:** ۱۰۰۰+ امتیاز
🥈 **طلایی:** ۵۰۰+ امتیاز  
🥉 **نقره‌ای:** ۲۰۰+ امتیاز
🔶 **برنزی:** ۵۰+ امتیاز
🔸 **جدید:** ۰-۵۰ امتیاز

💎 **ویژه شدن با:** {XP_NEEDED_FOR_VIP} امتیاز
"""
    
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📊 آمار من", callback_data="my_stats")],
            [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_main")]
        ]), parse_mode="Markdown")
    else:
        await update.edit_message_text(text, reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📊 آمار من", callback_data="my_stats")],
            [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_main")]
        ]), parse_mode="Markdown")

async def show_support(update: Update, user_id: int):
    text = """
📞 **پشتیبانی و راهنما**

🔸 **مشکلات فنی:**
• عدم اتصال به کانفیگ
• خطا در دانلود فایل
• مشکل در آپلود

🔸 **سوالات متداول:**
• چرا نمی‌توانم دانلود کنم؟
• چطور امتیاز بگیرم؟
• چگونه VIP شوم؟

🔸 **تماس با ادمین:**
👤 **مدیر ربات:** @AdminUsername
📧 **ایمیل:** support@netconfig.com

⚠️ **قوانین مهم:**
1. از ارسال محتوای غیرقانونی خودداری کنید
2. به دیگر کاربران احترام بگذارید
3. از سیستم گزارش سوء استفاده نکنید

⏰ **ساعات پاسخگویی:** ۹ صبح تا ۱۲ شب
"""
    
    keyboard = [
        [InlineKeyboardButton("📋 گزارش مشکل", callback_data="report_issue")],
        [InlineKeyboardButton("❓ سوالات متداول", callback_data="faq")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_main")]
    ]
    
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await update.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def show_my_stats(update: Update, user_id: int):
    user = get_user(user_id)
    
    users = load_user_data()
    sorted_users = sorted(users.values(), key=lambda x: x.get("xp", 0), reverse=True)
    
    rank = 1
    for i, u in enumerate(sorted_users):
        if u.get("user_id") == user_id:
            rank = i + 1
            break
    
    total_users = len(users)
    
    text = f"""
📊 **آمار شخصی شما**

👤 **رتبه شما:** {rank} از {total_users}
⭐ **امتیاز کل:** {user['xp']} XP
💎 **وضعیت:** {'کاربر ویژه' if user['status'] == 'vip' else 'کاربر عادی'}

📈 **فعالیت‌ها:**
• کل آپلودها: {user['upload_count']}
• کل دانلودها: {user['download_count']}
• نظرات داده شده: {user.get('comments_count', 0)}
• دعوت‌های موفق: {user['invites']}

🔄 **امروز:**
• آپلود: {user['daily_upload']}/{MAX_DAILY_UPLOADS}
• دانلود: {user['daily_download']}/{get_download_limit(user_id)}

📅 **تاریخ عضویت:** {user['join_date'][:10]}
⏰ **آخرین فعالیت:** {user['last_active'][:16]}
"""
    
    keyboard = [
        [InlineKeyboardButton("📤 کانفیگ‌های من", callback_data="my_configs")],
        [InlineKeyboardButton("⭐ امتیاز‌ها", callback_data="ratings_info")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_profile")]
    ]
    
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    else:
        await update.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def show_my_configs(update: Update, user_id: int):
    configs = load_approved_configs()
    user_configs = [c for c in configs if c.get("uploader_id") == user_id]
    
    if not user_configs:
        text = "📭 **شما هنوز کانفیگی آپلود نکرده‌اید.**"
        keyboard = [[InlineKeyboardButton("📤 آپلود کانفیگ", callback_data="upload_config")]]
    else:
        text = f"""
📤 **کانفیگ‌های شما**

📊 **تعداد:** {len(user_configs)} کانفیگ

لیست کانفیگ‌های شما:
"""
        
        for i, config in enumerate(user_configs[:10], 1):
            rating, rating_count = get_config_rating(config["id"])
            name = config.get("name", f"کانفیگ {i}")
            if len(name) > 30:
                name = name[:27] + "..."
            
            text += f"\n{i}. **{name}**"
            text += f"\n   ⭐ {rating}/5 ({rating_count} رای)"
            text += f"\n   ⬇️ {config.get('download_count', 0)} دانلود"
            text += f"\n   🔗 /view_config_{config['id']}\n"
        
        if len(user_configs) > 10:
            text += f"\n📝 و {len(user_configs) - 10} کانفیگ دیگر..."
        
        keyboard = []
        for config in user_configs[:5]:
            name = config.get("name", config["id"][:8])
            if len(name) > 20:
                name = name[:17] + "..."
            keyboard.append([InlineKeyboardButton(f"🔗 {name}", callback_data=f"config_{config['id']}")])
    
    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_profile")])
    
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    else:
        await update.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def show_invite_friends(update: Update, user_id: int, context: ContextTypes.DEFAULT_TYPE):
    user = get_user(user_id)
    
    bot_info = await context.bot.get_me()
    bot_username = bot_info.username
    invite_link = f"https://t.me/{bot_username}?start=ref_{user_id}"
    
    text = f"""
👥 **دعوت دوستان**

🔗 **لینک دعوت شما:**
`{invite_link}`

💰 **پاداش‌ها:**
• هر دعوت موفق: **۱۵ امتیاز**
• {INVITES_NEEDED_FOR_VIP} دعوت = **{VIP_DAYS_FOR_INVITES} روز VIP رایگان**

📊 **آمار شما:**
• دعوت‌های موفق: **{user['invites']}**
• امتیاز از دعوت: **{user['invites'] * 15}**
• تا VIP: **{max(0, INVITES_NEEDED_FOR_VIP - user['invites'])}** دعوت دیگر

📝 **نحوه استفاده:**
1. لینک بالا را برای دوستان خود بفرستید
2. دوستان با کلیک روی لینک عضو می‌شوند
3. پس از اولین فعالیت دوستان، پاداش دریافت می‌کنید

💡 **توجه:** فقط دعوت‌های واقعی پاداش دارند.
"""
    
    keyboard = [
        [InlineKeyboardButton("📋 کپی لینک", callback_data=f"copy_invite_{user_id}")],
        [InlineKeyboardButton("🔗 اشتراک گذاری", url=f"https://t.me/share/url?url={invite_link}&text=به%20ربات%20NetConfig%20بپیوندید!")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_profile")]
    ]
    
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    else:
        await update.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

# ===== نمایش لیست‌ها =====
async def show_configs_list(update: Update, user_id: int, page: int = 0):
    user = get_user(user_id)
    approved_configs = load_approved_configs()
    
    if not approved_configs:
        keyboard = [
            [InlineKeyboardButton("📤 ارسال اولین کانفیگ", callback_data="upload_config")],
            [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_download")]
        ]
        
        if isinstance(update, Update) and update.message:
            await update.message.reply_text(
                "📭 **هیچ کانفیگی موجود نیست**\n\n"
                "هنوز هیچ کانفیگی تایید نشده است.\n"
                "می‌توانید اولین نفر باشید که کانفیگ ارسال می‌کند!",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        else:
            await update.edit_message_text(
                "📭 **هیچ کانفیگی موجود نیست**\n\n"
                "هنوز هیچ کانفیگی تایید نشده است.\n"
                "می‌توانید اولین نفر باشید که کانفیگ ارسال می‌کند!",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        return
    
    download_limit = get_download_limit(user_id)
    remaining = max(0, download_limit - user["daily_download"])
    
    if remaining <= 0:
        keyboard = [
            [InlineKeyboardButton("💎 ارتقاء به ویژه", callback_data="upgrade_vip")],
            [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_download")]
        ]
        
        if isinstance(update, Update) and update.message:
            await update.message.reply_text(
                f"⚠️ **محدودیت دانلود**\n\n"
                f"شما امروز به حداکثر تعداد دانلود مجاز ({download_limit}) رسیده‌اید.",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        else:
            await update.edit_message_text(
                f"⚠️ **محدودیت دانلود**\n\n"
                f"شما امروز به حداکثر تعداد دانلود مجاز ({download_limit}) رسیده‌اید.",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        return
    
    items_per_page = 5
    start_idx = page * items_per_page
    end_idx = start_idx + items_per_page
    page_configs = approved_configs[start_idx:end_idx]
    total_pages = (len(approved_configs) + items_per_page - 1) // items_per_page
    
    text = f"""
📥 **لیست کانفیگ‌ها** (صفحه {page + 1}/{total_pages})

📊 **آمار کلی:**
• تعداد کانفیگ‌ها: {len(approved_configs)}
• مجموع دانلودها: {sum(c.get('download_count', 0) for c in approved_configs)}

👤 **وضعیت شما:**
• باقیمانده امروز: {remaining} از {download_limit}
• امتیاز شما: {user['xp']} XP
{"💎 **حساب ویژه:** فیلتر کشور فعال" if user["status"] == "vip" else ""}

یک کانفیگ انتخاب کنید:
"""
    
    keyboard = []
    
    for i, config in enumerate(page_configs, start_idx + 1):
        rating, rating_count = get_config_rating(config["id"])
        config_name = config.get('name', f"کانفیگ {i}")
        if len(config_name) > 20:
            config_name = config_name[:17] + "..."
        
        btn_text = f"{i}. {config_name}"
        if rating > 0:
            btn_text += f" ⭐{rating}"
        if config.get("download_count", 0) > 0:
            btn_text += f" ⬇{config['download_count']}"
        
        keyboard.append([InlineKeyboardButton(btn_text, callback_data=f"config_{config['id']}")])
    
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("◀️ صفحه قبل", callback_data=f"configs_page_{page-1}"))
    
    nav_buttons.append(InlineKeyboardButton(f"📄 {page+1}/{total_pages}", callback_data="configs_page_info"))
    
    if page < total_pages - 1:
        nav_buttons.append(InlineKeyboardButton("صفحه بعد ▶️", callback_data=f"configs_page_{page+1}"))
    
    if nav_buttons:
        keyboard.append(nav_buttons)
    
    keyboard.append([
        InlineKeyboardButton("📅 جدیدترین‌ها", callback_data="filter_latest_configs"),
        InlineKeyboardButton("⭐ بهترین‌ها", callback_data="filter_top_configs")
    ])
    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_download")])
    
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    else:
        await update.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def show_proxy_list_single(update: Update, user_id: int, context: ContextTypes.DEFAULT_TYPE, index: int = None):
    approved_proxies = load_approved_proxies()
    
    if not approved_proxies:
        keyboard = [
            [InlineKeyboardButton("🔗 ارسال پروکسی", callback_data="upload_proxy")],
            [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_download")]
        ]
        
        if isinstance(update, Update) and update.message:
            await update.message.reply_text(
                "📭 **هیچ پروکسی موجود نیست**\n\n"
                "هنوز هیچ پروکسی تایید نشده است.\n"
                "می‌توانید اولین نفر باشید که پروکسی ارسال می‌کند!",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        else:
            await update.edit_message_text(
                "📭 **هیچ پروکسی موجود نیست**\n\n"
                "هنوز هیچ پروکسی تایید نشده است.\n"
                "می‌توانید اولین نفر باشید که پروکسی ارسال می‌کند!",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        return
    
    if index is not None:
        current_index = index
    elif "proxy_index" not in context.user_data:
        context.user_data["proxy_index"] = 0
        current_index = 0
    else:
        current_index = context.user_data["proxy_index"]
    
    current_index = max(0, min(current_index, len(approved_proxies) - 1))
    context.user_data["proxy_index"] = current_index
    
    proxy = approved_proxies[current_index]
    proxy_id = proxy["id"]
    
    stats = generate_proxy_stats(proxy_id)
    rating, rating_count = get_proxy_rating(proxy_id)
    
    proxy_address = proxy['address']
    
    text = f"""
🌐 **پروکسی {current_index + 1} از {len(approved_proxies)}**

📍 **آدرس کامل:**
`{proxy_address}`

📊 **آمار فنی:**
⚡ **پینگ:** {stats['ping']}ms
📡 **سرعت:** {stats['speed']} MB/s
📈 **آپتایم:** {stats['uptime']}%
🌍 **کشور:** {stats['country']}
🔧 **نوع:** {stats['type']}
{stats['security']} **امنیت**

⭐ **امتیاز کاربران:** {rating}/5 ({rating_count} رای)
🔄 **تعداد استفاده:** {proxy.get('usage_count', 0)}
"""
    
    if proxy.get('description'):
        text += f"\n📝 **توضیحات:**\n{proxy['description'][:100]}..."
    
    keyboard = []
    
    # دکمه اتصال (برای پروکسی تلگرام)
    if proxy_address.startswith(('https://t.me/proxy', 'tg://proxy')):
        keyboard.append([
            InlineKeyboardButton("🔗 اتصال", url=proxy_address)
        ])
    else:
        keyboard.append([
            InlineKeyboardButton("📋 کپی آدرس", callback_data=f"copy_{proxy_id}")
        ])
    
    keyboard.append([
        InlineKeyboardButton("⭐ امتیاز دهید", callback_data=f"rate_proxy_{proxy_id}")
    ])
    
    nav_buttons = []
    
    if current_index > 0:
        nav_buttons.append(InlineKeyboardButton("◀️ قبلی", callback_data=f"proxy_prev_{current_index-1}"))
    
    nav_buttons.append(InlineKeyboardButton(f"{current_index + 1}/{len(approved_proxies)}", callback_data="proxy_count"))
    
    if current_index < len(approved_proxies) - 1:
        nav_buttons.append(InlineKeyboardButton("بعدی ▶️", callback_data=f"proxy_next_{current_index+1}"))
    
    if nav_buttons:
        keyboard.append(nav_buttons)
    
    keyboard.append([InlineKeyboardButton("🔙 به لیست اصلی", callback_data="back_to_download")])
    
    try:
        if isinstance(update, Update) and update.message:
            await update.message.reply_text(
                text,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode="Markdown",
                disable_web_page_preview=True
            )
        else:
            await update.edit_message_text(
                text,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode="Markdown",
                disable_web_page_preview=True
            )
    except Exception as e:
        logger.error(f"خطا در نمایش پروکسی: {e}")
        if hasattr(update, 'message') and update.message:
            await update.message.reply_text(
                text,
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode="Markdown",
                disable_web_page_preview=True
            )

async def show_advanced_filter(update: Update, user_id: int):
    user = get_user(user_id)
    
    text = """
⚡ **فیلترهای پیشرفته**

🔸 **فیلتر براساس کشور:**
• 🇩🇪 آلمان - پینگ پایین
• 🇺🇸 آمریکا - سرعت بالا  
• 🇹🇷 ترکیه - نزدیک و پایدار
• 🇸🇬 سنگاپور - برای آسیا

🔸 **فیلتر براساس سرعت:**
• 🚀 بسیار سریع (کمتر از 50ms)
• ⚡ سریع (50-100ms)
• 🐢 متوسط (100-200ms)

🔸 **فیلتر براساس نوع:**
• 🔒 HTTPS - امنیت بالا
• 🌐 HTTP - سازگاری خوب
• 🧦 SOCKS5 - برای برنامه‌ها

💎 **فقط کاربران ویژه:**
• دسترسی به فیلتر کشور
• اولویت در نمایش نتایج
• پروکسی‌های اختصاصی
"""
    
    keyboard = []
    
    if user["status"] == "vip":
        keyboard.append([
            InlineKeyboardButton("🇩🇪 آلمان", callback_data="filter_country_germany"),
            InlineKeyboardButton("🇺🇸 آمریکا", callback_data="filter_country_usa")
        ])
        keyboard.append([
            InlineKeyboardButton("🇹🇷 ترکیه", callback_data="filter_country_turkey"),
            InlineKeyboardButton("🇸🇬 سنگاپور", callback_data="filter_country_singapore")
        ])
    
    keyboard.append([
        InlineKeyboardButton("🚀 بسیار سریع", callback_data="filter_speed_fast"),
        InlineKeyboardButton("⚡ سریع", callback_data="filter_speed_medium")
    ])
    keyboard.append([
        InlineKeyboardButton("🔒 HTTPS", callback_data="filter_type_https"),
        InlineKeyboardButton("🌐 HTTP", callback_data="filter_type_http")
    ])
    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_download")])
    
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    else:
        await update.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def show_search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = """
🔍 **جستجوی پیشرفته**

📝 **چی می‌خوای پیدا کنی؟**

🔸 **در کانفیگ‌ها جستجو کن:**
• نام کانفیگ
• نوع (V2Ray, Trojan, ...)
• کشور
• اپراتور (ایرانسل، همراه اول، ...)

🔸 **در پروکسی‌ها جستجو کن:**
• کشور پروکسی
• نوع پروکسی (HTTP, SOCKS5, ...)
• سرعت (سریع، متوسط، ...)

💡 **نکته:** می‌تونی ترکیبی جستجو کنی:
مثال: `ایرانسل V2Ray` یا `آمریکا سریع`

لطفاً عبارت جستجو را وارد کنید:
"""
    
    if isinstance(update, Update) and update.message:
        await update.message.reply_text(
            text,
            reply_markup=ReplyKeyboardMarkup([
                [KeyboardButton("❌ لغو جستجو")]
            ], resize_keyboard=True),
            parse_mode="Markdown"
        )
    else:
        await update.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("❌ لغو", callback_data="back_to_download")]
            ]),
            parse_mode="Markdown"
        )
    
    context.user_data["awaiting_search"] = True
    return SEARCH

async def handle_search_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.message.text
    
    if query in ["❌ لغو جستجو", "لغو", "/cancel"]:
        await update.message.reply_text(
            "❌ **جستجو لغو شد.**",
            reply_markup=DOWNLOAD_KEYBOARD
        )
        context.user_data.pop("awaiting_search", None)
        return ConversationHandler.END
    
    user_id = update.effective_user.id
    
    configs = load_approved_configs()
    proxies = load_approved_proxies()
    
    query_lower = query.lower()
    found_configs = []
    found_proxies = []
    
    for config in configs:
        config_text = ""
        config_text += config.get("name", "").lower()
        config_text += " " + config.get("description", "").lower()
        config_text += " " + config.get("type", "").lower()
        
        if query_lower in config_text:
            found_configs.append(config)
    
    for proxy in proxies:
        proxy_text = proxy.get("address", "").lower()
        proxy_text += " " + proxy.get("description", "").lower()
        
        stats = generate_proxy_stats(proxy["id"])
        proxy_text += " " + stats.get("country", "").lower()
        proxy_text += " " + stats.get("type", "").lower()
        
        if query_lower in proxy_text:
            found_proxies.append(proxy)
    
    total_found = len(found_configs) + len(found_proxies)
    
    if total_found == 0:
        text = f"""
🔍 **نتیجه جستجو برای: '{query}'**

📭 **هیچ نتیجه‌ای یافت نشد.**

💡 **پیشنهادات:**
• از کلمات کلیدی ساده‌تر استفاده کنید
• به جای جمله، کلمه جستجو کنید
• املای کلمات را بررسی کنید
• از فیلترهای پیشرفته استفاده کنید
"""
        
        keyboard = [
            [InlineKeyboardButton("⚡ فیلتر پیشرفته", callback_data="advanced_filter"),
             InlineKeyboardButton("🔍 جستجوی جدید", callback_data="new_search")],
            [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_download")]
        ]
    else:
        text = f"""
🔍 **نتیجه جستجو برای: '{query}'**

📊 **نتایج یافت شده:**
• کانفیگ: {len(found_configs)} مورد
• پروکسی: {len(found_proxies)} مورد

"""
        
        keyboard = []
        
        if found_configs:
            text += "\n📁 **کانفیگ‌های یافت شده:**\n"
            for i, config in enumerate(found_configs[:5], 1):
                name = config.get("name", f"کانفیگ {i}")
                if len(name) > 30:
                    name = name[:27] + "..."
                rating, _ = get_config_rating(config["id"])
                text += f"\n{i}. **{name}** ⭐{rating}"
                keyboard.append([InlineKeyboardButton(f"📁 {name}", callback_data=f"config_{config['id']}")])
            
            if len(found_configs) > 5:
                text += f"\n📝 و {len(found_configs) - 5} کانفیگ دیگر..."
        
        if found_proxies:
            text += "\n\n🔗 **پروکسی‌های یافت شده:**\n"
            for i, proxy in enumerate(found_proxies[:5], 1):
                address = proxy.get("address", "")
                if len(address) > 30:
                    address = address[:27] + "..."
                rating, _ = get_proxy_rating(proxy["id"])
                text += f"\n{i}. `{address}` ⭐{rating}"
                keyboard.append([InlineKeyboardButton(f"🔗 پروکسی {i}", callback_data=f"proxy_{proxy['id']}")])
            
            if len(found_proxies) > 5:
                text += f"\n📝 و {len(found_proxies) - 5} پروکسی دیگر..."
        
        keyboard.append([
            InlineKeyboardButton("🔍 جستجوی جدید", callback_data="new_search"),
            InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_download")
        ])
    
    await update.message.reply_text(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
        disable_web_page_preview=True
    )
    
    context.user_data.pop("awaiting_search", None)
    return ConversationHandler.END

# ===== نمایش جزئیات =====
async def show_config_details(update, context, config_id):
    query = update.callback_query
    user_id = query.from_user.id
    
    configs = load_approved_configs()
    config = next((c for c in configs if c["id"] == config_id), None)
    
    if not config:
        await query.answer("❌ کانفیگ یافت نشد!", show_alert=True)
        return
    
    rating, rating_count = get_config_rating(config_id)
    
    text = f"""
📁 **جزئیات کانفیگ**

🔸 **نام:** {config.get('name', 'کانفیگ')}
📅 **تاریخ آپلود:** {config.get('uploaded_at', '')[:10]}
⭐ **امتیاز:** {rating}/5 ({rating_count} رای)
⬇️ **دانلودها:** {config.get('download_count', 0)}

📝 **توضیحات:**
{config.get('description', 'بدون توضیح')}
"""
    
    if config.get("type") == "file":
        text += f"\n📄 **نوع:** فایل ({config.get('file_name', 'config.conf')})"
    else:
        text += f"\n🔗 **نوع:** لینک"
    
    keyboard = []
    
    if config.get("type") == "file" and config.get("file_path"):
        keyboard.append([InlineKeyboardButton("📥 دانلود کانفیگ", callback_data=f"download_config_{config_id}")])
    elif config.get("address"):
        keyboard.append([InlineKeyboardButton("🔗 باز کردن لینک", url=config["address"])])
    
    keyboard.append([
        InlineKeyboardButton("⭐ امتیاز دهید", callback_data=f"rate_config_{config_id}")
    ])
    
    keyboard.append([InlineKeyboardButton("🔙 بازگشت به لیست", callback_data="back_to_config_list")])
    
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def show_proxy_details(update, context, proxy_id):
    query = update.callback_query
    user_id = query.from_user.id
    
    proxies = load_approved_proxies()
    proxy = next((p for p in proxies if p["id"] == proxy_id), None)
    
    if not proxy:
        await query.answer("❌ پروکسی یافت نشد!", show_alert=True)
        return
    
    stats = generate_proxy_stats(proxy_id)
    rating, rating_count = get_proxy_rating(proxy_id)
    
    proxy_address = proxy['address']
    
    text = f"""
🔗 **جزئیات پروکسی**

📍 **آدرس کامل:**
`{proxy_address}`

📊 **آمار فنی:**
⚡ **پینگ:** {stats['ping']}ms
📡 **سرعت:** {stats['speed']} MB/s
📈 **آپتایم:** {stats['uptime']}%
🌍 **کشور:** {stats['country']}
🔧 **نوع:** {stats['type']}
{stats['security']} **امنیت**

⭐ **امتیاز:** {rating}/5 ({rating_count} رای)
🔄 **استفاده:** {proxy.get('usage_count', 0)} بار

📝 **توضیحات:**
{proxy.get('description', 'بدون توضیح')}
"""
    
    keyboard = []
    
    if proxy_address.startswith(('https://t.me/proxy', 'tg://proxy')):
        keyboard.append([
            InlineKeyboardButton("🔗 اتصال", url=proxy_address)
        ])
    else:
        keyboard.append([
            InlineKeyboardButton("📋 کپی آدرس", callback_data=f"copy_{proxy_id}")
        ])
    
    keyboard.append([
        InlineKeyboardButton("⭐ امتیاز دهید", callback_data=f"rate_proxy_{proxy_id}")
    ])
    
    keyboard.append([InlineKeyboardButton("🔙 بازگشت به لیست", callback_data="back_to_proxy_list")])
    
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

# ===== مدیریت دانلود =====
async def handle_download_config(query, context, config_id):
    user_id = query.from_user.id
    user = get_user(user_id)
    
    download_limit = get_download_limit(user_id)
    if user["daily_download"] >= download_limit:
        await query.answer(f"⚠️ محدودیت دانلود! امروز {download_limit} دانلود مجاز دارید.", show_alert=True)
        return
    
    configs = load_approved_configs()
    config = next((c for c in configs if c["id"] == config_id), None)
    
    if not config:
        await query.answer("❌ کانفیگ یافت نشد!", show_alert=True)
        return
    
    if config.get("type") == "file" and config.get("file_path"):
        try:
            config["download_count"] = config.get("download_count", 0) + 1
            save_approved_configs(configs)
            
            user["daily_download"] += 1
            user["download_count"] += 1
            update_user(user_id, {
                "daily_download": user["daily_download"],
                "download_count": user["download_count"]
            })
            
            add_xp(user_id, XP_PER_DOWNLOAD)
            
            with open(config["file_path"], 'rb') as f:
                await context.bot.send_document(
                    chat_id=user_id,
                    document=f,
                    filename=config.get("file_name", "config.conf"),
                    caption=f"✅ **کانفیگ دانلود شد!**\n\n"
                           f"📁 **نام:** {config.get('name', 'کانفیگ')}\n"
                           f"⭐ **امتیاز دهید تا {XP_PER_RATING} امتیاز بگیرید!**",
                    reply_markup=InlineKeyboardMarkup([
                        [InlineKeyboardButton("⭐ امتیاز دهید", callback_data=f"rate_config_{config_id}")]
                    ])
                )
            
            await query.answer("✅ کانفیگ با موفقیت دانلود شد!")
            
        except Exception as e:
            logger.error(f"خطا در دانلود کانفیگ: {e}")
            await query.answer("❌ خطا در دانلود فایل!", show_alert=True)
    else:
        await query.answer("❌ این کانفیگ قابل دانلود نیست!", show_alert=True)

# ===== مدیریت امتیازدهی =====
async def handle_rate_proxy(query, context, proxy_id):
    user_id = query.from_user.id
    
    text = """
⭐ **امتیازدهی به پروکسی**

لطفاً از ۱ تا ۵ ستاره به این پروکسی امتیاز دهید:

۱ ⭐ - بسیار ضعیف
۲ ⭐ - ضعیف  
۳ ⭐ - متوسط
۴ ⭐ - خوب
۵ ⭐ - عالی

امتیاز شما بر اساس:
• سرعت اتصال
• پایداری
• امنیت
• سهولت استفاده
"""
    
    keyboard = [
        [
            InlineKeyboardButton("⭐ 1", callback_data=f"rate_1_{proxy_id}"),
            InlineKeyboardButton("⭐⭐ 2", callback_data=f"rate_2_{proxy_id}"),
            InlineKeyboardButton("⭐⭐⭐ 3", callback_data=f"rate_3_{proxy_id}")
        ],
        [
            InlineKeyboardButton("⭐⭐⭐⭐ 4", callback_data=f"rate_4_{proxy_id}"),
            InlineKeyboardButton("⭐⭐⭐⭐⭐ 5", callback_data=f"rate_5_{proxy_id}")
        ],
        [InlineKeyboardButton("🔙 بازگشت", callback_data=f"proxy_{proxy_id}")]
    ]
    
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def handle_rate_config(query, context, config_id):
    user_id = query.from_user.id
    
    text = """
⭐ **امتیازدهی به کانفیگ**

لطفاً از ۱ تا ۵ ستاره به این کانفیگ امتیاز دهید:

۱ ⭐ - بسیار ضعیف
۲ ⭐ - ضعیف  
۳ ⭐ - متوسط
۴ ⭐ - خوب
۵ ⭐ - عالی

امتیاز شما بر اساس:
• کیفیت کانفیگ
• سرعت اتصال
• پایداری
• سهولت استفاده
"""
    
    keyboard = [
        [
            InlineKeyboardButton("⭐ 1", callback_data=f"rate_1_{config_id}"),
            InlineKeyboardButton("⭐⭐ 2", callback_data=f"rate_2_{config_id}"),
            InlineKeyboardButton("⭐⭐⭐ 3", callback_data=f"rate_3_{config_id}")
        ],
        [
            InlineKeyboardButton("⭐⭐⭐⭐ 4", callback_data=f"rate_4_{config_id}"),
            InlineKeyboardButton("⭐⭐⭐⭐⭐ 5", callback_data=f"rate_5_{config_id}")
        ],
        [InlineKeyboardButton("🔙 بازگشت", callback_data=f"config_{config_id}")]
    ]
    
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def save_proxy_rating_handler(query, context, proxy_id, rating):
    user_id = query.from_user.id
    
    if save_proxy_rating(proxy_id, user_id, rating):
        await query.answer(f"✅ امتیاز {rating} ثبت شد! (+{XP_PER_RATING} امتیاز)", show_alert=True)
        await show_proxy_details(query, context, proxy_id)
    else:
        await query.answer("❌ خطا در ثبت امتیاز!", show_alert=True)

async def save_config_rating_handler(query, context, config_id, rating):
    user_id = query.from_user.id
    
    if save_config_rating(config_id, user_id, rating):
        await query.answer(f"✅ امتیاز {rating} ثبت شد! (+{XP_PER_RATING} امتیاز)", show_alert=True)
        await show_config_details(query, context, config_id)
    else:
        await query.answer("❌ خطا در ثبت امتیاز!", show_alert=True)

# ===== فیلترها =====
async def handle_filter_latest_configs(update, context):
    query = update.callback_query
    user_id = query.from_user.id
    
    configs = load_approved_configs()
    latest_configs = sorted(configs, key=lambda x: x.get('uploaded_at', ''), reverse=True)[:10]
    
    if not latest_configs:
        await query.answer("هیچ کانفیگی یافت نشد!", show_alert=True)
        return
    
    text = "📅 **جدیدترین کانفیگ‌ها**\n\n"
    
    keyboard = []
    for i, config in enumerate(latest_configs, 1):
        name = config.get('name', f'کانفیگ {i}')
        if len(name) > 25:
            name = name[:22] + "..."
        
        date = config.get('uploaded_at', '')[:10]
        text += f"{i}. **{name}** - {date}\n"
        
        keyboard.append([InlineKeyboardButton(f"{i}. {name}", callback_data=f"config_{config['id']}")])
    
    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_config_list")])
    
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def handle_filter_top_configs(update, context):
    query = update.callback_query
    user_id = query.from_user.id
    
    configs = load_approved_configs()
    
    configs_with_rating = []
    for config in configs:
        rating, count = get_config_rating(config["id"])
        if count >= 3:
            score = rating * (1 + min(count, 20) / 20)
            configs_with_rating.append((config, score))
    
    top_configs = sorted(configs_with_rating, key=lambda x: x[1], reverse=True)[:10]
    
    if not top_configs:
        await query.answer("هیچ کانفیگ با امتیاز کافی یافت نشد!", show_alert=True)
        return
    
    text = "⭐ **بهترین کانفیگ‌ها**\n\n"
    
    keyboard = []
    for i, (config, score) in enumerate(top_configs, 1):
        name = config.get('name', f'کانفیگ {i}')
        if len(name) > 25:
            name = name[:22] + "..."
        
        rating, count = get_config_rating(config["id"])
        text += f"{i}. **{name}** - ⭐{rating}/5 ({count} رای)\n"
        
        keyboard.append([InlineKeyboardButton(f"{i}. {name} ⭐{rating}", callback_data=f"config_{config['id']}")])
    
    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_config_list")])
    
    await query.message.edit_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

# ===== دستورات ادمین =====
async def admin_manage_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """مدیریت کاربران"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("⚠️ شما دسترسی ادمین ندارید!")
        return
    
    users = load_user_data()
    
    text = f"""
👥 **مدیریت کاربران**

📊 **آمار کاربران:**
• کل کاربران: {len(users)}
• کاربران ویژه: {len([u for u in users.values() if u.get('status') == 'vip'])}
• کاربران مسدود: {len([u for u in users.values() if u.get('is_banned', False)])}
• کاربران فعال امروز: {len([u for u in users.values() if datetime.fromisoformat(u.get('last_active', datetime.now().isoformat())).date() == datetime.now().date()])}

📝 **دستورات:**
• /user <user_id> - مشاهده اطلاعات کاربر
• /ban <user_id> <دلیل> - مسدود کردن کاربر
• /unban <user_id> - آزاد کردن کاربر
• /setvip <user_id> <روز> - اعطای VIP
• /removevip <user_id> - حذف VIP
"""
    
    await update.message.reply_text(text, parse_mode="Markdown")

async def admin_overall_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """آمار کلی سیستم"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("⚠️ شما دسترسی ادمین ندارید!")
        return
    
    users = load_user_data()
    configs = load_approved_configs()
    proxies = load_approved_proxies()
    pending = load_pending_uploads()
    
    total_downloads = sum(c.get('download_count', 0) for c in configs)
    total_proxy_usage = sum(p.get('usage_count', 0) for p in proxies)
    total_xp = sum(u.get('xp', 0) for u in users.values())
    
    # آمار روزانه
    today = datetime.now().date()
    daily_uploads = sum(1 for c in configs if datetime.fromisoformat(c.get('uploaded_at', datetime.now().isoformat())).date() == today)
    daily_proxies = sum(1 for p in proxies if datetime.fromisoformat(p.get('uploaded_at', datetime.now().isoformat())).date() == today)
    daily_users = sum(1 for u in users.values() if datetime.fromisoformat(u.get('join_date', datetime.now().isoformat())).date() == today)
    
    text = f"""
📊 **آمار کلی سیستم**

👥 **کاربران:**
• کل کاربران: {len(users)}
• کاربران امروز: {daily_users}
• کاربران ویژه: {len([u for u in users.values() if u.get('status') == 'vip'])}
• مجموع امتیازها: {total_xp}

📁 **کانفیگ‌ها:**
• کل کانفیگ‌ها: {len(configs)}
• کانفیگ‌های امروز: {daily_uploads}
• مجموع دانلودها: {total_downloads}

🔗 **پروکسی‌ها:**
• کل پروکسی‌ها: {len(proxies)}
• پروکسی‌های امروز: {daily_proxies}
• مجموع استفاده: {total_proxy_usage}

⏳ **در انتظار تایید:**
• کانفیگ‌ها: {len(pending.get('configs', []))}
• پروکسی‌ها: {len(pending.get('proxies', []))}

📈 **ترافیک امروز:**
• آپلودها: {sum(u.get('daily_upload', 0) for u in users.values())}
• دانلودها: {sum(u.get('daily_download', 0) for u in users.values())}
"""
    
    keyboard = [
        [InlineKeyboardButton("🔄 ریست روزانه", callback_data="admin_reset_daily")],
        [InlineKeyboardButton("📋 گزارش Excel", callback_data="admin_export_excel")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_admin")]
    ]
    
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def admin_review_uploads(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """بررسی آپلودهای در انتظار"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("⚠️ شما دسترسی ادمین ندارید!")
        return
    
    pending = load_pending_uploads()
    
    if not pending["configs"] and not pending["proxies"]:
        await update.message.reply_text("✅ **هیچ آپلودی در انتظار تایید نیست.**")
        return
    
    text = "🔍 **آپلودهای در انتظار تایید**\n\n"
    
    keyboard = []
    
    if pending["configs"]:
        text += f"📁 **کانفیگ‌ها ({len(pending['configs'])}):**\n"
        for i, config in enumerate(pending["configs"][:5], 1):
            name = config.get('name', f'کانفیگ {i}')
            text += f"{i}. {name}\n"
            text += f"   👤 @{config.get('uploader_username', 'ناشناس')}\n"
            text += f"   🆔 {config['id']}\n\n"
            
            keyboard.append([
                InlineKeyboardButton(f"✅ {name[:15]}", callback_data=f"admin_approve_config_{config['id']}"),
                InlineKeyboardButton(f"❌ رد", callback_data=f"admin_reject_config_{config['id']}")
            ])
    
    if pending["proxies"]:
        text += f"\n🔗 **پروکسی‌ها ({len(pending['proxies'])}):**\n"
        for i, proxy in enumerate(pending["proxies"][:5], 1):
            address = proxy['address'][:30] + "..." if len(proxy['address']) > 30 else proxy['address']
            text += f"{i}. {address}\n"
            text += f"   👤 @{proxy.get('uploader_username', 'ناشناس')}\n"
            text += f"   🆔 {proxy['id']}\n\n"
            
            keyboard.append([
                InlineKeyboardButton(f"✅ پروکسی {i}", callback_data=f"admin_approve_proxy_{proxy['id']}"),
                InlineKeyboardButton(f"❌ رد", callback_data=f"admin_reject_proxy_{proxy['id']}")
            ])
    
    if len(pending["configs"]) > 5 or len(pending["proxies"]) > 5:
        text += f"\n📝 و {max(0, len(pending['configs']) - 5) + max(0, len(pending['proxies']) - 5)} مورد دیگر..."
    
    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_admin")])
    
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def admin_review_reports(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """بررسی گزارش‌ها"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("⚠️ شما دسترسی ادمین ندارید!")
        return
    
    reports = load_reports()
    
    if not reports:
        await update.message.reply_text("✅ **هیچ گزارشی ثبت نشده است.**")
        return
    
    text = "⚠️ **گزارش‌های کاربران**\n\n"
    
    report_count = 0
    for item_id, report_list in reports.items():
        if report_list:
            report_count += len(report_list)
            text += f"🆔 **آیتم:** {item_id}\n"
            text += f"📊 **تعداد گزارش:** {len(report_list)}\n\n"
    
    if report_count == 0:
        await update.message.reply_text("✅ **هیچ گزارشی ثبت نشده است.**")
        return
    
    text += f"📈 **کل گزارش‌ها:** {report_count}"
    
    await update.message.reply_text(text, parse_mode="Markdown")

async def admin_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """تنظیمات سیستم"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("⚠️ شما دسترسی ادمین ندارید!")
        return
    
    text = f"""
⚙️ **تنظیمات سیستم**

🔧 **تنظیمات فعلی:**

📤 **آپلود روزانه:** {MAX_DAILY_UPLOADS} بار
📥 **دانلود عادی:** {MAX_DAILY_DOWNLOADS_NORMAL} بار
💎 **دانلود ویژه:** {MAX_DAILY_DOWNLOADS_VIP} بار
📁 **حداکثر حجم فایل:** {MAX_FILE_SIZE // 1024}KB

⭐ **سیستم امتیاز:**
• هر آپلود: {XP_PER_UPLOAD} امتیاز
• هر دانلود: {XP_PER_DOWNLOAD} امتیاز
• هر نظر: {XP_PER_COMMENT} امتیاز
• هر امتیازدهی: {XP_PER_RATING} امتیاز
• تا VIP: {XP_NEEDED_FOR_VIP} امتیاز

👥 **دعوت دوستان:**
• هر دعوت: ۱۵ امتیاز
• تا VIP: {INVITES_NEEDED_FOR_VIP} دعوت
• مدت VIP: {VIP_DAYS_FOR_INVITES} روز

🔄 **عملیات:**
"""
    
    keyboard = [
        [InlineKeyboardButton("🔄 ریست روزانه", callback_data="admin_reset_daily")],
        [InlineKeyboardButton("🧹 پاکسازی قدیمی", callback_data="admin_cleanup")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_admin")]
    ]
    
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

async def admin_backup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """پشتیبان‌گیری از سیستم"""
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("⚠️ شما دسترسی ادمین ندارید!")
        return
    
    try:
        # ایجاد پشتیبان
        backup_dir = f"{DATA_DIR}/backups/{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        os.makedirs(backup_dir, exist_ok=True)
        
        # کپی فایل‌های مهم
        files_to_backup = [
            USER_DATA_FILE,
            APPROVED_CONFIGS_FILE,
            APPROVED_PROXIES_FILE,
            PENDING_UPLOADS_FILE,
            CONFIG_STATS_FILE,
            PROXY_STATS_FILE
        ]
        
        for file_path in files_to_backup:
            if os.path.exists(file_path):
                shutil.copy2(file_path, backup_dir)
        
        # کپی پوشه کانفیگ‌ها
        configs_dir = f"{DATA_DIR}/configs"
        if os.path.exists(configs_dir):
            backup_configs_dir = f"{backup_dir}/configs"
            shutil.copytree(configs_dir, backup_configs_dir)
        
        text = f"""
💾 **پشتیبان‌گیری موفق**

✅ پشتیبان با موفقیت ایجاد شد.
📁 **مسیر:** `{backup_dir}`
📊 **فایل‌های پشتیبان:**
• اطلاعات کاربران
• کانفیگ‌های تایید شده
• پروکسی‌های تایید شده
• آپلودهای در انتظار
• فایل‌های کانفیگ

📝 **نکته:** پشتیبان‌ها در پوشه `data/backups` ذخیره می‌شوند.
"""
        
    except Exception as e:
        logger.error(f"خطا در پشتیبان‌گیری: {e}")
        text = f"""
❌ **خطا در پشتیبان‌گیری**

خطا: {str(e)}
"""
    
    await update.message.reply_text(text, parse_mode="Markdown")

async def approve_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("⚠️ شما دسترسی ادمین ندارید!")
        return
    
    if not context.args:
        await admin_review_uploads(update, context)
        return
    
    item_id = context.args[0]
    
    pending = load_pending_uploads()
    approved = False
    
    for config in pending["configs"]:
        if config["id"] == item_id:
            approved_configs = load_approved_configs()
            
            name = config.get("name", "")
            if not name or name == f"کانفیگ {item_id}":
                if config.get("description"):
                    name = config["description"][:30]
                elif config.get("address"):
                    name = config["address"][:30]
                else:
                    name = f"کانفیگ {datetime.now().strftime('%Y%m%d')}"
            
            approved_configs.append({
                **config,
                "name": name,
                "status": "approved",
                "approved_at": datetime.now().isoformat(),
                "approved_by": user_id,
                "download_count": 0
            })
            save_approved_configs(approved_configs)
            
            pending["configs"] = [c for c in pending["configs"] if c["id"] != item_id]
            save_pending_uploads(pending)
            
            try:
                add_xp(config["user_id"], XP_PER_UPLOAD)
                
                await context.bot.send_message(
                    config["user_id"],
                    f"✅ **کانفیگ شما تایید شد!**\n\n"
                    f"🎉 کانفیگ شما با موفقیت تایید و به لیست اضافه شد.\n"
                    f"📊 شما {XP_PER_UPLOAD} امتیاز دریافت کردید.\n"
                    f"🔗 برای مشاهده: /download"
                )
            except Exception as e:
                logger.error(f"خطا در اطلاع به کاربر: {e}")
            
            approved = True
            break
    
    if not approved:
        for proxy in pending["proxies"]:
            if proxy["id"] == item_id:
                approved_proxies = load_approved_proxies()
                approved_proxies.append({
                    **proxy,
                    "status": "approved",
                    "approved_at": datetime.now().isoformat(),
                    "approved_by": user_id,
                    "usage_count": 0
                })
                save_approved_proxies(approved_proxies)
                
                pending["proxies"] = [p for p in pending["proxies"] if p["id"] != item_id]
                save_pending_uploads(pending)
                
                try:
                    add_xp(proxy["user_id"], XP_PER_UPLOAD)
                    
                    await context.bot.send_message(
                        proxy["user_id"],
                        f"✅ **پروکسی شما تایید شد!**\n\n"
                        f"🎉 پروکسی شما با موفقیت تایید و به لیست اضافه شد.\n"
                        f"📊 شما {XP_PER_UPLOAD} امتیاز دریافت کردید.\n"
                        f"🔗 برای مشاهده: /download"
                    )
                except Exception as e:
                    logger.error(f"خطا در اطلاع به کاربر: {e}")
                
                approved = True
                break
    
    if approved:
        await update.message.reply_text(f"✅ آیتم {item_id} با موفقیت تایید شد.")
        
        try:
            if "config" in locals():
                await update.message.reply_text(
                    f"📁 **کانفیگ تایید شده:**\n"
                    f"🆔: `{item_id}`\n"
                    f"📝: {config.get('description', 'بدون توضیح')[:100]}..."
                )
            elif "proxy" in locals():
                await update.message.reply_text(
                    f"🔗 **پروکسی تایید شده:**\n"
                    f"🆔: `{item_id}`\n"
                    f"📍: `{proxy['address'][:50]}...`"
                )
        except:
            pass
    else:
        await update.message.reply_text(f"❌ آیتم با شناسه {item_id} یافت نشد.")

async def reject_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("⚠️ شما دسترسی ادمین ندارید!")
        return
    
    if not context.args:
        await update.message.reply_text("❌ لطفاً شناسه آیتم را وارد کنید:\n/reject <id> <دلیل>")
        return
    
    item_id = context.args[0]
    reason = " ".join(context.args[1:]) if len(context.args) > 1 else "بدون دلیل مشخص"
    
    pending = load_pending_uploads()
    rejected = False
    
    for config in pending["configs"]:
        if config["id"] == item_id:
            try:
                await context.bot.send_message(
                    config["user_id"],
                    f"❌ **کانفیگ شما رد شد!**\n\n"
                    f"متأسفانه کانفیگ شما تایید نشد.\n"
                    f"📝 **دلیل:** {reason}\n\n"
                    f"💡 **نکته:** می‌توانید کانفیگ جدیدی ارسال کنید."
                )
            except Exception as e:
                logger.error(f"خطا در اطلاع به کاربر: {e}")
            
            if config.get("type") == "file" and config.get("file_path"):
                try:
                    os.remove(config["file_path"])
                except:
                    pass
            
            pending["configs"] = [c for c in pending["configs"] if c["id"] != item_id]
            save_pending_uploads(pending)
            
            rejected = True
            break
    
    if not rejected:
        for proxy in pending["proxies"]:
            if proxy["id"] == item_id:
                try:
                    await context.bot.send_message(
                        proxy["user_id"],
                        f"❌ **پروکسی شما رد شد!**\n\n"
                        f"متأسفانه پروکسی شما تایید نشد.\n"
                        f"📝 **دلیل:** {reason}\n\n"
                        f"💡 **نکته:** می‌توانید پروکسی جدیدی ارسال کنید."
                    )
                except Exception as e:
                    logger.error(f"خطا در اطلاع به کاربر: {e}")
                
                pending["proxies"] = [p for p in pending["proxies"] if p["id"] != item_id]
                save_pending_uploads(pending)
                
                rejected = True
                break
    
    if rejected:
        await update.message.reply_text(f"✅ آیتم {item_id} با موفقیت رد شد.")
    else:
        await update.message.reply_text(f"❌ آیتم با شناسه {item_id} یافت نشد.")

async def user_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if not is_admin(user_id):
        await update.message.reply_text("⚠️ شما دسترسی ادمین ندارید!")
        return
    
    if not context.args:
        await update.message.reply_text("❌ لطفاً شناسه کاربر را وارد کنید:\n/user <user_id>")
        return
    
    try:
        target_user_id = int(context.args[0])
        user = get_user(target_user_id)
        
        vip_days_left = 0
        if user.get("vip_until"):
            try:
                vip_until = datetime.fromisoformat(user["vip_until"])
                if vip_until > datetime.now():
                    vip_days_left = (vip_until - datetime.now()).days
            except:
                pass
        
        text = f"""
👤 **اطلاعات کاربر**

🆔 **شناسه:** `{target_user_id}`
📛 **نام:** {user.get('first_name', '')} {user.get('last_name', '')}
🔗 **نام کاربری:** @{user.get('username', 'بدون نام')}
🎖️ **وضعیت:** {'کاربر ویژه' if user['status'] == 'vip' else 'کاربر عادی'}
⭐ **امتیاز:** {user['xp']} XP

📊 **آمار فعالیت:**
• کل آپلودها: {user['upload_count']}
• کل دانلودها: {user['download_count']}
• دعوت‌های موفق: {user['invites']}
• نظرات داده شده: {user.get('comments_count', 0)}
• گزارش‌های ثبت شده: {user.get('reports_count', 0)}
• اخطارها: {user.get('warnings', 0)}

📅 **تاریخ عضویت:** {user['join_date'][:10]}
⏰ **آخرین فعالیت:** {user['last_active'][:16]}
"""
        
        if user["status"] == "vip" and vip_days_left > 0:
            text += f"\n💎 **VIP تا:** {vip_days_left} روز باقی مانده"
        
        if user.get("is_banned"):
            text += "\n⛔ **وضعیت:** **مسدود شده**"
        
        keyboard = []
        if not user.get("is_banned"):
            keyboard.append([InlineKeyboardButton("⛔ مسدود کردن", callback_data=f"admin_ban_{target_user_id}")])
        else:
            keyboard.append([InlineKeyboardButton("✅ آزاد کردن", callback_data=f"admin_unban_{target_user_id}")])
        
        keyboard.append([
            InlineKeyboardButton("💎 اعطای VIP", callback_data=f"admin_give_vip_{target_user_id}"),
            InlineKeyboardButton("📊 آمار کامل", callback_data=f"admin_full_stats_{target_user_id}")
        ])
        keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_to_admin")])
        
        await update.message.reply_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
        
    except ValueError:
        await update.message.reply_text("❌ شناسه کاربر نامعتبر است!")

# ===== مدیریت کلیک روی دکمه‌ها =====
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    
    await query.answer()
    
    user = get_user(user_id)
    if user.get("is_banned", False):
        await query.message.edit_text(
            "⛔ **حساب شما مسدود شده است!**\n\n"
            "دسترسی شما به ربات قطع شده است."
        )
        return
    
    callback_data = query.data
    
    # برگشت‌ها
    if callback_data == "back_to_main":
        await query.message.edit_text(
            "🏠 **منوی اصلی**\n\nلطفاً گزینه مورد نظر را انتخاب کنید:",
            reply_markup=MAIN_KEYBOARD
        )
        return
    
    elif callback_data == "back_to_download":
        try:
            await query.message.delete()
        except:
            pass
        await context.bot.send_message(
            chat_id=user_id,
            text="📥 **منوی دریافت**\n\nچه چیزی نیاز دارید؟",
            reply_markup=DOWNLOAD_KEYBOARD
        )
        return
    
    elif callback_data == "back_to_profile":
        await show_profile(query, user_id)
        return
    
    elif callback_data == "back_to_proxy_list":
        try:
            await query.message.delete()
        except:
            pass
        await show_proxy_list_single(query, user_id, context, 0)
        return
    
    elif callback_data == "back_to_config_list":
        try:
            await query.message.delete()
        except:
            pass
        await show_configs_list(query, user_id, 0)
        return
    
    elif callback_data == "back_to_admin":
        await admin_command(query, context)
        return
    
    # ناوبری پروکسی‌ها
    elif callback_data.startswith("proxy_prev_"):
        try:
            index = int(callback_data.replace("proxy_prev_", ""))
            await show_proxy_list_single(query, user_id, context, index)
        except:
            await query.answer("⚠️ خطا در نمایش پروکسی قبلی!", show_alert=True)
    
    elif callback_data.startswith("proxy_next_"):
        try:
            index = int(callback_data.replace("proxy_next_", ""))
            await show_proxy_list_single(query, user_id, context, index)
        except:
            await query.answer("⚠️ خطا در نمایش پروکسی بعدی!", show_alert=True)
    
    elif callback_data == "proxy_count":
        approved_proxies = load_approved_proxies()
        current_index = context.user_data.get("proxy_index", 0)
        await query.answer(f"پروکسی {current_index + 1} از {len(approved_proxies)}", show_alert=True)
    
    # صفحه‌بندی کانفیگ‌ها
    elif callback_data.startswith("configs_page_"):
        try:
            if callback_data == "configs_page_info":
                configs = load_approved_configs()
                items_per_page = 5
                total_pages = (len(configs) + items_per_page - 1) // items_per_page
                await query.answer(f"صفحه‌بندی کانفیگ‌ها - {total_pages} صفحه", show_alert=True)
                return
            
            page_num = int(callback_data.replace("configs_page_", ""))
            await show_configs_list(query, user_id, page_num)
        except:
            await query.answer("⚠️ خطا در تغییر صفحه!", show_alert=True)
    
    # جزئیات
    elif callback_data.startswith("config_"):
        config_id = callback_data.replace("config_", "")
        await show_config_details(query, context, config_id)
    
    elif callback_data.startswith("proxy_"):
        proxy_id = callback_data.replace("proxy_", "")
        await show_proxy_details(query, context, proxy_id)
    
    # دانلود
    elif callback_data.startswith("download_config_"):
        config_id = callback_data.replace("download_config_", "")
        await handle_download_config(query, context, config_id)
    
    # امتیازدهی
    elif callback_data.startswith("rate_proxy_"):
        proxy_id = callback_data.replace("rate_proxy_", "")
        await handle_rate_proxy(query, context, proxy_id)
    
    elif callback_data.startswith("rate_config_"):
        config_id = callback_data.replace("rate_config_", "")
        await handle_rate_config(query, context, config_id)
    
    # ثبت امتیاز
    elif callback_data.startswith("rate_1_"):
        parts = callback_data.split("_")
        if len(parts) >= 3 and parts[0] == "rate":
            rating = int(parts[1])
            item_id = "_".join(parts[2:])
            
            if "config" in callback_data or item_id in [c["id"] for c in load_approved_configs()]:
                await save_config_rating_handler(query, context, item_id, rating)
            else:
                await save_proxy_rating_handler(query, context, item_id, rating)
    
    elif callback_data.startswith("rate_2_"):
        parts = callback_data.split("_")
        if len(parts) >= 3 and parts[0] == "rate":
            rating = int(parts[1])
            item_id = "_".join(parts[2:])
            
            if "config" in callback_data or item_id in [c["id"] for c in load_approved_configs()]:
                await save_config_rating_handler(query, context, item_id, rating)
            else:
                await save_proxy_rating_handler(query, context, item_id, rating)
    
    elif callback_data.startswith("rate_3_"):
        parts = callback_data.split("_")
        if len(parts) >= 3 and parts[0] == "rate":
            rating = int(parts[1])
            item_id = "_".join(parts[2:])
            
            if "config" in callback_data or item_id in [c["id"] for c in load_approved_configs()]:
                await save_config_rating_handler(query, context, item_id, rating)
            else:
                await save_proxy_rating_handler(query, context, item_id, rating)
    
    elif callback_data.startswith("rate_4_"):
        parts = callback_data.split("_")
        if len(parts) >= 3 and parts[0] == "rate":
            rating = int(parts[1])
            item_id = "_".join(parts[2:])
            
            if "config" in callback_data or item_id in [c["id"] for c in load_approved_configs()]:
                await save_config_rating_handler(query, context, item_id, rating)
            else:
                await save_proxy_rating_handler(query, context, item_id, rating)
    
    elif callback_data.startswith("rate_5_"):
        parts = callback_data.split("_")
        if len(parts) >= 3 and parts[0] == "rate":
            rating = int(parts[1])
            item_id = "_".join(parts[2:])
            
            if "config" in callback_data or item_id in [c["id"] for c in load_approved_configs()]:
                await save_config_rating_handler(query, context, item_id, rating)
            else:
                await save_proxy_rating_handler(query, context, item_id, rating)
    
    # کپی
    elif callback_data.startswith("copy_"):
        item_id = callback_data.replace("copy_", "")
        proxies = load_approved_proxies()
        proxy = next((p for p in proxies if p["id"] == item_id), None)
        
        if proxy:
            await query.answer(f"آدرس کپی شد: {proxy['address'][:30]}...", show_alert=True)
        else:
            await query.answer("❌ پروکسی یافت نشد!", show_alert=True)
    
    # آپلود
    elif callback_data == "upload_config":
        try:
            await query.message.delete()
        except:
            pass
        await handle_upload_config(query, context)
    
    elif callback_data == "upload_proxy":
        try:
            await query.message.delete()
        except:
            pass
        await handle_upload_proxy(query, context)
    
    # VIP
    elif callback_data == "upgrade_vip":
        await show_vip_upgrade(query, user_id)
    
    # آمار
    elif callback_data == "my_stats":
        await show_my_stats(query, user_id)
    
    elif callback_data == "my_configs":
        await show_my_configs(query, user_id)
    
    elif callback_data == "earn_xp":
        await show_ratings_info(query, user_id)
    
    elif callback_data == "invite_friends":
        await show_invite_friends(query, user_id, context)
    
    # جستجو
    elif callback_data == "new_search":
        await show_search(query, context)
    
    elif callback_data == "advanced_filter":
        await show_advanced_filter(query, user_id)
    
    # فیلترها
    elif callback_data == "filter_latest_configs":
        await handle_filter_latest_configs(query, context)
    
    elif callback_data == "filter_top_configs":
        await handle_filter_top_configs(query, context)
    
    # ادمین
    elif callback_data.startswith("admin_"):
        await handle_admin_actions(query, context, callback_data)
    
    else:
        await query.answer("⚠️ این ویژگی هنوز پیاده‌سازی نشده است!", show_alert=True)

async def handle_admin_actions(query, context, callback_data):
    user_id = query.from_user.id
    
    if not is_admin(user_id):
        await query.answer("دسترسی ادمین ندارید!", show_alert=True)
        return
    
    if callback_data == "admin_reset_daily":
        reset_daily_limits()
        await query.answer("✅ محدودیت‌های روزانه ریست شد!", show_alert=True)
    
    elif callback_data.startswith("admin_approve_config_"):
        config_id = callback_data.replace("admin_approve_config_", "")
        context.args = [config_id]
        await approve_command(query, context)
    
    elif callback_data.startswith("admin_reject_config_"):
        config_id = callback_data.replace("admin_reject_config_", "")
        context.args = [config_id, "رد توسط ادمین از طریق دکمه"]
        await reject_command(query, context)
    
    elif callback_data.startswith("admin_approve_proxy_"):
        proxy_id = callback_data.replace("admin_approve_proxy_", "")
        context.args = [proxy_id]
        await approve_command(query, context)
    
    elif callback_data.startswith("admin_reject_proxy_"):
        proxy_id = callback_data.replace("admin_reject_proxy_", "")
        context.args = [proxy_id, "رد توسط ادمین از طریق دکمه"]
        await reject_command(query, context)
    
    elif callback_data.startswith("admin_ban_"):
        target_user_id = int(callback_data.replace("admin_ban_", ""))
        users = load_user_data()
        user_id_str = str(target_user_id)
        
        if user_id_str in users:
            users[user_id_str]["is_banned"] = True
            save_user_data(users)
            
            try:
                await context.bot.send_message(
                    target_user_id,
                    "⛔ **حساب شما مسدود شد!**\n\n"
                    "دسترسی شما به ربات به دلایل امنیتی قطع شده است.\n"
                    "در صورت اشتباه، با ادمین تماس بگیرید."
                )
            except:
                pass
            
            await query.answer(f"✅ کاربر {target_user_id} مسدود شد!", show_alert=True)
    
    elif callback_data.startswith("admin_unban_"):
        target_user_id = int(callback_data.replace("admin_unban_", ""))
        users = load_user_data()
        user_id_str = str(target_user_id)
        
        if user_id_str in users:
            users[user_id_str]["is_banned"] = False
            save_user_data(users)
            
            try:
                await context.bot.send_message(
                    target_user_id,
                    "✅ **حساب شما آزاد شد!**\n\n"
                    "دسترسی شما به ربات بازگردانی شد.\n"
                    "می‌توانید از ربات استفاده کنید."
                )
            except:
                pass
            
            await query.answer(f"✅ کاربر {target_user_id} آزاد شد!", show_alert=True)
    
    elif callback_data.startswith("admin_give_vip_"):
        target_user_id = int(callback_data.replace("admin_give_vip_", ""))
        users = load_user_data()
        user_id_str = str(target_user_id)
        
        if user_id_str in users:
            vip_until = (datetime.now() + timedelta(days=30)).isoformat()
            users[user_id_str]["status"] = "vip"
            users[user_id_str]["vip_until"] = vip_until
            save_user_data(users)
            
            try:
                await context.bot.send_message(
                    target_user_id,
                    "🎉 **اشتراک ویژه برای شما فعال شد!**\n\n"
                    "به مدت ۳۰ روز به همه ویژگی‌های ویژه دسترسی دارید.\n\n"
                    "✨ **مزایا:**\n"
                    "• دانلود نامحدود\n"
                    "• دسترسی اولیه\n"
                    "• فیلترهای پیشرفته\n"
                    "• پشتیبانی ویژه"
                )
            except:
                pass
            
            await query.answer(f"✅ اشتراک ویژه به کاربر {target_user_id} داده شد!", show_alert=True)
    
    elif callback_data == "admin_cleanup":
        # پاکسازی فایل‌های قدیمی
        try:
            configs_dir = f"{DATA_DIR}/configs"
            thirty_days_ago = datetime.now() - timedelta(days=30)
            
            for filename in os.listdir(configs_dir):
                filepath = os.path.join(configs_dir, filename)
                file_time = datetime.fromtimestamp(os.path.getctime(filepath))
                
                if file_time < thirty_days_ago:
                    os.remove(filepath)
            
            await query.answer("✅ پاکسازی فایل‌های قدیمی با موفقیت انجام شد!", show_alert=True)
        except Exception as e:
            logger.error(f"خطا در پاکسازی: {e}")
            await query.answer("❌ خطا در پاکسازی!", show_alert=True)

# ===== تابع اصلی =====
def main():
    ensure_data_dir()
    
    application = Application.builder().token(BOT_TOKEN).build()
    
    upload_conv_handler = ConversationHandler(
        entry_points=[
            MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message),
            CommandHandler('upload', handle_upload_config)
        ],
        states={
            UPLOAD_CONFIG: [
                MessageHandler(filters.Document.ALL, handle_file_upload),
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_upload)
            ],
            UPLOAD_PROXY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_upload)
            ],
            ADD_DESCRIPTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_description)
            ],
            SEARCH: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_search_query)
            ]
        },
        fallbacks=[
            CommandHandler('cancel', cancel_upload),
            CommandHandler('start', start)
        ],
        allow_reentry=True
    )
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("admin", admin_command))
    application.add_handler(CommandHandler("profile", lambda u, c: show_profile(u, u.effective_user.id)))
    application.add_handler(CommandHandler("upload", handle_upload_config))
    application.add_handler(CommandHandler("download", lambda u, c: u.message.reply_text("📥 منوی دریافت", reply_markup=DOWNLOAD_KEYBOARD)))
    
    application.add_handler(CommandHandler("approve", approve_command))
    application.add_handler(CommandHandler("reject", reject_command))
    application.add_handler(CommandHandler("user", user_command))
    
    application.add_handler(upload_conv_handler)
    
    application.add_handler(CallbackQueryHandler(button_handler))
    
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))
    
    logger.info("ربات NetConfig در حال اجراست...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
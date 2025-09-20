#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Arabic Discord Bot - بوت ديسكورد عربي شامل
مميز بنظام البنك، الإدارة، الألعاب، والمجتمع
"""

import discord
from discord.ext import commands, tasks
import asyncio
import aiosqlite
import json
import random
import os
from datetime import datetime, timedelta
import logging
from dotenv import load_dotenv
from typing import Optional

# تحميل متغيرات البيئة
load_dotenv()

# إعداد السجلات
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('arabic_bot')

# إعداد البوت
intents = discord.Intents.all()
bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)

# قاعدة البيانات
DATABASE_FILE = 'arabic_bot.db'

class ArabicBot:
    def __init__(self):
        self.bot = bot
        self.db_initialized = False
        
    async def init_database(self):
        """إنشاء قاعدة البيانات والجداول المطلوبة"""
        async with aiosqlite.connect(DATABASE_FILE) as db:
            # جدول المستخدمين
            await db.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    balance REAL DEFAULT 1000,
                    level INTEGER DEFAULT 1,
                    xp INTEGER DEFAULT 0,
                    last_daily DATE,
                    join_date DATE DEFAULT CURRENT_DATE,
                    warnings INTEGER DEFAULT 0,
                    reputation INTEGER DEFAULT 0
                )
            ''')
            
            # جدول المعاملات البنكية
            await db.execute('''
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    from_user INTEGER,
                    to_user INTEGER,
                    amount REAL,
                    type TEXT,
                    description TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # جدول المخالفات
            await db.execute('''
                CREATE TABLE IF NOT EXISTS warnings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    moderator_id INTEGER,
                    reason TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # جدول المتجر
            await db.execute('''
                CREATE TABLE IF NOT EXISTS shop_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    description TEXT,
                    price REAL,
                    category TEXT,
                    emoji TEXT
                )
            ''')
            
            # جدول مخزون المستخدمين
            await db.execute('''
                CREATE TABLE IF NOT EXISTS user_inventory (
                    user_id INTEGER,
                    item_id INTEGER,
                    quantity INTEGER DEFAULT 1,
                    PRIMARY KEY (user_id, item_id)
                )
            ''')
            
            # جدول القروض
            await db.execute('''
                CREATE TABLE IF NOT EXISTS loans (
                    user_id INTEGER PRIMARY KEY,
                    principal REAL,
                    outstanding REAL,
                    interest_rate REAL DEFAULT 0.1,
                    loan_date DATE DEFAULT CURRENT_DATE
                )
            ''')
            
            # جدول الاستثمارات
            await db.execute('''
                CREATE TABLE IF NOT EXISTS investments (
                    user_id INTEGER,
                    amount REAL,
                    return_rate REAL,
                    investment_date DATE DEFAULT CURRENT_DATE,
                    last_payout DATE DEFAULT CURRENT_DATE
                )
            ''')
            
            # جدول الأسهم
            await db.execute('''
                CREATE TABLE IF NOT EXISTS stock_portfolio (
                    user_id INTEGER,
                    symbol TEXT,
                    quantity INTEGER,
                    average_price REAL,
                    PRIMARY KEY (user_id, symbol)
                )
            ''')
            
            await db.commit()
            
        # إضافة عناصر المتجر الافتراضية
        await self.setup_default_shop_items()
        self.db_initialized = True
        logger.info("تم إنشاء قاعدة البيانات بنجاح")
    
    async def setup_default_shop_items(self):
        """إضافة العناصر الافتراضية للمتجر"""
        default_items = [
            ("لقب مميز", "لقب خاص يظهر في ملفك الشخصي", 500, "ألقاب", "👑"),
            ("درع حماية", "حماية من الطرد لمدة يوم", 1000, "حماية", "🛡️"),
            ("نقاط خبرة إضافية", "100 نقطة خبرة فورية", 200, "ترقية", "⭐"),
            ("عملة ذهبية", "عملة نادرة للمجموعة", 2000, "مجموعة", "🪙"),
            ("جواهر", "جواهر ثمينة نادرة", 5000, "نادر", "💎")
        ]
        
        async with aiosqlite.connect(DATABASE_FILE) as db:
            for item in default_items:
                await db.execute('''
                    INSERT OR IGNORE INTO shop_items (name, description, price, category, emoji)
                    VALUES (?, ?, ?, ?, ?)
                ''', item)
            await db.commit()

    async def get_user_data(self, user_id):
        """جلب بيانات المستخدم من قاعدة البيانات"""
        async with aiosqlite.connect(DATABASE_FILE) as db:
            cursor = await db.execute(
                'SELECT * FROM users WHERE user_id = ?', (user_id,)
            )
            user_data = await cursor.fetchone()
            
            if not user_data:
                # إنشاء مستخدم جديد
                await db.execute('''
                    INSERT INTO users (user_id, username, balance)
                    VALUES (?, ?, ?)
                ''', (user_id, "مستخدم جديد", 1000))
                await db.commit()
                return await self.get_user_data(user_id)
            
            return user_data

    async def update_user_balance(self, user_id, amount):
        """تحديث رصيد المستخدم"""
        async with aiosqlite.connect(DATABASE_FILE) as db:
            await db.execute(
                'UPDATE users SET balance = balance + ? WHERE user_id = ?',
                (amount, user_id)
            )
            await db.commit()

    async def add_xp(self, user_id, xp_amount):
        """إضافة نقاط خبرة للمستخدم"""
        async with aiosqlite.connect(DATABASE_FILE) as db:
            user_data = await self.get_user_data(user_id)
            new_xp = user_data[4] + xp_amount  # XP is at index 4
            new_level = int(new_xp // 100) + 1  # كل 100 نقطة = مستوى جديد
            
            await db.execute(
                'UPDATE users SET xp = ?, level = ? WHERE user_id = ?',
                (new_xp, new_level, user_id)
            )
            await db.commit()
            
            return new_level > user_data[3]  # إرجاع True إذا ارتقى المستوى

# إنشاء مثيل البوت
arabic_bot = ArabicBot()

@bot.event
async def on_ready():
    """عند اتصال البوت بديسكورد"""
    if bot.user:
        logger.info(f'تم تسجيل الدخول باسم {bot.user.name}')
        logger.info(f'معرف البوت: {bot.user.id}')
    else:
        logger.info('البوت متصل ولكن لم يتم التعرف على المستخدم بعد')
    
    # إنشاء قاعدة البيانات
    await arabic_bot.init_database()
    
    # تغيير حالة البوت
    await bot.change_presence(
        activity=discord.Game(name="بوت عربي شامل | !مساعدة"),
        status=discord.Status.online
    )
    
    # بدء المهام الدورية
    if not daily_tasks.is_running():
        daily_tasks.start()
    
    print("🚀 البوت العربي جاهز للعمل!")

@bot.event
async def on_member_join(member):
    """عند انضمام عضو جديد"""
    # إنشاء حساب للعضو الجديد
    await arabic_bot.get_user_data(member.id)
    
    # رسالة ترحيب
    embed = discord.Embed(
        title="🌟 مرحباً بك في السيرفر!",
        description=f"أهلاً وسهلاً بك {member.mention} في عائلتنا الكريمة!\n"
                   f"استخدم `!مساعدة` لمعرفة الأوامر المتاحة",
        color=0x00ff00
    )
    if member.avatar:
        embed.set_thumbnail(url=member.avatar.url)
    else:
        embed.set_thumbnail(url=member.default_avatar.url)
    embed.add_field(name="💰 رصيدك الابتدائي", value="1000 عملة ذهبية", inline=True)
    embed.add_field(name="📈 مستواك", value="المستوى 1", inline=True)
    
    # إرسال الرسالة في قناة عامة
    for channel in member.guild.text_channels:
        if any(word in channel.name.lower() for word in ['عام', 'general', 'ترحيب', 'welcome']):
            await channel.send(embed=embed)
            break

@bot.event
async def on_message(message):
    """عند إرسال رسالة"""
    if message.author.bot:
        return
    
    # إضافة نقاط خبرة عشوائية
    if random.randint(1, 10) == 1:  # 10% احتمال
        level_up = await arabic_bot.add_xp(message.author.id, random.randint(1, 5))
        if level_up:
            user_data = await arabic_bot.get_user_data(message.author.id)
            embed = discord.Embed(
                title="🎉 ترقية في المستوى!",
                description=f"تهانينا {message.author.mention}! وصلت للمستوى {user_data[3]}",
                color=0xffd700
            )
            await message.channel.send(embed=embed, delete_after=10)
    
    await bot.process_commands(message)

# ===== أوامر النظام البنكي =====

@bot.command(name='رصيد', aliases=['balance', 'بنك'])
async def balance(ctx, member: Optional[discord.Member] = None):
    """عرض رصيد المستخدم"""
    target = member or ctx.author
    user_data = await arabic_bot.get_user_data(target.id)
    
    embed = discord.Embed(
        title="💰 النظام البنكي",
        color=0x00ff00
    )
    embed.add_field(
        name=f"رصيد {target.display_name}",
        value=f"💎 {user_data[2]:,.0f} عملة ذهبية",
        inline=False
    )
    if target.avatar:
        embed.set_thumbnail(url=target.avatar.url)
    else:
        embed.set_thumbnail(url=target.default_avatar.url)
    
    await ctx.send(embed=embed)

@bot.command(name='تحويل', aliases=['transfer', 'pay'])
async def transfer(ctx, member: discord.Member, amount: float):
    """تحويل أموال لعضو آخر"""
    if member.bot:
        await ctx.send("❌ لا يمكن تحويل الأموال للبوتات!")
        return
    
    if amount <= 0:
        await ctx.send("❌ يجب أن يكون المبلغ أكبر من صفر!")
        return
    
    sender_data = await arabic_bot.get_user_data(ctx.author.id)
    
    if sender_data[2] < amount:
        await ctx.send("❌ رصيدك غير كافي لهذا التحويل!")
        return
    
    # تنفيذ التحويل
    await arabic_bot.update_user_balance(ctx.author.id, -amount)
    await arabic_bot.update_user_balance(member.id, amount)
    
    # تسجيل المعاملة
    async with aiosqlite.connect(DATABASE_FILE) as db:
        await db.execute('''
            INSERT INTO transactions (from_user, to_user, amount, type, description)
            VALUES (?, ?, ?, ?, ?)
        ''', (ctx.author.id, member.id, amount, 'تحويل', f'تحويل من {ctx.author.display_name} إلى {member.display_name}'))
        await db.commit()
    
    embed = discord.Embed(
        title="✅ تم التحويل بنجاح",
        description=f"تم تحويل {amount:,.0f} عملة ذهبية من {ctx.author.mention} إلى {member.mention}",
        color=0x00ff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='يومي', aliases=['daily'])
async def daily(ctx):
    """مكافأة يومية"""
    user_data = await arabic_bot.get_user_data(ctx.author.id)
    today = datetime.now().date()
    
    # فحص إذا كان قد أخذ المكافأة اليوم
    if user_data[5] and str(user_data[5]) == str(today):
        next_daily = datetime.combine(today + timedelta(days=1), datetime.min.time())
        remaining = next_daily - datetime.now()
        hours, remainder = divmod(remaining.seconds, 3600)
        minutes, _ = divmod(remainder, 60)
        
        await ctx.send(f"⏰ لقد حصلت على مكافأتك اليومية بالفعل!\nالمكافأة التالية خلال: {hours} ساعة و {minutes} دقيقة")
        return
    
    # إعطاء المكافأة
    daily_amount = random.randint(100, 500)
    bonus_chance = random.randint(1, 10)
    
    if bonus_chance == 1:  # مكافأة مضاعفة
        daily_amount *= 2
        bonus_msg = "🎉 مكافأة مضاعفة!"
    else:
        bonus_msg = ""
    
    await arabic_bot.update_user_balance(ctx.author.id, daily_amount)
    
    # تحديث تاريخ آخر مكافأة
    async with aiosqlite.connect(DATABASE_FILE) as db:
        await db.execute(
            'UPDATE users SET last_daily = ? WHERE user_id = ?',
            (today, ctx.author.id)
        )
        await db.commit()
    
    embed = discord.Embed(
        title="🎁 المكافأة اليومية",
        description=f"حصلت على {daily_amount:,.0f} عملة ذهبية!\n{bonus_msg}",
        color=0xffd700
    )
    
    await ctx.send(embed=embed)

# ===== أوامر الإدارة =====

@bot.command(name='طرد', aliases=['kick'])
@commands.has_permissions(kick_members=True)
async def kick_member(ctx, member: discord.Member, *, reason="لم يتم تحديد السبب"):
    """طرد عضو من السيرفر"""
    if member.top_role >= ctx.author.top_role:
        await ctx.send("❌ لا يمكنك طرد هذا العضو!")
        return
    
    try:
        await member.kick(reason=reason)
        
        embed = discord.Embed(
            title="👢 تم طرد العضو",
            description=f"تم طرد {member.mention}",
            color=0xff9900
        )
        embed.add_field(name="السبب", value=reason, inline=False)
        embed.add_field(name="المشرف", value=ctx.author.mention, inline=True)
        
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        await ctx.send("❌ ليس لدي صلاحية لطرد هذا العضو!")

@bot.command(name='حظر', aliases=['ban'])
@commands.has_permissions(ban_members=True)
async def ban_member(ctx, member: discord.Member, *, reason="لم يتم تحديد السبب"):
    """حظر عضو من السيرفر"""
    if member.top_role >= ctx.author.top_role:
        await ctx.send("❌ لا يمكنك حظر هذا العضو!")
        return
    
    try:
        await member.ban(reason=reason)
        
        embed = discord.Embed(
            title="🔨 تم حظر العضو",
            description=f"تم حظر {member.mention}",
            color=0xff0000
        )
        embed.add_field(name="السبب", value=reason, inline=False)
        embed.add_field(name="المشرف", value=ctx.author.mention, inline=True)
        
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        await ctx.send("❌ ليس لدي صلاحية لحظر هذا العضو!")

@bot.command(name='تحذير', aliases=['warn'])
@commands.has_permissions(manage_messages=True)
async def warn_member(ctx, member: discord.Member, *, reason="لم يتم تحديد السبب"):
    """إعطاء تحذير لعضو"""
    if member.bot:
        await ctx.send("❌ لا يمكن تحذير البوتات!")
        return
    
    # إضافة التحذير لقاعدة البيانات
    async with aiosqlite.connect(DATABASE_FILE) as db:
        await db.execute('''
            INSERT INTO warnings (user_id, moderator_id, reason)
            VALUES (?, ?, ?)
        ''', (member.id, ctx.author.id, reason))
        
        await db.execute(
            'UPDATE users SET warnings = warnings + 1 WHERE user_id = ?',
            (member.id,)
        )
        
        await db.commit()
    
    user_data = await arabic_bot.get_user_data(member.id)
    warnings_count = user_data[7] + 1
    
    embed = discord.Embed(
        title="⚠️ تحذير",
        description=f"تم تحذير {member.mention}",
        color=0xff9900
    )
    embed.add_field(name="السبب", value=reason, inline=False)
    embed.add_field(name="المشرف", value=ctx.author.mention, inline=True)
    embed.add_field(name="عدد التحذيرات", value=f"{warnings_count}", inline=True)
    
    await ctx.send(embed=embed)
    
    # تحذير العضو بالخاص
    try:
        dm_embed = discord.Embed(
            title="⚠️ تحذير",
            description=f"تم تحذيرك في سيرفر {ctx.guild.name}",
            color=0xff9900
        )
        dm_embed.add_field(name="السبب", value=reason, inline=False)
        await member.send(embed=dm_embed)
    except:
        pass

@bot.command(name='كتم', aliases=['mute'])
@commands.has_permissions(manage_roles=True)
async def mute_member(ctx, member: discord.Member, duration: int = 10, *, reason="لم يتم تحديد السبب"):
    """كتم عضو لفترة محددة (بالدقائق)"""
    if member.top_role >= ctx.author.top_role:
        await ctx.send("❌ لا يمكنك كتم هذا العضو!")
        return
    
    try:
        # كتم العضو
        until = discord.utils.utcnow() + timedelta(minutes=duration)
        await member.timeout(until, reason=reason)
        
        embed = discord.Embed(
            title="🔇 تم كتم العضو",
            description=f"تم كتم {member.mention} لمدة {duration} دقيقة",
            color=0xff9900
        )
        embed.add_field(name="السبب", value=reason, inline=False)
        embed.add_field(name="المشرف", value=ctx.author.mention, inline=True)
        
        await ctx.send(embed=embed)
        
    except discord.Forbidden:
        await ctx.send("❌ ليس لدي صلاحية لكتم هذا العضو!")

# ===== الألعاب والترفيه =====

@bot.command(name='حجر_ورقة_مقص', aliases=['rps'])
async def rock_paper_scissors(ctx, choice=None):
    """لعبة حجر ورقة مقص"""
    if not choice:
        await ctx.send("استخدم: `!حجر_ورقة_مقص حجر` أو `ورقة` أو `مقص`")
        return
    
    choices = {
        'حجر': '🪨',
        'ورقة': '📄', 
        'مقص': '✂️'
    }
    
    if choice not in choices:
        await ctx.send("اختر: حجر، ورقة، أو مقص")
        return
    
    bot_choice = random.choice(list(choices.keys()))
    
    # تحديد النتيجة
    if choice == bot_choice:
        result = "تعادل! 🤝"
        reward = 50
    elif (choice == 'حجر' and bot_choice == 'مقص') or \
         (choice == 'ورقة' and bot_choice == 'حجر') or \
         (choice == 'مقص' and bot_choice == 'ورقة'):
        result = "فزت! 🎉"
        reward = 100
    else:
        result = "خسرت! 😅"
        reward = 25
    
    await arabic_bot.update_user_balance(ctx.author.id, reward)
    
    embed = discord.Embed(
        title="🎮 حجر ورقة مقص",
        color=0x00ff00
    )
    embed.add_field(name="اختيارك", value=f"{choices[choice]} {choice}", inline=True)
    embed.add_field(name="اختيار البوت", value=f"{choices[bot_choice]} {bot_choice}", inline=True)
    embed.add_field(name="النتيجة", value=f"{result}\nربحت {reward} عملة!", inline=False)
    
    await ctx.send(embed=embed)

@bot.command(name='تخمين_رقم', aliases=['guess'])
async def guess_number(ctx):
    """لعبة تخمين الرقم"""
    number = random.randint(1, 100)
    attempts = 0
    max_attempts = 6
    
    embed = discord.Embed(
        title="🎯 لعبة تخمين الرقم",
        description="خمن رقماً بين 1 و 100!\nلديك 6 محاولات",
        color=0x0099ff
    )
    await ctx.send(embed=embed)
    
    def check(message):
        return message.author == ctx.author and message.channel == ctx.channel
    
    while attempts < max_attempts:
        try:
            msg = await bot.wait_for('message', timeout=30, check=check)
            guess = int(msg.content)
            attempts += 1
            
            if guess == number:
                reward = (max_attempts - attempts + 1) * 50
                await arabic_bot.update_user_balance(ctx.author.id, reward)
                
                embed = discord.Embed(
                    title="🎉 مبروك!",
                    description=f"خمنت الرقم {number} في المحاولة {attempts}!\nربحت {reward} عملة!",
                    color=0x00ff00
                )
                await ctx.send(embed=embed)
                return
                
            elif guess < number:
                hint = "الرقم أكبر ⬆️"
            else:
                hint = "الرقم أصغر ⬇️"
            
            remaining = max_attempts - attempts
            if remaining > 0:
                await ctx.send(f"{hint}\nتبقى لك {remaining} محاولات")
            
        except (ValueError, asyncio.TimeoutError):
            await ctx.send("❌ يرجى إدخال رقم صحيح أو انتهت المهلة الزمنية!")
            return
    
    # انتهت المحاولات
    embed = discord.Embed(
        title="😅 انتهت المحاولات",
        description=f"الرقم كان {number}\nربحت 25 عملة للمحاولة!",
        color=0xff9900
    )
    await ctx.send(embed=embed)
    await arabic_bot.update_user_balance(ctx.author.id, 25)

@bot.command(name='سؤال', aliases=['trivia'])
async def trivia(ctx):
    """أسئلة ثقافية"""
    questions = [
        {
            "question": "ما هي عاصمة السعودية؟",
            "options": ["الرياض", "جدة", "الدمام", "مكة"],
            "answer": 0
        },
        {
            "question": "كم عدد أيام الأسبوع؟",
            "options": ["5", "6", "7", "8"],
            "answer": 2
        },
        {
            "question": "ما هو أكبر كوكب في المجموعة الشمسية؟",
            "options": ["المريخ", "المشتري", "زحل", "الأرض"],
            "answer": 1
        },
        {
            "question": "في أي قارة تقع مصر؟",
            "options": ["آسيا", "أوروبا", "أفريقيا", "أمريكا"],
            "answer": 2
        },
        {
            "question": "كم عدد أحرف الأبجدية العربية؟",
            "options": ["26", "28", "30", "32"],
            "answer": 1
        }
    ]
    
    question_data = random.choice(questions)
    
    embed = discord.Embed(
        title="📚 سؤال ثقافي",
        description=question_data["question"],
        color=0x0099ff
    )
    
    for i, option in enumerate(question_data["options"]):
        embed.add_field(name=f"{i+1}", value=option, inline=True)
    
    embed.set_footer(text="أرسل رقم الإجابة (1-4)")
    await ctx.send(embed=embed)
    
    def check(message):
        return message.author == ctx.author and message.channel == ctx.channel
    
    try:
        msg = await bot.wait_for('message', timeout=15, check=check)
        answer = int(msg.content) - 1
        
        if answer == question_data["answer"]:
            reward = 150
            await arabic_bot.update_user_balance(ctx.author.id, reward)
            await ctx.send(f"🎉 إجابة صحيحة! ربحت {reward} عملة!")
        else:
            correct_answer = question_data["options"][question_data["answer"]]
            await ctx.send(f"❌ إجابة خاطئة! الإجابة الصحيحة: {correct_answer}")
            
    except (ValueError, asyncio.TimeoutError):
        await ctx.send("⏰ انتهت المهلة الزمنية!")

# ===== نظام الملف الشخصي =====

@bot.command(name='ملفي', aliases=['profile'])
async def profile(ctx, member: Optional[discord.Member] = None):
    """عرض الملف الشخصي"""
    target = member or ctx.author
    user_data = await arabic_bot.get_user_data(target.id)
    
    # حساب التقدم للمستوى التالي
    current_xp = user_data[4]
    current_level = user_data[3]
    xp_for_next = (current_level * 100) - current_xp
    
    embed = discord.Embed(
        title=f"👤 ملف {target.display_name}",
        color=target.top_role.color
    )
    if target.avatar:
        embed.set_thumbnail(url=target.avatar.url)
    else:
        embed.set_thumbnail(url=target.default_avatar.url)
    
    embed.add_field(name="💎 الرصيد", value=f"{user_data[2]:,.0f} عملة", inline=True)
    embed.add_field(name="📈 المستوى", value=f"{current_level}", inline=True)
    embed.add_field(name="⭐ نقاط الخبرة", value=f"{current_xp}", inline=True)
    embed.add_field(name="🏆 السمعة", value=f"{user_data[8]}", inline=True)
    embed.add_field(name="⚠️ التحذيرات", value=f"{user_data[7]}", inline=True)
    embed.add_field(name="📅 تاريخ الانضمام", value=f"{user_data[6]}", inline=True)
    
    if xp_for_next > 0:
        embed.add_field(
            name="📊 التقدم للمستوى التالي", 
            value=f"{xp_for_next} نقطة متبقية", 
            inline=False
        )
    
    await ctx.send(embed=embed)

@bot.command(name='تصنيف', aliases=['leaderboard', 'top'])
async def leaderboard(ctx, category='رصيد'):
    """عرض تصنيف المستخدمين"""
    if category in ['رصيد', 'balance']:
        field = 'balance'
        title = "💰 أغنى الأعضاء"
        emoji = "💎"
    elif category in ['مستوى', 'level']:
        field = 'level'
        title = "📈 أعلى المستويات"
        emoji = "⭐"
    elif category in ['سمعة', 'reputation']:
        field = 'reputation'
        title = "🏆 أعلى سمعة"
        emoji = "👑"
    else:
        await ctx.send("الفئات المتاحة: رصيد، مستوى، سمعة")
        return
    
    async with aiosqlite.connect(DATABASE_FILE) as db:
        cursor = await db.execute(f'''
            SELECT user_id, username, {field} FROM users 
            ORDER BY {field} DESC LIMIT 10
        ''')
        top_users = await cursor.fetchall()
    
    if not top_users:
        await ctx.send("لا توجد بيانات متاحة!")
        return
    
    embed = discord.Embed(
        title=title,
        color=0xffd700
    )
    
    for i, (user_id, username, value) in enumerate(top_users, 1):
        try:
            user = bot.get_user(user_id)
            name = user.display_name if user else username
        except:
            name = username
            
        embed.add_field(
            name=f"{i}. {name}",
            value=f"{emoji} {value:,.0f}" if field == 'balance' else f"{emoji} {value}",
            inline=False
        )
    
    await ctx.send(embed=embed)

# ===== نظام المتجر =====

@bot.command(name='متجر', aliases=['shop'])
async def shop(ctx, page: int = 1):
    """عرض متجر العناصر"""
    items_per_page = 5
    offset = (page - 1) * items_per_page
    
    async with aiosqlite.connect(DATABASE_FILE) as db:
        cursor = await db.execute('''
            SELECT * FROM shop_items LIMIT ? OFFSET ?
        ''', (items_per_page, offset))
        items = await cursor.fetchall()
        
        cursor = await db.execute('SELECT COUNT(*) FROM shop_items')
        count_result = await cursor.fetchone()
        total_items = count_result[0] if count_result else 0
    
    if not items:
        await ctx.send("لا توجد عناصر في المتجر!")
        return
    
    total_pages = (total_items + items_per_page - 1) // items_per_page
    
    embed = discord.Embed(
        title="🏪 المتجر",
        description=f"الصفحة {page} من {total_pages}",
        color=0x9932cc
    )
    
    for item in items:
        item_id, name, description, price, category, emoji = item
        embed.add_field(
            name=f"{emoji} {name} (#{item_id})",
            value=f"{description}\n💰 السعر: {price:,.0f} عملة\n📁 القسم: {category}",
            inline=False
        )
    
    embed.set_footer(text="استخدم !شراء <رقم_العنصر> للشراء")
    await ctx.send(embed=embed)

@bot.command(name='شراء', aliases=['buy'])
async def buy_item(ctx, item_id: int):
    """شراء عنصر من المتجر"""
    user_data = await arabic_bot.get_user_data(ctx.author.id)
    
    async with aiosqlite.connect(DATABASE_FILE) as db:
        cursor = await db.execute(
            'SELECT * FROM shop_items WHERE id = ?', (item_id,)
        )
        item = await cursor.fetchone()
        
        if not item:
            await ctx.send("❌ العنصر غير موجود!")
            return
        
        _, name, description, price, category, emoji = item
        
        if user_data[2] < price:
            await ctx.send(f"❌ رصيدك غير كافي! تحتاج {price:,.0f} عملة")
            return
        
        # تنفيذ الشراء
        await arabic_bot.update_user_balance(ctx.author.id, -price)
        
        # إضافة العنصر للمخزون
        await db.execute('''
            INSERT OR REPLACE INTO user_inventory (user_id, item_id, quantity)
            VALUES (?, ?, COALESCE((SELECT quantity FROM user_inventory WHERE user_id = ? AND item_id = ?), 0) + 1)
        ''', (ctx.author.id, item_id, ctx.author.id, item_id))
        
        await db.commit()
    
    embed = discord.Embed(
        title="✅ تم الشراء بنجاح",
        description=f"اشتريت {emoji} {name} بـ {price:,.0f} عملة",
        color=0x00ff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='مخزوني', aliases=['inventory'])
async def inventory(ctx):
    """عرض مخزون المستخدم"""
    async with aiosqlite.connect(DATABASE_FILE) as db:
        cursor = await db.execute('''
            SELECT si.name, si.emoji, ui.quantity, si.category
            FROM user_inventory ui
            JOIN shop_items si ON ui.item_id = si.id
            WHERE ui.user_id = ?
        ''', (ctx.author.id,))
        inventory_items = await cursor.fetchall()
    
    if not inventory_items:
        await ctx.send("مخزونك فارغ! تسوق من المتجر باستخدام `!متجر`")
        return
    
    embed = discord.Embed(
        title=f"🎒 مخزون {ctx.author.display_name}",
        color=0x9932cc
    )
    
    for name, emoji, quantity, category in inventory_items:
        embed.add_field(
            name=f"{emoji} {name}",
            value=f"الكمية: {quantity}\nالقسم: {category}",
            inline=True
        )
    
    await ctx.send(embed=embed)

# ===== أوامر المجتمع =====

@bot.command(name='معلومات_السيرفر', aliases=['serverinfo'])
async def server_info(ctx):
    """معلومات السيرفر"""
    guild = ctx.guild
    
    embed = discord.Embed(
        title=f"📊 معلومات {guild.name}",
        color=0x0099ff
    )
    
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    
    embed.add_field(name="👑 المالك", value=guild.owner.mention, inline=True)
    embed.add_field(name="👥 الأعضاء", value=guild.member_count, inline=True)
    embed.add_field(name="📅 تاريخ الإنشاء", value=guild.created_at.strftime("%Y-%m-%d"), inline=True)
    embed.add_field(name="💬 القنوات النصية", value=len(guild.text_channels), inline=True)
    embed.add_field(name="🔊 القنوات الصوتية", value=len(guild.voice_channels), inline=True)
    embed.add_field(name="🎭 الأدوار", value=len(guild.roles), inline=True)
    
    await ctx.send(embed=embed)

@bot.command(name='نكتة', aliases=['joke'])
async def joke(ctx):
    """نكت عربية"""
    jokes = [
        "لماذا ذهب الكمبيوتر إلى الطبيب؟ لأن به فيروس! 😄",
        "ما الفرق بين البرمجة والسحر؟ في السحر، الأشياء تعمل! 🪄",
        "لماذا يحب المبرمجون الظلام؟ لأن الأضواء تسبب أخطاء! 💡",
        "كيف يشرب المبرمج الشاي؟ بايت بايت! ☕",
        "لماذا لا يثق المبرمجون في الأدراج؟ لأنها قابلة للإغلاق! 🗄️"
    ]
    
    joke = random.choice(jokes)
    
    embed = discord.Embed(
        title="😂 نكتة اليوم",
        description=joke,
        color=0xffff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='حكمة', aliases=['quote'])
async def wisdom(ctx):
    """حكم وأقوال"""
    quotes = [
        "النجاح لا يأتي من السهولة، بل من المثابرة 💪",
        "العلم نور والجهل ظلام 📚",
        "من جد وجد ومن زرع حصد 🌱",
        "الصبر مفتاح الفرج 🗝️",
        "التفاؤل يضيء طريق النجاح ✨",
        "العمل الجماعي يحقق المعجزات 🤝",
        "الإبداع يبدأ بحلم جميل 🌟"
    ]
    
    quote = random.choice(quotes)
    
    embed = discord.Embed(
        title="💭 حكمة اليوم",
        description=quote,
        color=0x8A2BE2
    )
    
    await ctx.send(embed=embed)

# ===== نظام المساعدة =====

@bot.command(name='مساعدة', aliases=['help'])
async def help_command(ctx, category=None):
    """نظام المساعدة الشامل"""
    if not category:
        embed = discord.Embed(
            title="📖 مساعدة البوت العربي",
            description="اختر فئة من الفئات التالية:",
            color=0x0099ff
        )
        
        categories = {
            "💰 البنك": "أوامر النظام البنكي والاقتصادي",
            "🛡️ الإدارة": "أوامر إدارة السيرفر والأعضاء", 
            "🎮 الألعاب": "ألعاب ترفيهية ومسابقات",
            "👤 الملف": "أوامر الملف الشخصي والتقدم",
            "🏪 المتجر": "متجر العناصر والمخزون",
            "🌟 المجتمع": "أوامر المجتمع والترفيه"
        }
        
        for cat, desc in categories.items():
            embed.add_field(name=cat, value=desc, inline=False)
        
        embed.set_footer(text="استخدم !مساعدة <الفئة> لعرض أوامر فئة معينة")
        
    elif category in ['بنك', 'bank', 'البنك']:
        embed = discord.Embed(
            title="💰 أوامر النظام البنكي",
            color=0x00ff00
        )
        
        bank_commands = [
            ("!رصيد", "عرض رصيدك أو رصيد عضو آخر"),
            ("!تحويل <العضو> <المبلغ>", "تحويل أموال لعضو آخر"),
            ("!يومي", "الحصول على المكافأة اليومية"),
        ]
        
        for cmd, desc in bank_commands:
            embed.add_field(name=cmd, value=desc, inline=False)
    
    elif category in ['إدارة', 'moderation', 'الإدارة']:
        embed = discord.Embed(
            title="🛡️ أوامر الإدارة",
            color=0xff9900
        )
        
        mod_commands = [
            ("!طرد <العضو> [السبب]", "طرد عضو من السيرفر"),
            ("!حظر <العضو> [السبب]", "حظر عضو من السيرفر"),
            ("!تحذير <العضو> [السبب]", "إعطاء تحذير لعضو"),
            ("!كتم <العضو> [المدة] [السبب]", "كتم عضو لفترة محددة"),
        ]
        
        for cmd, desc in mod_commands:
            embed.add_field(name=cmd, value=desc, inline=False)
    
    elif category in ['ألعاب', 'games', 'الألعاب']:
        embed = discord.Embed(
            title="🎮 الألعاب والترفيه",
            color=0xff00ff
        )
        
        game_commands = [
            ("!حجر_ورقة_مقص <الاختيار>", "لعبة حجر ورقة مقص"),
            ("!تخمين_رقم", "لعبة تخمين رقم من 1-100"),
            ("!سؤال", "أسئلة ثقافية"),
        ]
        
        for cmd, desc in game_commands:
            embed.add_field(name=cmd, value=desc, inline=False)
    
    elif category in ['ملف', 'profile', 'الملف']:
        embed = discord.Embed(
            title="👤 أوامر الملف الشخصي",
            color=0x9932cc
        )
        
        profile_commands = [
            ("!ملفي [العضو]", "عرض الملف الشخصي"),
            ("!تصنيف [الفئة]", "عرض تصنيف الأعضاء"),
        ]
        
        for cmd, desc in profile_commands:
            embed.add_field(name=cmd, value=desc, inline=False)
    
    elif category in ['متجر', 'shop', 'المتجر']:
        embed = discord.Embed(
            title="🏪 أوامر المتجر",
            color=0x8A2BE2
        )
        
        shop_commands = [
            ("!متجر [الصفحة]", "عرض متجر العناصر"),
            ("!شراء <رقم_العنصر>", "شراء عنصر من المتجر"),
            ("!مخزوني", "عرض مخزونك"),
        ]
        
        for cmd, desc in shop_commands:
            embed.add_field(name=cmd, value=desc, inline=False)
    
    elif category in ['مجتمع', 'community', 'المجتمع']:
        embed = discord.Embed(
            title="🌟 أوامر المجتمع",
            color=0x00ffff
        )
        
        community_commands = [
            ("!معلومات_السيرفر", "معلومات عن السيرفر"),
            ("!نكتة", "نكتة عشوائية"),
            ("!حكمة", "حكمة أو قول مأثور"),
        ]
        
        for cmd, desc in community_commands:
            embed.add_field(name=cmd, value=desc, inline=False)
    
    else:
        await ctx.send("فئة غير صحيحة! استخدم `!مساعدة` لعرض جميع الفئات")
        return
    
    await ctx.send(embed=embed)

# ===== أوامر الاقتصاد المتقدمة =====

@bot.command(name='استثمار', aliases=['invest'])
async def invest(ctx, amount: float):
    """استثمار الأموال مع عائد يومي"""
    if amount <= 0:
        await ctx.send("❌ يجب أن يكون المبلغ أكبر من صفر!")
        return
    
    user_data = await arabic_bot.get_user_data(ctx.author.id)
    if user_data[2] < amount:
        await ctx.send("❌ رصيدك غير كافي للاستثمار!")
        return
    
    # خصم المبلغ وإضافة الاستثمار
    await arabic_bot.update_user_balance(ctx.author.id, -amount)
    
    # حساب العائد (5-15% يومياً)
    return_rate = random.uniform(0.05, 0.15)
    daily_return = amount * return_rate
    
    embed = discord.Embed(
        title="📈 استثمار ناجح",
        description=f"استثمرت {amount:,.0f} عملة\nالعائد المتوقع: {daily_return:,.0f} عملة يومياً",
        color=0x00ff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='قرض', aliases=['loan'])
async def loan(ctx, amount: float):
    """طلب قرض من البنك"""
    if amount <= 0 or amount > 10000:
        await ctx.send("❌ مبلغ القرض يجب أن يكون بين 1-10000 عملة!")
        return
    
    user_data = await arabic_bot.get_user_data(ctx.author.id)
    
    # فحص إذا كان لديه قرض سابق
    if user_data[2] < 0:
        await ctx.send("❌ لديك قرض سابق! يجب سداده أولاً")
        return
    
    # إعطاء القرض بفائدة 10%
    loan_with_interest = amount * 1.1
    await arabic_bot.update_user_balance(ctx.author.id, amount)
    
    embed = discord.Embed(
        title="💳 تمت الموافقة على القرض",
        description=f"حصلت على قرض بقيمة {amount:,.0f} عملة\nالمبلغ المطلوب سداده: {loan_with_interest:,.0f} عملة",
        color=0x0099ff
    )
    
    await ctx.send(embed=embed)

@bot.command(name='سداد', aliases=['payback'])
async def payback(ctx, amount: float):
    """سداد جزء من القرض"""
    user_data = await arabic_bot.get_user_data(ctx.author.id)
    
    if user_data[2] < amount:
        await ctx.send("❌ رصيدك غير كافي للسداد!")
        return
    
    await arabic_bot.update_user_balance(ctx.author.id, -amount)
    
    embed = discord.Embed(
        title="✅ تم السداد",
        description=f"تم سداد {amount:,.0f} عملة من القرض",
        color=0x00ff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='أسهم', aliases=['stocks'])
async def stocks(ctx):
    """عرض السوق المالي"""
    stocks = [
        {"name": "شركة التقنية", "symbol": "TECH", "price": random.randint(100, 500)},
        {"name": "شركة الطاقة", "symbol": "ENRG", "price": random.randint(80, 300)},
        {"name": "البنك الأهلي", "symbol": "BANK", "price": random.randint(150, 400)},
        {"name": "شركة التجارة", "symbol": "TRAD", "price": random.randint(120, 350)},
        {"name": "شركة الصناعة", "symbol": "INDU", "price": random.randint(90, 280)}
    ]
    
    embed = discord.Embed(title="📊 السوق المالي", color=0x0099ff)
    
    for stock in stocks:
        change = random.choice(["+", "-"])
        change_percent = random.uniform(0.5, 5.0)
        embed.add_field(
            name=f"{stock['symbol']} - {stock['name']}", 
            value=f"💰 {stock['price']} عملة {change}{change_percent:.1f}%", 
            inline=True
        )
    
    await ctx.send(embed=embed)

@bot.command(name='شراء_سهم', aliases=['buy_stock'])
async def buy_stock(ctx, symbol: str, quantity: int):
    """شراء أسهم"""
    if quantity <= 0:
        await ctx.send("❌ الكمية يجب أن تكون أكبر من صفر!")
        return
    
    # سعر وهمي للأسهم
    stock_price = random.randint(100, 500)
    total_cost = stock_price * quantity
    
    user_data = await arabic_bot.get_user_data(ctx.author.id)
    if user_data[2] < total_cost:
        await ctx.send("❌ رصيدك غير كافي لشراء هذه الأسهم!")
        return
    
    await arabic_bot.update_user_balance(ctx.author.id, -total_cost)
    
    embed = discord.Embed(
        title="📈 شراء أسهم ناجح",
        description=f"اشتريت {quantity} سهم من {symbol}\nبتكلفة إجمالية: {total_cost:,.0f} عملة",
        color=0x00ff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='أعمال', aliases=['business'])
async def business(ctx):
    """بدء مشروع تجاري"""
    businesses = [
        {"name": "محل بقالة", "cost": 5000, "daily_income": 200},
        {"name": "مطعم", "cost": 15000, "daily_income": 800},
        {"name": "مصنع", "cost": 50000, "daily_income": 2500},
        {"name": "بنك", "cost": 100000, "daily_income": 6000}
    ]
    
    embed = discord.Embed(title="🏢 المشاريع التجارية المتاحة", color=0x9932cc)
    
    for i, business in enumerate(businesses, 1):
        embed.add_field(
            name=f"{i}. {business['name']}", 
            value=f"💰 التكلفة: {business['cost']:,} عملة\n📈 الدخل اليومي: {business['daily_income']:,} عملة", 
            inline=False
        )
    
    embed.set_footer(text="استخدم !شراء_مشروع <الرقم> لشراء مشروع")
    await ctx.send(embed=embed)

@bot.command(name='كازينو', aliases=['casino'])
async def casino(ctx, game_type: str, bet: float):
    """ألعاب الكازينو"""
    if bet <= 0:
        await ctx.send("❌ مبلغ الرهان يجب أن يكون أكبر من صفر!")
        return
    
    user_data = await arabic_bot.get_user_data(ctx.author.id)
    if user_data[2] < bet:
        await ctx.send("❌ رصيدك غير كافي للمراهنة!")
        return
    
    if game_type == "سلوتس":
        # لعبة السلوتس
        symbols = ["🍎", "🍊", "🍋", "🍇", "💎", "⭐"]
        result = [random.choice(symbols) for _ in range(3)]
        
        if result[0] == result[1] == result[2]:
            if result[0] == "💎":
                winnings = bet * 10
                message = "💎💎💎 جاكبوت!"
            else:
                winnings = bet * 3
                message = "🎉 فوز كبير!"
        elif result[0] == result[1] or result[1] == result[2]:
            winnings = bet * 1.5
            message = "✨ فوز صغير!"
        else:
            winnings = -bet
            message = "😔 حظ أفضل المرة القادمة"
        
        await arabic_bot.update_user_balance(ctx.author.id, winnings)
        
        embed = discord.Embed(
            title="🎰 سلوتس الكازينو",
            description=f"{''.join(result)}\n{message}\n{'ربحت' if winnings > 0 else 'خسرت'} {abs(winnings):,.0f} عملة",
            color=0xff6b9d
        )
        
        await ctx.send(embed=embed)

@bot.command(name='تأمين', aliases=['insurance'])
async def insurance(ctx):
    """شراء تأمين ضد الخسائر"""
    insurance_cost = 1000
    user_data = await arabic_bot.get_user_data(ctx.author.id)
    
    if user_data[2] < insurance_cost:
        await ctx.send("❌ رصيدك غير كافي لشراء التأمين!")
        return
    
    await arabic_bot.update_user_balance(ctx.author.id, -insurance_cost)
    
    embed = discord.Embed(
        title="🛡️ تأمين شامل",
        description=f"اشتريت تأميناً بقيمة {insurance_cost} عملة\nيحميك من خسارة 50% من أموالك في الألعاب",
        color=0x00ff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='ضريبة', aliases=['tax'])
@commands.has_permissions(administrator=True)
async def tax(ctx, percentage: float):
    """فرض ضريبة على الأغنياء"""
    if percentage <= 0 or percentage > 20:
        await ctx.send("❌ نسبة الضريبة يجب أن تكون بين 0.1% و 20%!")
        return
    
    # تطبيق الضريبة على الأعضاء الذين لديهم أكثر من 10000 عملة
    async with aiosqlite.connect(DATABASE_FILE) as db:
        cursor = await db.execute('SELECT user_id, balance FROM users WHERE balance > 10000')
        rich_users = await cursor.fetchall()
        
        total_tax = 0
        for user_id, balance in rich_users:
            tax_amount = balance * (percentage / 100)
            await db.execute('UPDATE users SET balance = balance - ? WHERE user_id = ?', (tax_amount, user_id))
            total_tax += tax_amount
        
        await db.commit()
    
    embed = discord.Embed(
        title="🏛️ جباية الضرائب",
        description=f"تم تحصيل {percentage}% ضريبة من الأغنياء\nإجمالي المحصل: {total_tax:,.0f} عملة",
        color=0xffd700
    )
    
    await ctx.send(embed=embed)

# ===== أوامر الإدارة المتقدمة =====

@bot.command(name='قفل_قناة', aliases=['lock'])
@commands.has_permissions(manage_channels=True)
async def lock_channel(ctx, channel: discord.TextChannel = None):
    """قفل قناة نصية"""
    channel = channel or ctx.channel
    
    overwrite = channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = False
    await channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    
    embed = discord.Embed(
        title="🔒 تم قفل القناة",
        description=f"تم قفل {channel.mention} بواسطة {ctx.author.mention}",
        color=0xff9900
    )
    
    await ctx.send(embed=embed)

@bot.command(name='فتح_قناة', aliases=['unlock'])
@commands.has_permissions(manage_channels=True)
async def unlock_channel(ctx, channel: discord.TextChannel = None):
    """فتح قناة نصية"""
    channel = channel or ctx.channel
    
    overwrite = channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = True
    await channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    
    embed = discord.Embed(
        title="🔓 تم فتح القناة",
        description=f"تم فتح {channel.mention} بواسطة {ctx.author.mention}",
        color=0x00ff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='مسح_رسائل', aliases=['purge', 'clear'])
@commands.has_permissions(manage_messages=True)
async def purge_messages(ctx, amount: int):
    """مسح عدد من الرسائل"""
    if amount <= 0 or amount > 100:
        await ctx.send("❌ العدد يجب أن يكون بين 1 و 100!")
        return
    
    deleted = await ctx.channel.purge(limit=amount + 1)  # +1 لحذف أمر المسح أيضاً
    
    embed = discord.Embed(
        title="🗑️ تم مسح الرسائل",
        description=f"تم مسح {len(deleted) - 1} رسالة بواسطة {ctx.author.mention}",
        color=0xff9900
    )
    
    msg = await ctx.send(embed=embed)
    await asyncio.sleep(5)
    await msg.delete()

@bot.command(name='إبطاء', aliases=['slowmode'])
@commands.has_permissions(manage_channels=True)
async def slowmode(ctx, seconds: int):
    """تفعيل وضع الإبطاء"""
    if seconds < 0 or seconds > 21600:  # 6 ساعات كحد أقصى
        await ctx.send("❌ الوقت يجب أن يكون بين 0 و 21600 ثانية!")
        return
    
    await ctx.channel.edit(slowmode_delay=seconds)
    
    if seconds == 0:
        message = "تم إلغاء وضع الإبطاء"
    else:
        message = f"تم تفعيل وضع الإبطاء: {seconds} ثانية بين الرسائل"
    
    embed = discord.Embed(
        title="⏱️ وضع الإبطاء",
        description=message,
        color=0x0099ff
    )
    
    await ctx.send(embed=embed)

@bot.command(name='نسخ_قناة', aliases=['clone'])
@commands.has_permissions(manage_channels=True)
async def clone_channel(ctx, channel: discord.TextChannel = None):
    """نسخ قناة"""
    channel = channel or ctx.channel
    
    new_channel = await channel.clone(name=f"نسخة-{channel.name}")
    
    embed = discord.Embed(
        title="📋 تم نسخ القناة",
        description=f"تم إنشاء نسخة من {channel.mention} باسم {new_channel.mention}",
        color=0x00ff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='إحصائيات_الإدارة', aliases=['mod_stats'])
@commands.has_permissions(kick_members=True)
async def mod_stats(ctx):
    """إحصائيات الإدارة"""
    async with aiosqlite.connect(DATABASE_FILE) as db:
        # عدد التحذيرات
        cursor = await db.execute('SELECT COUNT(*) FROM warnings')
        warnings_count = (await cursor.fetchone())[0]
        
        # عدد المحذرين
        cursor = await db.execute('SELECT COUNT(DISTINCT user_id) FROM warnings')
        warned_users = (await cursor.fetchone())[0]
    
    embed = discord.Embed(
        title="📊 إحصائيات الإدارة",
        color=0x0099ff
    )
    embed.add_field(name="⚠️ إجمالي التحذيرات", value=f"{warnings_count}", inline=True)
    embed.add_field(name="👥 الأعضاء المحذرون", value=f"{warned_users}", inline=True)
    embed.add_field(name="📈 الأعضاء", value=f"{ctx.guild.member_count}", inline=True)
    
    await ctx.send(embed=embed)

@bot.command(name='قائمة_المحظورين', aliases=['banlist'])
@commands.has_permissions(ban_members=True)
async def ban_list(ctx):
    """عرض قائمة المحظورين"""
    bans = []
    async for ban_entry in ctx.guild.bans():
        bans.append(f"• {ban_entry.user.name}#{ban_entry.user.discriminator}")
    
    if not bans:
        await ctx.send("✅ لا يوجد أعضاء محظورون في السيرفر")
        return
    
    embed = discord.Embed(
        title="🔨 قائمة المحظورين",
        description="\n".join(bans[:20]),  # أول 20 محظور
        color=0xff0000
    )
    
    if len(bans) > 20:
        embed.set_footer(text=f"وأعضاء آخرون... (إجمالي: {len(bans)})")
    
    await ctx.send(embed=embed)

@bot.command(name='معلومات_عضو', aliases=['userinfo'])
async def user_info(ctx, member: discord.Member = None):
    """معلومات مفصلة عن عضو"""
    member = member or ctx.author
    
    embed = discord.Embed(
        title=f"ℹ️ معلومات {member.display_name}",
        color=member.top_role.color
    )
    
    if member.avatar:
        embed.set_thumbnail(url=member.avatar.url)
    
    embed.add_field(name="👤 الاسم الكامل", value=f"{member.name}#{member.discriminator}", inline=True)
    embed.add_field(name="🆔 المعرف", value=member.id, inline=True)
    embed.add_field(name="📅 تاريخ الانضمام للديسكورد", value=member.created_at.strftime("%Y-%m-%d"), inline=True)
    embed.add_field(name="📅 تاريخ الانضمام للسيرفر", value=member.joined_at.strftime("%Y-%m-%d"), inline=True)
    embed.add_field(name="🎭 أعلى رول", value=member.top_role.mention, inline=True)
    embed.add_field(name="🤖 بوت؟", value="نعم" if member.bot else "لا", inline=True)
    
    await ctx.send(embed=embed)

# ===== ألعاب متقدمة =====

@bot.command(name='بلاك_جاك', aliases=['blackjack', '21'])
async def blackjack(ctx, bet: float):
    """لعبة البلاك جاك"""
    if bet <= 0:
        await ctx.send("❌ مبلغ الرهان يجب أن يكون أكبر من صفر!")
        return
    
    user_data = await arabic_bot.get_user_data(ctx.author.id)
    if user_data[2] < bet:
        await ctx.send("❌ رصيدك غير كافي للمراهنة!")
        return
    
    # بطاقات اللعبة
    cards = [2, 3, 4, 5, 6, 7, 8, 9, 10, 'J', 'Q', 'K', 'A'] * 4
    random.shuffle(cards)
    
    player_cards = [cards.pop(), cards.pop()]
    dealer_cards = [cards.pop(), cards.pop()]
    
    def card_value(cards):
        value = 0
        aces = 0
        for card in cards:
            if card in ['J', 'Q', 'K']:
                value += 10
            elif card == 'A':
                aces += 1
                value += 11
            else:
                value += card
        
        while value > 21 and aces:
            value -= 10
            aces -= 1
        
        return value
    
    player_value = card_value(player_cards)
    dealer_value = card_value(dealer_cards)
    
    # نتيجة اللعبة
    if player_value == 21:
        result = "🎉 بلاك جاك! فزت!"
        winnings = bet * 1.5
    elif player_value > 21:
        result = "💥 تجاوزت 21! خسرت!"
        winnings = -bet
    elif dealer_value > 21:
        result = "🎉 الديلر تجاوز 21! فزت!"
        winnings = bet
    elif player_value > dealer_value:
        result = "🎉 فزت!"
        winnings = bet
    elif player_value < dealer_value:
        result = "😔 خسرت!"
        winnings = -bet
    else:
        result = "🤝 تعادل!"
        winnings = 0
    
    await arabic_bot.update_user_balance(ctx.author.id, winnings)
    
    embed = discord.Embed(
        title="🃏 بلاك جاك",
        description=f"بطاقاتك: {player_cards} (المجموع: {player_value})\n"
                   f"بطاقات الديلر: {dealer_cards} (المجموع: {dealer_value})\n\n"
                   f"{result}\n"
                   f"الرصيد: {'زاد' if winnings > 0 else 'نقص' if winnings < 0 else 'لم يتغير'} {abs(winnings):,.0f} عملة",
        color=0x00ff00 if winnings >= 0 else 0xff0000
    )
    
    await ctx.send(embed=embed)

@bot.command(name='سباق_الخيول', aliases=['horse_race'])
async def horse_race(ctx, horse_number: int, bet: float):
    """سباق الخيول"""
    if horse_number < 1 or horse_number > 5:
        await ctx.send("❌ اختر حصان من 1 إلى 5!")
        return
    
    if bet <= 0:
        await ctx.send("❌ مبلغ الرهان يجب أن يكون أكبر من صفر!")
        return
    
    user_data = await arabic_bot.get_user_data(ctx.author.id)
    if user_data[2] < bet:
        await ctx.send("❌ رصيدك غير كافي للمراهنة!")
        return
    
    # أسماء الخيول
    horses = ["البرق ⚡", "العاصفة 🌪️", "النجم ⭐", "الصاروخ 🚀", "الأسطورة 🏆"]
    
    # محاكاة السباق
    winner = random.randint(1, 5)
    
    if horse_number == winner:
        winnings = bet * 4  # مضاعف 4x للفوز
        result = f"🏆 فاز حصانك {horses[horse_number-1]}!"
    else:
        winnings = -bet
        result = f"😔 فاز الحصان {horses[winner-1]}"
    
    await arabic_bot.update_user_balance(ctx.author.id, winnings)
    
    embed = discord.Embed(
        title="🐎 سباق الخيول",
        description=f"اخترت: {horses[horse_number-1]}\n"
                   f"الفائز: {horses[winner-1]}\n\n"
                   f"{result}\n"
                   f"{'ربحت' if winnings > 0 else 'خسرت'} {abs(winnings):,.0f} عملة",
        color=0x00ff00 if winnings > 0 else 0xff0000
    )
    
    await ctx.send(embed=embed)

@bot.command(name='صيد_السمك', aliases=['fishing'])
async def fishing(ctx):
    """لعبة صيد السمك"""
    # أنواع الأسماك مع العوائد
    fish_types = [
        {"name": "سمكة صغيرة 🐟", "value": 10, "chance": 40},
        {"name": "سمك القرش 🦈", "value": 100, "chance": 5},
        {"name": "سمك التونة 🐠", "value": 50, "chance": 15},
        {"name": "أخطبوط 🐙", "value": 75, "chance": 10},
        {"name": "كنز مدفون 💰", "value": 200, "chance": 3},
        {"name": "حذاء قديم 👟", "value": 1, "chance": 27}
    ]
    
    # اختيار السمك بناءً على الاحتمالات
    rand = random.randint(1, 100)
    cumulative = 0
    
    for fish in fish_types:
        cumulative += fish["chance"]
        if rand <= cumulative:
            caught = fish
            break
    
    await arabic_bot.update_user_balance(ctx.author.id, caught["value"])
    
    embed = discord.Embed(
        title="🎣 صيد السمك",
        description=f"أمسكت: {caught['name']}\nربحت: {caught['value']} عملة!",
        color=0x0099ff
    )
    
    await ctx.send(embed=embed)

@bot.command(name='معركة', aliases=['fight'])
async def fight(ctx, opponent: discord.Member):
    """معركة مع عضو آخر"""
    if opponent == ctx.author:
        await ctx.send("❌ لا يمكنك محاربة نفسك!")
        return
    
    if opponent.bot:
        await ctx.send("❌ لا يمكن محاربة البوتات!")
        return
    
    # إحصائيات القتال
    attacker_power = random.randint(50, 100)
    defender_power = random.randint(50, 100)
    
    if attacker_power > defender_power:
        winner = ctx.author
        loser = opponent
        reward = 100
    elif defender_power > attacker_power:
        winner = opponent
        loser = ctx.author
        reward = 100
    else:
        embed = discord.Embed(
            title="⚔️ معركة ملحمية",
            description=f"معركة بين {ctx.author.mention} و {opponent.mention}\nالنتيجة: تعادل! 🤝",
            color=0xffff00
        )
        await ctx.send(embed=embed)
        return
    
    await arabic_bot.update_user_balance(winner.id, reward)
    
    embed = discord.Embed(
        title="⚔️ معركة ملحمية",
        description=f"معركة بين {ctx.author.mention} و {opponent.mention}\n"
                   f"الفائز: {winner.mention} 🏆\n"
                   f"المكافأة: {reward} عملة",
        color=0xff6b9d
    )
    
    await ctx.send(embed=embed)

@bot.command(name='تعدين', aliases=['mining'])
async def mining(ctx):
    """تعدين الموارد"""
    resources = [
        {"name": "ذهب", "emoji": "🥇", "value": 150, "chance": 10},
        {"name": "فضة", "emoji": "🥈", "value": 75, "chance": 20},
        {"name": "نحاس", "emoji": "🥉", "value": 25, "chance": 35},
        {"name": "حجر", "emoji": "🪨", "value": 5, "chance": 35}
    ]
    
    # اختيار المورد
    rand = random.randint(1, 100)
    cumulative = 0
    
    for resource in resources:
        cumulative += resource["chance"]
        if rand <= cumulative:
            found = resource
            break
    
    await arabic_bot.update_user_balance(ctx.author.id, found["value"])
    
    embed = discord.Embed(
        title="⛏️ التعدين",
        description=f"وجدت: {found['emoji']} {found['name']}\nربحت: {found['value']} عملة!",
        color=0x8b4513
    )
    
    await ctx.send(embed=embed)

# ===== أوامر اجتماعية ومجتمعية =====

@bot.command(name='زواج', aliases=['marry'])
async def marry(ctx, partner: discord.Member):
    """الزواج من عضو آخر"""
    if partner == ctx.author:
        await ctx.send("❌ لا يمكنك الزواج من نفسك!")
        return
    
    if partner.bot:
        await ctx.send("❌ لا يمكن الزواج من البوتات!")
        return
    
    # التحقق من عدم وجود زواج سابق (يمكن إضافة جدول للزيجات)
    
    embed = discord.Embed(
        title="💍 طلب زواج",
        description=f"{ctx.author.mention} يطلب الزواج من {partner.mention}!\n"
                   f"{partner.mention} اكتب `نعم` للموافقة أو `لا` للرفض",
        color=0xff69b4
    )
    
    await ctx.send(embed=embed)
    
    def check(m):
        return m.author == partner and m.channel == ctx.channel
    
    try:
        response = await bot.wait_for('message', timeout=30.0, check=check)
        if response.content.lower() in ['نعم', 'yes', 'موافق']:
            embed = discord.Embed(
                title="💒 تهانينا!",
                description=f"تم الزواج بين {ctx.author.mention} و {partner.mention}!\n"
                           f"نتمنى لكما حياة سعيدة! 💕",
                color=0x00ff00
            )
            await ctx.send(embed=embed)
        else:
            await ctx.send(f"😔 {partner.mention} رفض طلب الزواج")
    except asyncio.TimeoutError:
        await ctx.send("⏰ انتهت مهلة الرد على طلب الزواج")

@bot.command(name='طلاق', aliases=['divorce'])
async def divorce(ctx):
    """الطلاق (إنهاء الزواج)"""
    embed = discord.Embed(
        title="💔 طلاق",
        description=f"{ctx.author.mention} قرر إنهاء الزواج\nمع السلامة! 😢",
        color=0xff0000
    )
    
    await ctx.send(embed=embed)

@bot.command(name='احتضان', aliases=['hug'])
async def hug(ctx, member: discord.Member):
    """احتضان عضو"""
    if member == ctx.author:
        await ctx.send("🫂 احتضنت نفسك! يا للطف!")
        return
    
    embed = discord.Embed(
        title="🫂 احتضان دافئ",
        description=f"{ctx.author.mention} يحتضن {member.mention} بحنان! 💕",
        color=0xffc0cb
    )
    
    await ctx.send(embed=embed)

@bot.command(name='قبلة', aliases=['kiss'])
async def kiss(ctx, member: discord.Member):
    """إرسال قبلة لعضو"""
    if member == ctx.author:
        await ctx.send("😘 قبلت نفسك في المرآة!")
        return
    
    embed = discord.Embed(
        title="😘 قبلة حلوة",
        description=f"{ctx.author.mention} يرسل قبلة لـ {member.mention}! 💋",
        color=0xff1493
    )
    
    await ctx.send(embed=embed)

@bot.command(name='صداقة', aliases=['friendship'])
async def friendship(ctx, friend: discord.Member):
    """طلب صداقة"""
    if friend == ctx.author:
        await ctx.send("❌ أنت صديق نفسك بالفعل!")
        return
    
    embed = discord.Embed(
        title="🤝 طلب صداقة",
        description=f"{ctx.author.mention} يرغب في صداقة {friend.mention}!\n"
                   f"أصبحتما أصدقاء الآن! 🎉",
        color=0x00ff7f
    )
    
    await ctx.send(embed=embed)

@bot.command(name='تحدي', aliases=['challenge'])
async def challenge(ctx, member: discord.Member, challenge_type: str):
    """تحدي عضو في لعبة"""
    if member == ctx.author:
        await ctx.send("❌ لا يمكنك تحدي نفسك!")
        return
    
    challenges = {
        "رياضة": "🏃‍♂️ تحدي رياضي",
        "ذكاء": "🧠 تحدي ذكاء",
        "سرعة": "⚡ تحدي سرعة",
        "قوة": "💪 تحدي قوة"
    }
    
    if challenge_type not in challenges:
        await ctx.send(f"أنواع التحديات المتاحة: {', '.join(challenges.keys())}")
        return
    
    winner = random.choice([ctx.author, member])
    
    embed = discord.Embed(
        title=challenges[challenge_type],
        description=f"تحدي بين {ctx.author.mention} و {member.mention}\n"
                   f"الفائز: {winner.mention} 🏆",
        color=0xffd700
    )
    
    await ctx.send(embed=embed)

@bot.command(name='استطلاع', aliases=['poll'])
async def poll(ctx, question: str, *options):
    """إنشاء استطلاع رأي"""
    if len(options) < 2:
        await ctx.send("❌ يجب إضافة خيارين على الأقل!")
        return
    
    if len(options) > 10:
        await ctx.send("❌ لا يمكن إضافة أكثر من 10 خيارات!")
        return
    
    # رموز التفاعل
    reactions = ['1️⃣', '2️⃣', '3️⃣', '4️⃣', '5️⃣', '6️⃣', '7️⃣', '8️⃣', '9️⃣', '🔟']
    
    embed = discord.Embed(
        title="📊 استطلاع رأي",
        description=f"**{question}**",
        color=0x0099ff
    )
    
    for i, option in enumerate(options):
        embed.add_field(
            name=f"{reactions[i]} {option}",
            value="‌",  # حرف فارغ
            inline=False
        )
    
    embed.set_footer(text="اضغط على التفاعل للتصويت!")
    
    message = await ctx.send(embed=embed)
    
    for i in range(len(options)):
        await message.add_reaction(reactions[i])

@bot.command(name='حفلة', aliases=['party'])
async def party(ctx):
    """بدء حفلة في القناة"""
    party_emojis = ["🎉", "🎊", "🥳", "🎈", "🎁", "🍰", "🎵", "💃", "🕺"]
    
    embed = discord.Embed(
        title="🎉 وقت الحفلة!",
        description=f"{ctx.author.mention} بدأ حفلة! انضموا جميعاً! " + "".join(random.choices(party_emojis, k=5)),
        color=0xff00ff
    )
    
    await ctx.send(embed=embed)

# ===== أوامر المرح والعشوائية =====

@bot.command(name='قطة', aliases=['cat'])
async def cat(ctx):
    """صورة قطة عشوائية"""
    cat_facts = [
        "القطط تنام 12-16 ساعة يومياً! 😴",
        "القطط لديها 32 عضلة في كل أذن! 👂",
        "القطط لا تستطيع تذوق الحلويات! 🍬",
        "القطط تخرخر بتردد 26 هرتز! 🎵",
        "القطط يمكنها الجري بسرعة 48 كم/ساعة! 🏃‍♀️"
    ]
    
    embed = discord.Embed(
        title="🐱 قطة لطيفة",
        description=random.choice(cat_facts),
        color=0xffa500
    )
    
    await ctx.send(embed=embed)

@bot.command(name='كلب', aliases=['dog'])
async def dog(ctx):
    """صورة كلب عشوائية"""
    dog_facts = [
        "الكلاب يمكنها شم الأمراض! 👃",
        "الكلاب ترى الألوان بشكل مختلف عنا! 👁️",
        "الكلاب لديها حاسة سمع أقوى 4 مرات من البشر! 👂",
        "الكلاب يمكنها تعلم 250 كلمة! 🧠",
        "أنف الكلب فريد مثل بصمة الإنسان! 🐕"
    ]
    
    embed = discord.Embed(
        title="🐶 كلب وفي",
        description=random.choice(dog_facts),
        color=0x8b4513
    )
    
    await ctx.send(embed=embed)

@bot.command(name='حقيقة', aliases=['fact'])
async def random_fact(ctx):
    """حقيقة عشوائية مثيرة"""
    facts = [
        "🌍 الأرض تدور حول نفسها بسرعة 1670 كم/ساعة!",
        "🐙 الأخطبوط له 3 قلوب و دم أزرق!",
        "🍯 العسل لا يفسد أبداً! وُجد عسل صالح للأكل عمره 3000 سنة!",
        "🌙 القمر يبتعد عن الأرض 3.8 سم كل سنة!",
        "🐘 الفيلة هي الحيوانات الوحيدة التي لا تستطيع القفز!",
        "🧠 الدماغ البشري يستخدم 20% من طاقة الجسم!",
        "⚡ البرق أسخن من سطح الشمس!",
        "🐧 البطاريق لديها ركب!",
        "🕷️ العنكبوت يمكنه العيش بدون رأس لأسابيع!",
        "🌳 الأشجار يمكنها التواصل مع بعضها!"
    ]
    
    embed = discord.Embed(
        title="🤔 هل تعلم؟",
        description=random.choice(facts),
        color=0x9370db
    )
    
    await ctx.send(embed=embed)

@bot.command(name='طاقة', aliases=['energy'])
async def energy(ctx, member: discord.Member = None):
    """قياس مستوى الطاقة"""
    target = member or ctx.author
    energy_level = random.randint(0, 100)
    
    if energy_level >= 90:
        description = "⚡ طاقة عالية جداً! أنت متفجر بالحيوية!"
        color = 0x00ff00
    elif energy_level >= 70:
        description = "🔋 طاقة جيدة! مستعد للعمل!"
        color = 0xffff00
    elif energy_level >= 50:
        description = "😊 طاقة متوسطة، حالة طبيعية"
        color = 0xffa500
    elif energy_level >= 30:
        description = "😴 طاقة منخفضة، تحتاج لراحة"
        color = 0xff9900
    else:
        description = "🛌 طاقة منخفضة جداً! وقت النوم!"
        color = 0xff0000
    
    embed = discord.Embed(
        title=f"⚡ مستوى طاقة {target.display_name}",
        description=f"{energy_level}%\n{description}",
        color=color
    )
    
    await ctx.send(embed=embed)

@bot.command(name='ذكاء', aliases=['iq'])
async def iq_test(ctx, member: discord.Member = None):
    """اختبار الذكاء الوهمي"""
    target = member or ctx.author
    iq_score = random.randint(80, 200)
    
    if iq_score >= 180:
        description = "🧠 عبقري فذ! أذكى من أينشتاين!"
    elif iq_score >= 160:
        description = "🎓 ذكي جداً! مستوى الأساتذة!"
    elif iq_score >= 130:
        description = "📚 ذكي فوق المتوسط!"
    elif iq_score >= 100:
        description = "😊 ذكاء متوسط وطبيعي"
    else:
        description = "🤔 ذكاء أقل من المتوسط... أو ربما تحتاج للقهوة!"
    
    embed = discord.Embed(
        title=f"🧠 معدل ذكاء {target.display_name}",
        description=f"IQ: {iq_score}\n{description}",
        color=0x9932cc
    )
    
    await ctx.send(embed=embed)

@bot.command(name='حب', aliases=['love'])
async def love_meter(ctx, member1: discord.Member, member2: discord.Member = None):
    """مقياس الحب بين شخصين"""
    if member2 is None:
        member2 = ctx.author
    
    if member1 == member2:
        love_percentage = 100
        description = "💖 حب الذات! هذا رائع!"
    else:
        love_percentage = random.randint(0, 100)
        if love_percentage >= 90:
            description = "💕 حب من أول نظرة! رومانسية خيالية!"
        elif love_percentage >= 70:
            description = "💖 علاقة رائعة ومليئة بالحب!"
        elif love_percentage >= 50:
            description = "💝 توافق جيد وإمكانية للحب!"
        elif love_percentage >= 30:
            description = "💛 صداقة لطيفة قد تتطور!"
        else:
            description = "💔 للأسف، لا يبدو أن هناك شرارة!"
    
    embed = discord.Embed(
        title="💘 مقياس الحب",
        description=f"{member1.display_name} ❤️ {member2.display_name}\n"
                   f"**{love_percentage}%**\n{description}",
        color=0xff1493
    )
    
    await ctx.send(embed=embed)

@bot.command(name='8بال', aliases=['8ball'])
async def eight_ball(ctx, *, question: str):
    """كرة الثمانية السحرية"""
    responses = [
        "✅ نعم بالتأكيد!",
        "🎯 كل الدلائل تشير لذلك",
        "✨ نعم!",
        "🌟 المستقبل يبدو إيجابياً",
        "🎲 يمكنك الاعتماد على ذلك",
        "🔮 نعم، كما أراه",
        "🎈 على الأرجح",
        "🌸 النظرة جيدة",
        "❓ أعد السؤال لاحقاً",
        "⏰ اسأل مرة أخرى لاحقاً",
        "🤔 من الأفضل عدم إخبارك الآن",
        "❌ لا أستطيع التنبؤ الآن",
        "🚫 لا تعتمد على ذلك",
        "⛔ إجابتي لا",
        "🔴 مصادري تقول لا",
        "❌ النظرة ليست جيدة",
        "🚨 مشكوك فيه جداً"
    ]
    
    response = random.choice(responses)
    
    embed = discord.Embed(
        title="🎱 كرة الثمانية السحرية",
        description=f"**السؤال:** {question}\n**الإجابة:** {response}",
        color=0x000000
    )
    
    await ctx.send(embed=embed)

# ===== أوامر الأدوات المفيدة =====

@bot.command(name='حاسبة', aliases=['calc'])
async def calculator(ctx, *, expression: str):
    """حاسبة بسيطة"""
    try:
        # إزالة المسافات وتحويل للإنجليزية
        expression = expression.replace(" ", "").replace("×", "*").replace("÷", "/")
        
        # تقييم التعبير بأمان
        allowed_chars = set("0123456789+-*/.() ")
        if all(c in allowed_chars for c in expression):
            result = eval(expression)
            
            embed = discord.Embed(
                title="🧮 حاسبة",
                description=f"**المسألة:** {expression}\n**النتيجة:** {result}",
                color=0x0099ff
            )
        else:
            embed = discord.Embed(
                title="❌ خطأ",
                description="يمكن استخدام الأرقام والعمليات الحسابية فقط!",
                color=0xff0000
            )
    
    except Exception as e:
        embed = discord.Embed(
            title="❌ خطأ في الحساب",
            description="تأكد من صحة التعبير الحسابي!",
            color=0xff0000
        )
    
    await ctx.send(embed=embed)

@bot.command(name='عد_تنازلي', aliases=['countdown'])
async def countdown(ctx, seconds: int):
    """عد تنازلي"""
    if seconds <= 0 or seconds > 60:
        await ctx.send("❌ الوقت يجب أن يكون بين 1 و 60 ثانية!")
        return
    
    embed = discord.Embed(
        title="⏰ عد تنازلي",
        description=f"البدء من {seconds} ثانية...",
        color=0xffd700
    )
    
    message = await ctx.send(embed=embed)
    
    for i in range(seconds, 0, -1):
        embed.description = f"⏱️ {i} ثانية متبقية"
        await message.edit(embed=embed)
        await asyncio.sleep(1)
    
    embed.title = "🎉 انتهى الوقت!"
    embed.description = "⏰ العد التنازلي انتهى!"
    embed.color = 0x00ff00
    await message.edit(embed=embed)

@bot.command(name='تذكير', aliases=['remind'])
async def remind(ctx, time_str: str, *, message: str):
    """إنشاء تذكير"""
    try:
        # تحويل الوقت (مثال: 5m = 5 دقائق، 2h = ساعتين)
        if time_str.endswith('s'):
            seconds = int(time_str[:-1])
        elif time_str.endswith('m'):
            seconds = int(time_str[:-1]) * 60
        elif time_str.endswith('h'):
            seconds = int(time_str[:-1]) * 3600
        else:
            await ctx.send("❌ استخدم التنسيق: 30s (ثواني)، 5m (دقائق)، 2h (ساعات)")
            return
        
        if seconds > 86400:  # أكثر من يوم
            await ctx.send("❌ لا يمكن تعيين تذكير لأكثر من 24 ساعة!")
            return
        
        await ctx.send(f"⏰ تم تعيين تذكير لك خلال {time_str}!")
        
        await asyncio.sleep(seconds)
        
        embed = discord.Embed(
            title="🔔 تذكير",
            description=f"{ctx.author.mention} طلبت تذكيرك بـ:\n**{message}**",
            color=0xffd700
        )
        
        await ctx.send(embed=embed)
        
    except ValueError:
        await ctx.send("❌ تنسيق الوقت غير صحيح!")

@bot.command(name='فليب', aliases=['flip', 'coin'])
async def coin_flip(ctx):
    """رمي العملة"""
    result = random.choice(["صورة", "كتابة"])
    emoji = "🪙" if result == "صورة" else "📜"
    
    embed = discord.Embed(
        title="🪙 رمي العملة",
        description=f"النتيجة: {emoji} **{result}**",
        color=0xffd700
    )
    
    await ctx.send(embed=embed)

@bot.command(name='نرد', aliases=['dice'])
async def roll_dice(ctx, sides: int = 6):
    """رمي النرد"""
    if sides < 2 or sides > 100:
        await ctx.send("❌ النرد يجب أن يكون له بين 2 و 100 وجه!")
        return
    
    result = random.randint(1, sides)
    
    embed = discord.Embed(
        title="🎲 رمي النرد",
        description=f"نرد بـ {sides} أوجه\n**النتيجة: {result}**",
        color=0xff6b9d
    )
    
    await ctx.send(embed=embed)

@bot.command(name='اختيار', aliases=['choose'])
async def choose(ctx, *choices):
    """اختيار عشوائي من قائمة"""
    if len(choices) < 2:
        await ctx.send("❌ يجب إضافة خيارين على الأقل!")
        return
    
    choice = random.choice(choices)
    
    embed = discord.Embed(
        title="🎯 اختيار عشوائي",
        description=f"من بين: {', '.join(choices)}\n**اخترت: {choice}**",
        color=0x9932cc
    )
    
    await ctx.send(embed=embed)

@bot.command(name='كلمة_سر', aliases=['password'])
async def generate_password(ctx, length: int = 12):
    """إنشاء كلمة سر عشوائية"""
    if length < 4 or length > 50:
        await ctx.send("❌ طول كلمة السر يجب أن يكون بين 4 و 50!")
        return
    
    import string
    characters = string.ascii_letters + string.digits + "!@#$%^&*"
    password = ''.join(random.choice(characters) for _ in range(length))
    
    embed = discord.Embed(
        title="🔐 كلمة سر عشوائية",
        description=f"كلمة السر: `{password}`\n⚠️ احفظها في مكان آمن!",
        color=0x00ff00
    )
    
    # إرسال كرسالة خاصة للأمان
    try:
        await ctx.author.send(embed=embed)
        await ctx.send("✅ تم إرسال كلمة السر إليك كرسالة خاصة!")
    except:
        await ctx.send(embed=embed)

# ===== نظام RPG والمغامرات =====

@bot.command(name='إنشاء_شخصية', aliases=['create_character'])
async def create_character(ctx, *, character_name: str):
    """إنشاء شخصية RPG جديدة"""
    if len(character_name) > 20:
        await ctx.send("❌ اسم الشخصية يجب أن يكون أقل من 20 حرف!")
        return
    
    # إضافة جداول RPG للقاعدة
    async with aiosqlite.connect(DATABASE_FILE) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS rpg_characters (
                user_id INTEGER PRIMARY KEY,
                name TEXT,
                level INTEGER DEFAULT 1,
                health INTEGER DEFAULT 100,
                mana INTEGER DEFAULT 50,
                strength INTEGER DEFAULT 10,
                defense INTEGER DEFAULT 10,
                agility INTEGER DEFAULT 10,
                intelligence INTEGER DEFAULT 10,
                experience INTEGER DEFAULT 0,
                gold INTEGER DEFAULT 100,
                class TEXT DEFAULT 'مبتدئ'
            )
        ''')
        
        await db.execute('''
            INSERT OR REPLACE INTO rpg_characters (user_id, name)
            VALUES (?, ?)
        ''', (ctx.author.id, character_name))
        
        await db.commit()
    
    embed = discord.Embed(
        title="⚔️ تم إنشاء الشخصية!",
        description=f"مرحباً بـ **{character_name}**!\n"
                   f"🏷️ الفئة: مبتدئ\n"
                   f"📊 المستوى: 1\n"
                   f"❤️ الصحة: 100\n"
                   f"💙 المانا: 50\n"
                   f"💰 الذهب: 100",
        color=0x00ff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='شخصيتي', aliases=['my_character'])
async def my_character(ctx):
    """عرض معلومات شخصيتك"""
    async with aiosqlite.connect(DATABASE_FILE) as db:
        cursor = await db.execute('SELECT * FROM rpg_characters WHERE user_id = ?', (ctx.author.id,))
        character = await cursor.fetchone()
    
    if not character:
        await ctx.send("❌ ليس لديك شخصية! استخدم `!إنشاء_شخصية <الاسم>`")
        return
    
    embed = discord.Embed(
        title=f"⚔️ {character[1]}",
        color=0x9932cc
    )
    embed.add_field(name="📊 المستوى", value=character[2], inline=True)
    embed.add_field(name="❤️ الصحة", value=f"{character[3]}/100", inline=True)
    embed.add_field(name="💙 المانا", value=f"{character[4]}/50", inline=True)
    embed.add_field(name="💪 القوة", value=character[5], inline=True)
    embed.add_field(name="🛡️ الدفاع", value=character[6], inline=True)
    embed.add_field(name="⚡ الرشاقة", value=character[7], inline=True)
    embed.add_field(name="🧠 الذكاء", value=character[8], inline=True)
    embed.add_field(name="⭐ الخبرة", value=character[9], inline=True)
    embed.add_field(name="💰 الذهب", value=character[10], inline=True)
    embed.add_field(name="🏷️ الفئة", value=character[11], inline=True)
    
    await ctx.send(embed=embed)

@bot.command(name='مغامرة', aliases=['adventure'])
async def adventure(ctx):
    """بدء مغامرة عشوائية"""
    adventures = [
        {"name": "كهف التنين", "reward": 150, "risk": 30},
        {"name": "غابة الأشباح", "reward": 100, "risk": 20},
        {"name": "جبل العمالقة", "reward": 200, "risk": 40},
        {"name": "معبد الكنوز", "reward": 300, "risk": 50},
        {"name": "قصر الساحر", "reward": 250, "risk": 45}
    ]
    
    adventure = random.choice(adventures)
    success_chance = 100 - adventure["risk"]
    
    if random.randint(1, 100) <= success_chance:
        await arabic_bot.update_user_balance(ctx.author.id, adventure["reward"])
        
        embed = discord.Embed(
            title="🗡️ مغامرة ناجحة!",
            description=f"نجحت في مغامرة **{adventure['name']}**!\n"
                       f"ربحت {adventure['reward']} عملة ذهبية! 💰",
            color=0x00ff00
        )
    else:
        loss = adventure["reward"] // 2
        await arabic_bot.update_user_balance(ctx.author.id, -loss)
        
        embed = discord.Embed(
            title="⚔️ مغامرة فاشلة!",
            description=f"فشلت في مغامرة **{adventure['name']}**!\n"
                       f"خسرت {loss} عملة ذهبية! 💔",
            color=0xff0000
        )
    
    await ctx.send(embed=embed)

@bot.command(name='زنزانة', aliases=['dungeon'])
async def dungeon_crawl(ctx, difficulty: str = "سهل"):
    """استكشاف الزنازين"""
    difficulties = {
        "سهل": {"monsters": 3, "reward": 200, "risk": 25},
        "متوسط": {"monsters": 5, "reward": 400, "risk": 40},
        "صعب": {"monsters": 7, "reward": 800, "risk": 60},
        "خبير": {"monsters": 10, "reward": 1500, "risk": 80}
    }
    
    if difficulty not in difficulties:
        await ctx.send(f"المستويات المتاحة: {', '.join(difficulties.keys())}")
        return
    
    dungeon = difficulties[difficulty]
    monsters_defeated = 0
    
    for i in range(dungeon["monsters"]):
        if random.randint(1, 100) > dungeon["risk"]:
            monsters_defeated += 1
        else:
            break
    
    reward = (monsters_defeated / dungeon["monsters"]) * dungeon["reward"]
    await arabic_bot.update_user_balance(ctx.author.id, int(reward))
    
    embed = discord.Embed(
        title="🏰 استكشاف الزنزانة",
        description=f"المستوى: **{difficulty}**\n"
                   f"الوحوش المهزومة: {monsters_defeated}/{dungeon['monsters']}\n"
                   f"المكافأة: {int(reward)} عملة ذهبية!",
        color=0x8b4513
    )
    
    await ctx.send(embed=embed)

@bot.command(name='مبارزة', aliases=['duel'])
async def duel(ctx, opponent: discord.Member):
    """مبارزة مع لاعب آخر"""
    if opponent == ctx.author or opponent.bot:
        await ctx.send("❌ لا يمكن مبارزة نفسك أو البوتات!")
        return
    
    # محاكاة المبارزة
    attacker_power = random.randint(80, 120)
    defender_power = random.randint(80, 120)
    
    if attacker_power > defender_power:
        winner = ctx.author
        loser = opponent
        damage = attacker_power - defender_power
    else:
        winner = opponent
        loser = ctx.author
        damage = defender_power - attacker_power
    
    reward = damage * 10
    await arabic_bot.update_user_balance(winner.id, reward)
    
    embed = discord.Embed(
        title="⚔️ مبارزة ملحمية!",
        description=f"مبارزة بين {ctx.author.mention} و {opponent.mention}\n"
                   f"الفائز: {winner.mention} 🏆\n"
                   f"الضرر: {damage}\n"
                   f"المكافأة: {reward} عملة",
        color=0xff6b9d
    )
    
    await ctx.send(embed=embed)

@bot.command(name='مهام', aliases=['quests'])
async def daily_quests(ctx):
    """المهام اليومية"""
    quests = [
        {"name": "اقتل 10 أشباح", "reward": 300, "type": "قتال"},
        {"name": "اجمع 50 عملة ذهبية", "reward": 200, "type": "جمع"},
        {"name": "فز في 3 مبارزات", "reward": 500, "type": "مبارزة"},
        {"name": "استكشف 2 زنزانة", "reward": 400, "type": "استكشاف"},
        {"name": "اشتر 5 عناصر", "reward": 250, "type": "تسوق"}
    ]
    
    daily_quest = random.choice(quests)
    
    embed = discord.Embed(
        title="📋 مهمة اليوم",
        description=f"**{daily_quest['name']}**\n"
                   f"النوع: {daily_quest['type']}\n"
                   f"المكافأة: {daily_quest['reward']} عملة",
        color=0xffd700
    )
    
    await ctx.send(embed=embed)

# ===== نظام العملات المشفرة والتداول =====

@bot.command(name='العملات_المشفرة', aliases=['crypto'])
async def crypto_prices(ctx):
    """أسعار العملات المشفرة الوهمية"""
    cryptos = [
        {"name": "عملة عربية", "symbol": "ARC", "price": random.randint(100, 2000)},
        {"name": "دينار رقمي", "symbol": "DDN", "price": random.randint(50, 1500)},
        {"name": "ريال مشفر", "symbol": "CRY", "price": random.randint(80, 1200)},
        {"name": "درهم ذكي", "symbol": "SDH", "price": random.randint(200, 3000)},
        {"name": "دولار افتراضي", "symbol": "VDL", "price": random.randint(150, 2500)}
    ]
    
    embed = discord.Embed(title="₿ العملات المشفرة", color=0xf7931a)
    
    for crypto in cryptos:
        change = random.choice(["+", "-"])
        change_percent = random.uniform(1.0, 15.0)
        embed.add_field(
            name=f"{crypto['symbol']} - {crypto['name']}", 
            value=f"💰 {crypto['price']} عملة {change}{change_percent:.1f}%", 
            inline=True
        )
    
    await ctx.send(embed=embed)

@bot.command(name='شراء_عملة', aliases=['buy_crypto'])
async def buy_crypto(ctx, symbol: str, amount: float):
    """شراء عملة مشفرة"""
    if amount <= 0:
        await ctx.send("❌ الكمية يجب أن تكون أكبر من صفر!")
        return
    
    # سعر وهمي
    price = random.randint(100, 2000)
    total_cost = price * amount
    
    user_data = await arabic_bot.get_user_data(ctx.author.id)
    if user_data[2] < total_cost:
        await ctx.send("❌ رصيدك غير كافي لشراء هذه العملة!")
        return
    
    await arabic_bot.update_user_balance(ctx.author.id, -total_cost)
    
    embed = discord.Embed(
        title="₿ شراء عملة مشفرة",
        description=f"اشتريت {amount} من {symbol}\n"
                   f"بسعر {price} عملة لكل وحدة\n"
                   f"التكلفة الإجمالية: {total_cost:,.0f} عملة",
        color=0x00ff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='تداول_فوركس', aliases=['forex'])
async def forex_trading(ctx, pair: str, amount: float, direction: str):
    """تداول العملات الأجنبية"""
    if amount <= 0:
        await ctx.send("❌ المبلغ يجب أن يكون أكبر من صفر!")
        return
    
    if direction not in ["شراء", "بيع", "buy", "sell"]:
        await ctx.send("❌ الاتجاه يجب أن يكون: شراء أو بيع")
        return
    
    # محاكاة تداول الفوركس
    success_rate = random.randint(40, 70)  # 40-70% نسبة نجاح
    
    if random.randint(1, 100) <= success_rate:
        profit = amount * random.uniform(0.1, 0.3)  # ربح 10-30%
        await arabic_bot.update_user_balance(ctx.author.id, profit)
        
        embed = discord.Embed(
            title="📈 تداول ناجح!",
            description=f"زوج العملات: {pair}\n"
                       f"الاتجاه: {direction}\n"
                       f"الاستثمار: {amount:,.0f} عملة\n"
                       f"الربح: {profit:,.0f} عملة",
            color=0x00ff00
        )
    else:
        loss = amount * random.uniform(0.1, 0.5)  # خسارة 10-50%
        await arabic_bot.update_user_balance(ctx.author.id, -loss)
        
        embed = discord.Embed(
            title="📉 تداول خاسر!",
            description=f"زوج العملات: {pair}\n"
                       f"الاتجاه: {direction}\n"
                       f"الاستثمار: {amount:,.0f} عملة\n"
                       f"الخسارة: {loss:,.0f} عملة",
            color=0xff0000
        )
    
    await ctx.send(embed=embed)

@bot.command(name='محفظة_الاستثمار', aliases=['portfolio'])
async def investment_portfolio(ctx):
    """عرض محفظة الاستثمارات"""
    # محاكاة محفظة استثمارية
    investments = [
        {"type": "أسهم", "value": random.randint(1000, 5000), "change": random.uniform(-10, 15)},
        {"type": "عملات مشفرة", "value": random.randint(500, 3000), "change": random.uniform(-20, 25)},
        {"type": "سندات", "value": random.randint(2000, 8000), "change": random.uniform(-5, 8)},
        {"type": "عقارات", "value": random.randint(10000, 50000), "change": random.uniform(-3, 12)}
    ]
    
    embed = discord.Embed(title="💼 محفظة الاستثمارات", color=0x9932cc)
    
    total_value = 0
    for investment in investments:
        total_value += investment["value"]
        change_emoji = "📈" if investment["change"] > 0 else "📉"
        embed.add_field(
            name=f"{investment['type']}",
            value=f"💰 {investment['value']:,} عملة\n"
                  f"{change_emoji} {investment['change']:+.1f}%",
            inline=True
        )
    
    embed.add_field(name="💎 القيمة الإجمالية", value=f"{total_value:,} عملة", inline=False)
    
    await ctx.send(embed=embed)

# ===== نظام الموسيقى والترفيه =====

@bot.command(name='تشغيل_موسيقى', aliases=['play_music'])
async def play_music(ctx, *, song_name: str):
    """تشغيل الموسيقى (محاكاة)"""
    arabic_songs = [
        "فيروز - زهرة المدائن", "أم كلثوم - الأطلال", "محمد عبده - فوق هام السحب",
        "عبد الحليم حافظ - جانا الهوى", "ناصر المجامي - في البال", "أحمد الجميري - لا تسأليني"
    ]
    
    if song_name == "عشوائي":
        song_name = random.choice(arabic_songs)
    
    embed = discord.Embed(
        title="🎵 جاري التشغيل...",
        description=f"**{song_name}**\n"
                   f"المدة: {random.randint(3, 6)}:{random.randint(10, 59):02d}\n"
                   f"الجودة: HD 🎧",
        color=0x1db954
    )
    
    await ctx.send(embed=embed)

@bot.command(name='قائمة_التشغيل', aliases=['playlist'])
async def playlist(ctx):
    """عرض قائمة التشغيل"""
    songs = [
        "فيروز - سألوني الناس", "أم كلثوم - انت عمري", "عبد الحليم - سوف نبقى",
        "ماجد المهندس - بعدني", "كاظم الساهر - زيديني عشقاً", "محمد عبده - رسايل"
    ]
    
    embed = discord.Embed(title="🎶 قائمة التشغيل العربية", color=0x1db954)
    
    for i, song in enumerate(songs, 1):
        embed.add_field(
            name=f"{i}. {song}",
            value=f"المدة: {random.randint(3, 6)}:{random.randint(10, 59):02d}",
            inline=False
        )
    
    await ctx.send(embed=embed)

@bot.command(name='كلمات_الأغنية', aliases=['lyrics'])
async def song_lyrics(ctx, *, song_name: str):
    """عرض كلمات الأغنية"""
    lyrics_samples = [
        "يا مسافر قلبي معاك\nمشتاق ليك وليه عينيك",
        "في البال حبك ساكن\nوالقلب عليك هايم",
        "جانا الهوى جانا\nوهز الدنيا هز",
        "زهرة المدائن وحبيبة الأرض\nيا بنت فلسطين"
    ]
    
    lyrics = random.choice(lyrics_samples)
    
    embed = discord.Embed(
        title=f"🎤 كلمات: {song_name}",
        description=f"```\n{lyrics}\n```",
        color=0xff6b9d
    )
    
    await ctx.send(embed=embed)

@bot.command(name='مزج_الأغاني', aliases=['mix'])
async def mix_songs(ctx):
    """مزج الأغاني العشوائي"""
    genres = ["طرب", "شعبي", "راب عربي", "بوب عربي", "كلاسيكي"]
    selected_genre = random.choice(genres)
    
    embed = discord.Embed(
        title="🎧 مزج موسيقي",
        description=f"جاري تشغيل مزج **{selected_genre}**\n"
                   f"⏱️ المدة: {random.randint(30, 90)} دقيقة\n"
                   f"🎵 {random.randint(15, 30)} أغنية",
        color=0x9932cc
    )
    
    await ctx.send(embed=embed)

# ===== أدوات النص والتحويل =====

@bot.command(name='ترجمة_نص', aliases=['translate_text'])
async def translate_text(ctx, source_lang: str, target_lang: str, *, text: str):
    """ترجمة النصوص (محاكاة)"""
    translations = {
        "en_ar": {"hello": "مرحبا", "thank you": "شكراً", "good morning": "صباح الخير"},
        "ar_en": {"مرحبا": "hello", "شكراً": "thank you", "صباح الخير": "good morning"}
    }
    
    key = f"{source_lang}_{target_lang}"
    if key in translations and text.lower() in translations[key]:
        translated = translations[key][text.lower()]
    else:
        translated = f"ترجمة تقريبية: {text}"
    
    embed = discord.Embed(
        title="🌐 ترجمة النص",
        description=f"**من {source_lang} إلى {target_lang}:**\n"
                   f"النص الأصلي: {text}\n"
                   f"الترجمة: {translated}",
        color=0x0099ff
    )
    
    await ctx.send(embed=embed)

@bot.command(name='تشفير_نص', aliases=['encrypt'])
async def encrypt_text(ctx, *, text: str):
    """تشفير النص بطريقة سيزر"""
    shift = 3
    encrypted = ""
    
    for char in text:
        if char.isalpha():
            ascii_offset = ord('A') if char.isupper() else ord('a')
            encrypted += chr((ord(char) - ascii_offset + shift) % 26 + ascii_offset)
        else:
            encrypted += char
    
    embed = discord.Embed(
        title="🔐 تشفير النص",
        description=f"النص الأصلي: `{text}`\n"
                   f"النص المشفر: `{encrypted}`\n"
                   f"مفتاح التشفير: {shift}",
        color=0x800080
    )
    
    await ctx.send(embed=embed)

@bot.command(name='فك_التشفير', aliases=['decrypt'])
async def decrypt_text(ctx, *, text: str):
    """فك تشفير النص"""
    shift = -3
    decrypted = ""
    
    for char in text:
        if char.isalpha():
            ascii_offset = ord('A') if char.isupper() else ord('a')
            decrypted += chr((ord(char) - ascii_offset + shift) % 26 + ascii_offset)
        else:
            decrypted += char
    
    embed = discord.Embed(
        title="🔓 فك التشفير",
        description=f"النص المشفر: `{text}`\n"
                   f"النص الأصلي: `{decrypted}`",
        color=0x00ff00
    )
    
    await ctx.send(embed=embed)

@bot.command(name='عد_الكلمات', aliases=['word_count'])
async def word_count(ctx, *, text: str):
    """عد الكلمات والأحرف"""
    words = len(text.split())
    chars = len(text)
    chars_no_spaces = len(text.replace(" ", ""))
    sentences = text.count('.') + text.count('!') + text.count('?')
    
    embed = discord.Embed(
        title="📊 إحصائيات النص",
        color=0x0099ff
    )
    embed.add_field(name="📝 الكلمات", value=words, inline=True)
    embed.add_field(name="🔤 الأحرف", value=chars, inline=True)
    embed.add_field(name="✏️ بدون مسافات", value=chars_no_spaces, inline=True)
    embed.add_field(name="📄 الجمل", value=sentences if sentences > 0 else 1, inline=True)
    
    await ctx.send(embed=embed)

@bot.command(name='تحويل_حالة', aliases=['convert_case'])
async def convert_case(ctx, case_type: str, *, text: str):
    """تحويل حالة النص"""
    cases = {
        "كبير": text.upper(),
        "صغير": text.lower(),
        "عنوان": text.title(),
        "جملة": text.capitalize()
    }
    
    if case_type not in cases:
        await ctx.send(f"الأنواع المتاحة: {', '.join(cases.keys())}")
        return
    
    result = cases[case_type]
    
    embed = discord.Embed(
        title="🔤 تحويل حالة النص",
        description=f"النوع: **{case_type}**\n"
                   f"النص الأصلي: `{text}`\n"
                   f"النتيجة: `{result}`",
        color=0x9932cc
    )
    
    await ctx.send(embed=embed)

# ===== أوامر تعليمية ومعلوماتية =====

@bot.command(name='تاريخ_اليوم', aliases=['history_today'])
async def history_today(ctx):
    """أحداث تاريخية في مثل هذا اليوم"""
    events = [
        "1969 - أول إنسان يهبط على القمر",
        "1973 - بداية حرب أكتوبر المجيدة",
        "1945 - انتهاء الحرب العالمية الثانية",
        "1492 - اكتشاف كريستوفر كولومبوس للأمريكتين",
        "1517 - الفتح العثماني لمصر"
    ]
    
    event = random.choice(events)
    
    embed = discord.Embed(
        title="📅 في مثل هذا اليوم",
        description=event,
        color=0x8b4513
    )
    
    await ctx.send(embed=embed)

@bot.command(name='سؤال_علمي', aliases=['science_quiz'])
async def science_quiz(ctx):
    """أسئلة علمية"""
    questions = [
        {
            "question": "ما هو أكبر كوكب في المجموعة الشمسية؟",
            "options": ["المشتري", "زحل", "الأرض", "المريخ"],
            "answer": 0
        },
        {
            "question": "كم عدد عظام جسم الإنسان البالغ؟",
            "options": ["206", "250", "180", "220"],
            "answer": 0
        },
        {
            "question": "ما هو رمز الذهب الكيميائي؟",
            "options": ["Go", "Au", "Ag", "Gd"],
            "answer": 1
        }
    ]
    
    question_data = random.choice(questions)
    
    embed = discord.Embed(
        title="🧪 سؤال علمي",
        description=question_data["question"],
        color=0x00bfff
    )
    
    for i, option in enumerate(question_data["options"]):
        embed.add_field(name=f"{i+1}", value=option, inline=True)
    
    await ctx.send(embed=embed)

@bot.command(name='جدول_الضرب', aliases=['multiplication'])
async def multiplication_table(ctx, number: int):
    """جدول الضرب"""
    if number < 1 or number > 20:
        await ctx.send("❌ الرقم يجب أن يكون بين 1 و 20!")
        return
    
    embed = discord.Embed(
        title=f"📊 جدول ضرب الرقم {number}",
        color=0xffd700
    )
    
    table = ""
    for i in range(1, 11):
        result = number * i
        table += f"{number} × {i} = {result}\n"
    
    embed.description = f"```\n{table}\n```"
    
    await ctx.send(embed=embed)

@bot.command(name='كلمة_اليوم', aliases=['word_of_day'])
async def word_of_day(ctx):
    """كلمة اليوم باللغة العربية"""
    words = [
        {"word": "صَنَائِع", "meaning": "جمع صنيعة، وهي الخير والإحسان"},
        {"word": "مُتَأَنِّق", "meaning": "من يهتم بأناقته ومظهره"},
        {"word": "مُتَفَرِّس", "meaning": "من ينظر بتمعن ويستدل بالعلامات"},
        {"word": "مُسْتَطْرَف", "meaning": "الجديد المعجب به"},
        {"word": "مُتَبَصِّر", "meaning": "من ينظر بعقله وبصيرته"}
    ]
    
    word_data = random.choice(words)
    
    embed = discord.Embed(
        title="📚 كلمة اليوم",
        description=f"**{word_data['word']}**\n\n"
                   f"المعنى: {word_data['meaning']}",
        color=0x8fbc8f
    )
    
    await ctx.send(embed=embed)

@bot.command(name='معادلة_رياضية', aliases=['math_equation'])
async def math_equation(ctx, difficulty: str = "سهل"):
    """معادلات رياضية"""
    if difficulty == "سهل":
        a, b = random.randint(1, 50), random.randint(1, 50)
        op = random.choice(["+", "-"])
        equation = f"{a} {op} {b}"
        answer = eval(equation)
    elif difficulty == "متوسط":
        a, b = random.randint(1, 20), random.randint(1, 20)
        equation = f"{a} × {b}"
        answer = a * b
    else:
        a, b = random.randint(10, 100), random.randint(2, 10)
        equation = f"{a} ÷ {b}"
        answer = round(a / b, 2)
    
    embed = discord.Embed(
        title="🧮 تحدي رياضي",
        description=f"**احسب: {equation}**\n\n"
                   f"المستوى: {difficulty}\n"
                   f"||الإجابة: {answer}||",
        color=0xff6347
    )
    
    await ctx.send(embed=embed)

# ===== نظام الأحداث والفعاليات =====

@bot.command(name='إنشاء_حدث', aliases=['create_event'])
async def create_event(ctx, *, event_details: str):
    """إنشاء حدث أو فعالية"""
    embed = discord.Embed(
        title="🎪 حدث جديد!",
        description=f"**{event_details}**\n\n"
                   f"المنظم: {ctx.author.mention}\n"
                   f"التاريخ: {datetime.now().strftime('%Y-%m-%d')}\n"
                   f"الحالة: نشط ✅",
        color=0xff1493
    )
    
    message = await ctx.send(embed=embed)
    await message.add_reaction("✅")  # للموافقة
    await message.add_reaction("❌")  # للرفض
    await message.add_reaction("❓")  # غير متأكد

@bot.command(name='مسابقة', aliases=['contest'])
async def contest(ctx, *, contest_type: str):
    """بدء مسابقة"""
    contests = {
        "شعر": "مسابقة الشعر العربي الأصيل",
        "فن": "مسابقة الفن والإبداع",
        "طبخ": "مسابقة الطبخ العربي",
        "تصوير": "مسابقة التصوير الفوتوغرافي",
        "كتابة": "مسابقة الكتابة الإبداعية"
    }
    
    if contest_type not in contests:
        await ctx.send(f"أنواع المسابقات: {', '.join(contests.keys())}")
        return
    
    embed = discord.Embed(
        title="🏆 مسابقة جديدة!",
        description=f"**{contests[contest_type]}**\n\n"
                   f"💰 الجائزة الأولى: 1000 عملة\n"
                   f"🥈 الجائزة الثانية: 500 عملة\n"
                   f"🥉 الجائزة الثالثة: 250 عملة\n\n"
                   f"للمشاركة: اكتب مشاركتك في الردود!",
        color=0xffd700
    )
    
    await ctx.send(embed=embed)

@bot.command(name='احتفال', aliases=['celebration'])
async def celebration(ctx, occasion: str):
    """الاحتفال بالمناسبات"""
    celebrations = {
        "عيد": "🎉 عيد مبارك وكل عام وأنتم بخير!",
        "تخرج": "🎓 مبروك التخرج! إلى الأمام دائماً!",
        "زواج": "💒 ألف مبروك! بالرفاه والبنين!",
        "مولود": "👶 مبروك المولود الجديد!",
        "نجاح": "⭐ مبروك النجاح والتفوق!"
    }
    
    if occasion in celebrations:
        message = celebrations[occasion]
    else:
        message = f"🎊 مبروك {occasion}! نشارككم الفرحة!"
    
    embed = discord.Embed(
        title="🎉 تهانينا!",
        description=message,
        color=0xff69b4
    )
    
    await ctx.send(embed=embed)

@bot.command(name='تقييم_المحتوى', aliases=['rate_content'])
async def rate_content(ctx, rating: int, *, content: str):
    """تقييم المحتوى من 1-10"""
    if rating < 1 or rating > 10:
        await ctx.send("❌ التقييم يجب أن يكون بين 1 و 10!")
        return
    
    stars = "⭐" * rating + "☆" * (10 - rating)
    
    embed = discord.Embed(
        title="⭐ تقييم المحتوى",
        description=f"المحتوى: **{content}**\n"
                   f"التقييم: {rating}/10\n"
                   f"{stars}",
        color=0xffd700
    )
    
    await ctx.send(embed=embed)

# ===== أدوات الإنتاجية =====

@bot.command(name='قائمة_مهام', aliases=['todo_list'])
async def todo_list(ctx, action: str, *, task: str = None):
    """إدارة قائمة المهام الشخصية"""
    # محاكاة قائمة مهام (يمكن حفظها في قاعدة البيانات)
    if action == "إضافة" and task:
        embed = discord.Embed(
            title="✅ تم إضافة المهمة",
            description=f"المهمة: **{task}**\n"
                       f"التاريخ: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            color=0x00ff00
        )
    elif action == "عرض":
        tasks = ["إنهاء المشروع", "اجتماع الفريق", "مراجعة التقرير"]
        task_list = "\n".join([f"• {task}" for task in tasks])
        embed = discord.Embed(
            title="📋 قائمة المهام",
            description=task_list,
            color=0x0099ff
        )
    else:
        embed = discord.Embed(
            title="❌ استخدام خاطئ",
            description="استخدم: `!قائمة_مهام إضافة <المهمة>` أو `!قائمة_مهام عرض`",
            color=0xff0000
        )
    
    await ctx.send(embed=embed)

@bot.command(name='جدولة', aliases=['schedule'])
async def schedule(ctx, time: str, *, activity: str):
    """جدولة النشاطات"""
    embed = discord.Embed(
        title="📅 تم إضافة موعد",
        description=f"النشاط: **{activity}**\n"
                   f"الوقت: {time}\n"
                   f"التاريخ: {datetime.now().strftime('%Y-%m-%d')}",
        color=0x9932cc
    )
    
    await ctx.send(embed=embed)

@bot.command(name='ملاحظة_سريعة', aliases=['quick_note'])
async def quick_note(ctx, *, note: str):
    """حفظ ملاحظة سريعة"""
    embed = discord.Embed(
        title="📝 ملاحظة محفوظة",
        description=f"**{note}**\n\n"
                   f"التوقيت: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        color=0x32cd32
    )
    
    await ctx.send(embed=embed)

@bot.command(name='مؤقت_بومودورو', aliases=['pomodoro'])
async def pomodoro_timer(ctx):
    """مؤقت تقنية البومودورو (25 دقيقة)"""
    embed = discord.Embed(
        title="🍅 مؤقت البومودورو",
        description="بدء جلسة عمل لمدة 25 دقيقة\n"
                   "ركز على مهمة واحدة فقط!\n"
                   "⏰ سيتم تنبيهك عند انتهاء الوقت",
        color=0xff6347
    )
    
    await ctx.send(embed=embed)

# ===== أوامر الطعام والطبخ =====

@bot.command(name='وصفة_طبخ', aliases=['recipe'])
async def cooking_recipe(ctx, *, dish_name: str):
    """وصفات الطبخ العربي"""
    recipes = {
        "كبسة": {
            "مقادير": "أرز بسمتي، لحم، بهارات، بصل، طماطم",
            "طريقة": "1. تحمير اللحم\n2. إضافة البهارات\n3. طبخ الأرز\n4. خلط المكونات"
        },
        "محشي": {
            "مقادير": "ورق عنب، أرز، لحمة مفرومة، بقدونس",
            "طريقة": "1. نقع ورق العنب\n2. خلط الحشوة\n3. لف الورق\n4. الطبخ"
        },
        "ملوخية": {
            "مقادير": "ملوخية، شوربة فراخ، ثوم، كزبرة",
            "طريقة": "1. تحضير الشوربة\n2. تقطيع الملوخية\n3. الطبخ مع التحريك"
        }
    }
    
    if dish_name in recipes:
        recipe = recipes[dish_name]
        embed = discord.Embed(
            title=f"👩‍🍳 وصفة {dish_name}",
            color=0xdaa520
        )
        embed.add_field(name="🥘 المقادير", value=recipe["مقادير"], inline=False)
        embed.add_field(name="📋 طريقة التحضير", value=recipe["طريقة"], inline=False)
    else:
        embed = discord.Embed(
            title="❌ وصفة غير موجودة",
            description=f"الوصفات المتاحة: {', '.join(recipes.keys())}",
            color=0xff0000
        )
    
    await ctx.send(embed=embed)

@bot.command(name='مطعم_عشوائي', aliases=['random_restaurant'])
async def random_restaurant(ctx):
    """اقتراح مطعم عشوائي"""
    restaurants = [
        {"name": "مطعم الأصالة", "type": "مأكولات شعبية", "rating": "⭐⭐⭐⭐⭐"},
        {"name": "بيت الشاورما", "type": "شاورما ومشاوي", "rating": "⭐⭐⭐⭐"},
        {"name": "مطعم البحر", "type": "مأكولات بحرية", "rating": "⭐⭐⭐⭐⭐"},
        {"name": "كشك الفول", "type": "إفطار شعبي", "rating": "⭐⭐⭐"},
        {"name": "مطعم الملك", "type": "مأكولات ملكية", "rating": "⭐⭐⭐⭐"}
    ]
    
    restaurant = random.choice(restaurants)
    
    embed = discord.Embed(
        title="🍽️ اقتراح مطعم",
        description=f"**{restaurant['name']}**\n"
                   f"النوع: {restaurant['type']}\n"
                   f"التقييم: {restaurant['rating']}",
        color=0xff8c00
    )
    
    await ctx.send(embed=embed)

# ===== المهام الدورية =====

@tasks.loop(hours=1)
async def daily_tasks():
    """مهام دورية كل ساعة"""
    # يمكن إضافة مهام دورية هنا مثل:
    # - تنظيف قاعدة البيانات
    # - إرسال رسائل تذكيرية
    # - تحديث الإحصائيات
    pass

@daily_tasks.before_loop
async def before_daily_tasks():
    """انتظار حتى يصبح البوت جاهزاً"""
    await bot.wait_until_ready()

# معالجة الأخطاء
@bot.event
async def on_command_error(ctx, error):
    """معالجة أخطاء الأوامر"""
    if isinstance(error, commands.CommandNotFound):
        embed = discord.Embed(
            title="❌ أمر غير موجود",
            description="استخدم `!مساعدة` لعرض جميع الأوامر المتاحة",
            color=0xff0000
        )
        await ctx.send(embed=embed, delete_after=10)
    
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ ليس لديك الصلاحيات المطلوبة لهذا الأمر!")
    
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"❌ معطى مطلوب مفقود! استخدم `!مساعدة` للمزيد من المعلومات")
    
    else:
        logger.error(f"خطأ غير متوقع: {error}")
        await ctx.send("❌ حدث خطأ غير متوقع! يرجى المحاولة مرة أخرى")

# تشغيل البوت
if __name__ == "__main__":
    token = os.getenv('DISCORD_BOT_TOKEN')
    
    if not token:
        print("❌ يرجى تعيين متغير DISCORD_BOT_TOKEN في بيئة النظام")
        print("قم بإضافة توكن البوت إلى متغيرات البيئة")
    else:
        print("🚀 بدء تشغيل البوت العربي...")
        try:
            bot.run(token)
        except Exception as e:
            print(f"❌ خطأ في تشغيل البوت: {e}")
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
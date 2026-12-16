import discord
from discord.ext import commands
import datetime
import os
from flask import Flask, jsonify
import threading

# --- DATABASE ---
users_db = {}

# --- BOT SETUP ---
bot = commands.Bot(command_prefix="/", intents=discord.Intents.all(), help_command=None)

@bot.event
async def on_ready():
    print(f"NEXAFF Bot is Online - {bot.user}")

# --- HELP PANEL ---
@bot.command()
async def nexaff_help(ctx):
    """NEXAFF Help Panel"""
    embed = discord.Embed(
        title="🔥 NEXAFF - HELP PANEL",
        description="Welcome to **NEXAFF** - Old FF 2019 Experience!",
        color=0xFF5500
    )
    embed.add_field(name="🟢 /unlock <UID>", value="Public - 30 Min - 1 Time Per Day", inline=False)
    embed.add_field(name="🟡 /give <UID>", value="Helper Only - 1 Hour - Unlimited", inline=False)
    embed.add_field(name="👑 /give-vip <UID> <7d/30d/lifetime>", value="Owner Only - VIP Unlock", inline=False)
    embed.add_field(name="💜 /add-reseller <UID>", value="Owner Only - Lifetime Unlock", inline=False)
    embed.add_field(name="🔍 /check <UID>", value="Check UID Status", inline=False)
    embed.add_field(name="💎 BOOST", value="Boost Server = 7 Days VIP Auto!", inline=False)
    embed.add_field(name="📱 APP", value="Download NEXAFF App & Enter Your UID", inline=False)
    embed.set_footer(text="NEXAFF | Made For Gamers")
    await ctx.send(embed=embed)

@bot.command()
async def unlock(ctx, uid: str):
    """Public - 1 time per day - 30 min"""
    today = datetime.date.today()
    if users_db.get(uid, {}).get("last_daily") == today:
        await ctx.send(f"❌ UID: {uid} - You already used your daily unlock! Try again tomorrow.\nUse /help for more info.")
        return
    unlock_until = datetime.datetime.now() + datetime.timedelta(minutes=30)
    users_db[uid] = {"role": "public", "unlock_until": unlock_until, "last_daily": today}
    await ctx.send(f"🟢 **NEXAFF UNLOCKED**\nUID: {uid}\nTime: 30 Minutes\nEnjoy Old FF 2019!")

@bot.command()
async def give(ctx, uid: str):
    """Helper Only - 1 Hour - Unlimited"""
    unlock_until = datetime.datetime.now() + datetime.timedelta(hours=1)
    users_db[uid] = {"role": "helper", "unlock_until": unlock_until}
    await ctx.send(f"🟢 **NEXAFF Helper Unlock**\nUID: {uid}\nTime: 1 Hour")

@bot.command()
async def give_vip(ctx, uid: str, days: str):
    """Owner Only - /give-vip UID 7d / 30d / lifetime"""
    if days == "lifetime":
        users_db[uid] = {"role": "vip", "unlock_until": None}
        await ctx.send(f"👑 **NEXAFF VIP**\nUID: {uid}\nDuration: LIFETIME")
    else:
        days_num = int(days.replace("d", ""))
        unlock_until = datetime.datetime.now() + datetime.timedelta(days=days_num)
        users_db[uid] = {"role": "vip", "unlock_until": unlock_until}
        await ctx.send(f"👑 **NEXAFF VIP**\nUID: {uid}\nDuration: {days_num} Days")

@bot.command()
async def add_reseller(ctx, uid: str):
    """Owner Only - Lifetime Unlock"""
    users_db[uid] = {"role": "reseller", "unlock_until": None}
    await ctx.send(f"👑 **NEXAFF RESELLER**\nUID: {uid} - LIFETIME UNLOCK!")

@bot.command()
async def check(ctx, uid: str):
    """Check UID Status"""
    data = users_db.get(uid)
    if not data:
        await ctx.send(f"🔴 UID: {uid} - LOCKED\nUse /unlock to unlock!")
    else:
        await ctx.send(f"🟢 UID: {uid} - Role: {data['role']} - Until: {data.get('unlock_until')}")

@bot.event
async def on_member_update(before, after):
    """Auto Detect Server Boost - 7 Days VIP"""
    if not before.premium_since and after.premium_since:
        uid = str(after.id)
        unlock_until = datetime.datetime.now() + datetime.timedelta(days=7)
        users_db[uid] = {"role": "boost-vip", "unlock_until": unlock_until}
        channel = discord.utils.get(after.guild.channels, name="nexaff-vip")
        if channel:
            await channel.send(f"💜 **BOOST VIP!** {after.mention} boosted the server!\n7 Days NEXAFF VIP Activated!")

# --- API FOR NEXAFF APP ---
app = Flask(__name__)

@app.route("/check/<uid>")
def check_uid(uid):
    data = users_db.get(uid)
    if not data:
        return jsonify({"unlocked": False, "role": "locked"})
    unlock_until = data.get("unlock_until")
    if unlock_until and datetime.datetime.now() > unlock_until:
        return jsonify({"unlocked": False, "role": "expired"})
    return jsonify({"unlocked": True, "role": data["role"], "until": str(unlock_until)})

@app.route("/")
def home():
    return "NEXAFF API is Online!"

def run_api():
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port)

# --- RUN BOTH ---
threading.Thread(target=run_api).start()
bot.run(os.getenv("DISCORD_TOKEN"))

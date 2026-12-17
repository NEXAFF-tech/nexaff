import discord
from discord.ext import commands, tasks
import os
import json
import datetime
import random
import string
from flask import Flask
import threading

# ========== WEB SERVER ==========
app = Flask(__name__)

@app.route('/')
def home():
    return "NEXAFF API is Online!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

threading.Thread(target=run_web, daemon=True).start()

# ========== CONFIG ==========
OWNER_ID = int(os.environ.get("OWNER_ID", "1468892543532925028"))
DATA_FILE = "data.json"

def load_data():
    default = {
        "vip": {},
        "resellers": [],
        "helpers": [],
        "boosters": [],
        "booster_managers": [],
        "keys": {},
        "reseller_uids": {},
        "booster_unlocks": {},
        "unlock_cooldowns": {},
        "booster_start": {}
    }
    if not os.path.exists(DATA_FILE):
        return default
    try:
        with open(DATA_FILE, "r") as f:
            d = json.load(f)
            for k, v in default.items():
                if k not in d:
                    d[k] = v
            return d
    except:
        return default

def save_data(d):
    with open(DATA_FILE, "w") as f:
        json.dump(d, f, indent=4)

data = load_data()

# ========== BOT SETUP ==========
intents = discord.Intents.all()
bot = commands.Bot(command_prefix="/", intents=intents, help_command=None)

def is_owner(ctx):
    return ctx.author.id == OWNER_ID

def is_reseller(ctx):
    return ctx.author.id in data["resellers"]

def is_helper(ctx):
    return ctx.author.id in data["helpers"]

def is_booster_manager(ctx):
    return ctx.author.id in data["booster_managers"]

def is_staff(ctx):
    return is_owner(ctx) or is_reseller(ctx) or is_helper(ctx)

def is_booster_staff(ctx):
    return is_owner(ctx) or is_booster_manager(ctx)

def give_vip(member_id, days):
    end = datetime.datetime.now() + datetime.timedelta(days=days)
    data["vip"][str(member_id)] = end.isoformat()
    save_data(data)
    return end

def remove_vip(member_id):
    if str(member_id) in data["vip"]:
        del data["vip"][str(member_id)]
        save_data(data)
        return True
    return False

def remove_booster_all(user_id_int):
    uid = str(user_id_int)
    if user_id_int in data["boosters"]:
        data["boosters"].remove(user_id_int)
    if uid in data["vip"]:
        del data["vip"][uid]
    if uid in data["booster_unlocks"]:
        del data["booster_unlocks"][uid]
    if uid in data["unlock_cooldowns"]:
        del data["unlock_cooldowns"][uid]
    if uid in data["booster_start"]:
        del data["booster_start"][uid]
    save_data(data)

# ========== EVENTS ==========
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} - NEXAFF ONLINE")
    check_vip_expiry.start()
    check_unlock_expiry.start()

@bot.event
async def on_member_update(before, after):
    # BOOST START - User just boosted
    if before.premium_since is None and after.premium_since is not None:
        try:
            data["booster_start"][str(after.id)] = datetime.datetime.now().isoformat()
            save_data(data)
            owner = await bot.fetch_user(OWNER_ID)
            await owner.send(f"🚀 **BOOST ALERT!**\n{after.mention} boosted the server!\nUse `/booster add @{after.name}` to give 7 days VIP!")
        except:
            pass
    # BOOST END - User cancelled boost / boost removed
    if before.premium_since is not None and after.premium_since is None:
        try:
            remove_booster_all(after.id)
            owner = await bot.fetch_user(OWNER_ID)
            await owner.send(f"⚠️ **BOOST ENDED!**\n{after.mention} boost ended!\nBooster VIP + Unlock auto removed!")
        except:
            pass

@tasks.loop(minutes=1)
async def check_vip_expiry():
    now = datetime.datetime.now()
    changed = False
    for uid, end_str in list(data["vip"].items()):
        try:
            if now > datetime.datetime.fromisoformat(end_str):
                del data["vip"][uid]
                changed = True
        except:
            pass
    # BOOSTER 30 DAYS EXPIRY - Boost lasts 30 days
    for uid, start_str in list(data.get("booster_start", {}).items()):
        try:
            start = datetime.datetime.fromisoformat(start_str)
            if (now - start).days >= 30:
                uid_int = int(uid)
                if uid_int in data["boosters"]:
                    data["boosters"].remove(uid_int)
                if uid in data["vip"]:
                    del data["vip"][uid]
                if uid in data["booster_unlocks"]:
                    del data["booster_unlocks"][uid]
                if uid in data["unlock_cooldowns"]:
                    del data["unlock_cooldowns"][uid]
                del data["booster_start"][uid]
                changed = True
                try:
                    owner = await bot.fetch_user(OWNER_ID)
                    await owner.send(f"⚠️ **BOOST 30 DAYS EXPIRED!**\n<@{uid}> 30 days boost ended! Auto removed!")
                except:
                    pass
        except:
            pass
    if changed:
        save_data(data)

@tasks.loop(minutes=1)
async def check_unlock_expiry():
    now = datetime.datetime.now()
    changed = False
    for uid, end_str in list(data["booster_unlocks"].items()):
        try:
            if now > datetime.datetime.fromisoformat(end_str):
                del data["booster_unlocks"][uid]
                changed = True
        except:
            pass
    if changed:
        save_data(data)

# ========== 1. HELP / PANEL / PING ==========
@bot.command(name="nexaff_help")
async def nexaff_help(ctx):
    e = discord.Embed(title="🔥 NEXAFF BOT - HELP PANEL", color=0x00ff00)
    e.add_field(name="👤 User Commands", value="`/nexaff_help` - This panel\n`/staff list` - Staff list\n`/vip check` - Check your VIP\n`/check <key>` - Check key\n`/userinfo @user` - User info\n`/ping` - Bot ping", inline=False)
    e.add_field(name="💎 VIP", value="`/vip add @friend <days>` - Give VIP\n`/vip remove @friend` - Remove VIP\n`/vip list` - All VIP list", inline=False)
    e.add_field(name="🚀 Booster System", value="`/booster add @user` - Give Booster 7 days VIP\n`/booster remove @user` - Remove Booster\n`/booster list` - Booster list\n`/open` - Booster Unlock 30 mins\n`/unlockstatus` - Check your unlock time", inline=False)
    e.add_field(name="👑 Owner Only", value="`/reseller add @user` / `/reseller setuid @user`\n`/helper add @user`\n`/boostermanager add @user`\n`/key gen <days>`\n`/announce <msg>`\n`/giveaway <prize>`", inline=False)
    e.add_field(name="💎 VIP PERKS", value="• 24/7 Account Unlock\n• Priority Support\n• Premium Keys\n• No Cooldown", inline=False)
    e.add_field(name="🚀 BOOSTER PERKS", value="• 30 Mins Account Unlock\n• 10 Mins Cooldown After Unlock\n• No Daily Limit\n• Works Until Booster Ends", inline=False)
    await ctx.send(embed=e)

@bot.command(name="panel")
async def panel(ctx):
    await nexaff_help(ctx)

@bot.command(name="ping")
async def ping_cmd(ctx):
    await ctx.send(f"🏓 Pong! `{round(bot.latency * 1000)}ms` - Bot Online!")

# ========== 2. VIP SYSTEM ==========
@bot.command(name="vip")
async def vip_cmd(ctx, action: str = None, member: discord.Member = None, days: int = 7):
    if action is None:
        await ctx.send("Use:\n`/vip add @friend <days>` - Give VIP\n`/vip remove @friend` - Remove VIP\n`/vip list` - List\n`/vip check` - Check")
        return
    action = action.lower()
    if action == "check":
        target = member or ctx.author
        end_str = data["vip"].get(str(target.id))
        if end_str:
            end = datetime.datetime.fromisoformat(end_str)
            left = (end - datetime.datetime.now()).days
            await ctx.send(f"✅ {target.mention} has VIP! **{left} days** left, Ends: {end.strftime('%d/%m/%Y')}")
        else:
            await ctx.send(f"❌ {target.mention} has no VIP!")
        return
    if action == "list":
        if not data["vip"]:
            await ctx.send("No one has VIP!")
            return
        msg = "**💎 VIP LIST:**\n"
        for uid, end_str in data["vip"].items():
            try:
                end = datetime.datetime.fromisoformat(end_str)
                msg += f"<@{uid}> - Ends: {end.strftime('%d/%m/%Y')}\n"
            except:
                pass
        await ctx.send(msg)
        return
    if action == "add":
        if not is_staff(ctx):
            await ctx.send("❌ Only Staff can give VIP!")
            return
        if member is None:
            await ctx.send("Use: `/vip add @friend <days>`\nExample: `/vip add @Rahim 7`")
            return
        end = give_vip(member.id, days)
        await ctx.send(f"✅ **VIP ADD SUCCESS!**\n{member.mention} got **{days} days VIP**! 🎉\nEnds: {end.strftime('%d/%m/%Y')}\nPerks: 24/7 Unlock + Priority Support")
        return
    if action == "remove":
        if not is_staff(ctx):
            await ctx.send("❌ Only Staff can remove VIP!")
            return
        if member is None:
            await ctx.send("Use: `/vip remove @friend`")
            return
        if remove_vip(member.id):
            await ctx.send(f"✅ {member.mention} VIP **removed**!")
        else:
            await ctx.send(f"❌ {member.mention} had no VIP!")
        return

# ========== 3. BOOSTER MANAGER ROLE - OWNER ONLY ==========
@bot.command(name="boostermanager")
async def boostermanager_cmd(ctx, action: str = None, member: discord.Member = None):
    if not is_owner(ctx):
        await ctx.send("❌ Only **Owner** can do this!")
        return
    if action is None:
        await ctx.send("Use: `/boostermanager add @user` / `/boostermanager remove @user` / `/boostermanager list`")
        return
    action = action.lower()
    if action == "list":
        if not data["booster_managers"]:
            await ctx.send("No Booster Managers!")
            return
        msg = "**🚀 BOOSTER MANAGER LIST:**\n"
        for uid in data["booster_managers"]:
            msg += f"<@{uid}>\n"
        await ctx.send(msg)
        return
    if member is None:
        await ctx.send("Use: `/boostermanager add @user`")
        return
    if action == "add":
        if member.id not in data["booster_managers"]:
            data["booster_managers"].append(member.id)
            save_data(data)
        await ctx.send(f"✅ {member.mention} is now **BOOSTER MANAGER**! 🚀\nJob: Find Boosters, Give them VIP, Remove if needed.")
    elif action == "remove":
        if member.id in data["booster_managers"]:
            data["booster_managers"].remove(member.id)
            save_data(data)
        await ctx.send(f"✅ {member.mention} Booster Manager removed!")

# ========== 4. BOOSTER SYSTEM - OWNER + BOOSTER MANAGER ==========
@bot.command(name="booster")
async def booster_cmd(ctx, action: str = None, member: discord.Member = None):
    if action is None:
        await ctx.send("Use: `/booster add @user` / `/booster remove @user` / `/booster list`")
        return
    action = action.lower()
    if action == "list":
        if not data["boosters"]:
            await ctx.send("No Boosters!")
            return
        msg = "**🚀 BOOSTER LIST:**\n"
        for uid in data["boosters"]:
            msg += f"<@{uid}>\n"
        await ctx.send(msg)
        return
    if action == "add":
        if not is_booster_staff(ctx):
            await ctx.send("❌ Only Owner / Booster Manager can do this!")
            return
        if member is None:
            await ctx.send("Use: `/booster add @user`")
            return
        if member.id not in data["boosters"]:
            data["boosters"].append(member.id)
        if str(member.id) not in data["booster_start"]:
            data["booster_start"][str(member.id)] = datetime.datetime.now().isoformat()
        end = give_vip(member.id, 7)
        await ctx.send(f"🚀 **BOOSTER REWARD!** {member.mention} got **7 days VIP**! 🎉\nPerks: 30 Mins Unlock + 10 Mins Cooldown + No Daily Limit")
        return
    if action == "remove":
        if not is_booster_staff(ctx):
            await ctx.send("❌ Only Owner / Booster Manager can do this!")
            return
        if member is None:
            await ctx.send("Use: `/booster remove @user`")
            return
        remove_booster_all(member.id)
        await ctx.send(f"✅ {member.mention} Booster removed! VIP + Unlock cleared.")

# ========== 5. BOOSTER UNLOCK - 30 MINS + 10 MINS COOLDOWN ==========
@bot.command(name="open")
async def open_cmd(ctx):
    user_id = str(ctx.author.id)
    if ctx.author.id not in data["boosters"]:
        await ctx.send("❌ Only **Boosters** can use this!\nBoost the server to unlock this feature!")
        return
    now = datetime.datetime.now()
    if user_id in data["booster_unlocks"]:
        try:
            end = datetime.datetime.fromisoformat(data["booster_unlocks"][user_id])
            if now < end:
                left = int((end - now).total_seconds() // 60)
                await ctx.send(f"✅ Your account is already **OPEN**!\nTime left: **{left} mins**\nUse `/unlockstatus` to check.")
                return
            else:
                del data["booster_unlocks"][user_id]
        except:
            pass
    if user_id in data["unlock_cooldowns"]:
        try:
            cd_end = datetime.datetime.fromisoformat(data["unlock_cooldowns"][user_id])
            if now < cd_end:
                left_sec = int((cd_end - now).total_seconds())
                left_min = left_sec // 60
                left_s = left_sec % 60
                await ctx.send(f"⏳ **Cooldown!** Please wait **{left_min} min {left_s} sec** then try again.\nThis stops spam.")
                return
        except:
            pass
    unlock_end = now + datetime.timedelta(minutes=30)
    cooldown_end = unlock_end + datetime.timedelta(minutes=10)
    data["booster_unlocks"][user_id] = unlock_end.isoformat()
    data["unlock_cooldowns"][user_id] = cooldown_end.isoformat()
    save_data(data)
    await ctx.send(f"🔓 **ACCOUNT OPENED!**\n{ctx.author.mention} your account is open for **30 mins**!\nEnds: {unlock_end.strftime('%H:%M')}\nAfter that, 10 mins cooldown, then you can open again. No daily limit!")

@bot.command(name="unlockstatus")
async def unlockstatus_cmd(ctx):
    user_id = str(ctx.author.id)
    now = datetime.datetime.now()
    if user_id in data["booster_unlocks"]:
        try:
            end = datetime.datetime.fromisoformat(data["booster_unlocks"][user_id])
            if now < end:
                left = int((end - now).total_seconds() // 60)
                await ctx.send(f"🔓 Your account is **OPEN**! Time left: **{left} mins**")
                return
        except:
            pass
    if user_id in data["unlock_cooldowns"]:
        try:
            cd_end = datetime.datetime.fromisoformat(data["unlock_cooldowns"][user_id])
            if now < cd_end:
                left_sec = int((cd_end - now).total_seconds())
                await ctx.send(f"⏳ Cooldown: **{left_sec // 60} min {left_sec % 60} sec** left.")
                return
        except:
            pass
    await ctx.send("🔒 Your account is **CLOSED**.\nUse `/open` to open for 30 mins (Booster Only).")

# ========== 6. RESELLER - OWNER ONLY + UID SET ==========
@bot.command(name="reseller")
async def reseller_cmd(ctx, action: str = None, member: discord.Member = None):
    if not is_owner(ctx):
        await ctx.send("❌ Only **Owner** can do this!")
        return
    if action is None:
        await ctx.send("Use: `/reseller add @user` / `/reseller remove @user` / `/reseller setuid @user` / `/reseller list`")
        return
    action = action.lower()
    if action == "list":
        if not data["resellers"]:
            await ctx.send("No Resellers!")
            return
        msg = "**💎 RESELLER LIST:**\n"
        for uid in data["resellers"]:
            note = data["reseller_uids"].get(str(uid), "No Note")
            msg += f"<@{uid}> - UID: `{uid}` - Note: {note}\n"
        await ctx.send(msg)
        return
    if member is None:
        await ctx.send("Use: `/reseller add @user`")
        return
    if action == "add":
        if member.id not in data["resellers"]:
            data["resellers"].append(member.id)
            save_data(data)
        await ctx.send(f"✅ {member.mention} is now **RESELLER**! 👑 UID: `{member.id}`")
    elif action == "remove":
        if member.id in data["resellers"]:
            data["resellers"].remove(member.id)
            save_data(data)
        await ctx.send(f"✅ {member.mention} Reseller removed!")
    elif action == "setuid":
        data["reseller_uids"][str(member.id)] = f"Reseller - {member.name} - UID Set by Owner"
        save_data(data)
        await ctx.send(f"✅ **RESELLER UID SET!**\n{member.mention}\nUID: `{member.id}`\nName: {member.name}")

# ========== 7. HELPER - OWNER ONLY ==========
@bot.command(name="helper")
async def helper_cmd(ctx, action: str = None, member: discord.Member = None):
    if not is_owner(ctx):
        await ctx.send("❌ Only **Owner** can do this!")
        return
    if action is None:
        await ctx.send("Use: `/helper add @user` / `/helper remove @user` / `/helper list`")
        return
    action = action.lower()
    if action == "list":
        if not data["helpers"]:
            await ctx.send("No Helpers!")
            return
        msg = "**🛠️ HELPER LIST:**\n"
        for uid in data["helpers"]:
            msg += f"<@{uid}>\n"
        await ctx.send(msg)
        return
    if member is None:
        await ctx.send("Use: `/helper add @user`")
        return
    if action == "add":
        if member.id not in data["helpers"]:
            data["helpers"].append(member.id)
            save_data(data)
        await ctx.send(f"✅ {member.mention} is now **HELPER**! 🛠️")
    elif action == "remove":
        if member.id in data["helpers"]:
            data["helpers"].remove(member.id)
            save_data(data)
        await ctx.send(f"✅ {member.mention} Helper removed!")

# ========== 8. STAFF LIST ==========
@bot.command(name="staff")
async def staff_cmd(ctx, action: str = None):
    if action is None or action.lower() != "list":
        await ctx.send("Use: `/staff list`")
        return
    e = discord.Embed(title="👑 NEXAFF STAFF LIST", color=0xffd700)
    e.add_field(name="👑 MASTER / OWNER", value=f"<@{OWNER_ID}>", inline=False)
    if data["resellers"]:
        res = "\n".join([f"<@{uid}> - Reseller/Admin" for uid in data["resellers"]])
        e.add_field(name="💎 RESELLER / ADMIN", value=res, inline=False)
    else:
        e.add_field(name="💎 RESELLER / ADMIN", value="No Reseller", inline=False)
    if data["helpers"]:
        h = "\n".join([f"<@{uid}> - Helper" for uid in data["helpers"]])
        e.add_field(name="🛠️ HELPERS", value=h, inline=False)
    else:
        e.add_field(name="🛠️ HELPERS", value="No Helper", inline=False)
    if data["booster_managers"]:
        bm = "\n".join([f"<@{uid}> - Booster Manager" for uid in data["booster_managers"]])
        e.add_field(name="🚀 BOOSTER MANAGERS", value=bm, inline=False)
    else:
        e.add_field(name="🚀 BOOSTER MANAGERS", value="No Booster Manager", inline=False)
    if data["boosters"]:
        b = "\n".join([f"<@{uid}>" for uid in data["boosters"]])
        e.add_field(name="🚀 BOOSTERS", value=b, inline=False)
    await ctx.send(embed=e)

# ========== 9. KEY / UNLOCK / CHECK ==========
@bot.command(name="key")
async def key_cmd(ctx, action: str = None, days: int = 1):
    if action is None or action.lower() != "gen":
        await ctx.send("Use: `/key gen <days>`")
        return
    if not is_staff(ctx):
        await ctx.send("❌ Only Staff can generate Keys!")
        return
    key = "NEXA-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=10))
    data["keys"][key] = {"days": days, "used_by": None}
    save_data(data)
    await ctx.send(f"✅ Key Generated!\n`{key}`\nDuration: {days} days")

@bot.command(name="unlock")
async def unlock_cmd(ctx, key: str = None):
    if key is None:
        await ctx.send("Use: `/unlock <key>`")
        return
    info = data["keys"].get(key)
    if not info:
        await ctx.send("❌ Invalid Key!")
        return
    if info["used_by"] is not None:
        await ctx.send("❌ This Key is already used!")
        return
    days = info["days"]
    end = give_vip(ctx.author.id, days)
    data["keys"][key]["used_by"] = ctx.author.id
    save_data(data)
    await ctx.send(f"✅ **UNLOCK SUCCESS!**\nYou got **{days} days VIP**! 24/7 Unlock Active! 🔓")

@bot.command(name="check")
async def check_cmd(ctx, key: str = None):
    if key is None:
        await ctx.send("Use: `/check <key>`")
        return
    if key in data["keys"]:
        info = data["keys"][key]
        status = "Not Used" if info["used_by"] is None else "Already Used"
        await ctx.send(f"✅ Key Valid! Duration: {info['days']} days - {status}")
    else:
        await ctx.send("❌ Invalid Key!")

# ========== 10. USERINFO + ANNOUNCE + GIVEAWAY ==========
@bot.command(name="userinfo")
async def userinfo_cmd(ctx, member: discord.Member = None):
    target = member or ctx.author
    e = discord.Embed(title=f"👤 {target.name}", color=0x0099ff)
    e.add_field(name="ID", value=target.id, inline=True)
    e.add_field(name="Joined", value=target.joined_at.strftime('%d/%m/%Y') if target.joined_at else "N/A", inline=True)
    is_vip = str(target.id) in data["vip"]
    e.add_field(name="VIP", value="✅ YES" if is_vip else "❌ NO", inline=True)
    await ctx.send(embed=e)

@bot.command(name="announce")
async def announce_cmd(ctx, *, msg: str = None):
    if not is_owner(ctx):
        await ctx.send("❌ Only Owner can announce!")
        return
    if msg is None:
        await ctx.send("Use: `/announce Your message`")
        return
    e = discord.Embed(title="📢 NEXAFF ANNOUNCEMENT", description=msg, color=0xff0000)
    await ctx.send(embed=e)

@bot.command(name="giveaway")
async def giveaway_cmd(ctx, *, prize: str = None):
    if not is_owner(ctx):
        await ctx.send("❌ Only Owner can start Giveaway!")
        return
    if prize is None:
        await ctx.send("Use: `/giveaway Prize name`")
        return
    e = discord.Embed(title="🎉 GIVEAWAY!", description=f"Prize: **{prize}**\nReact 🎉 to join!", color=0xff00ff)
    msg = await ctx.send(embed=e)
    await msg.add_reaction("🎉")

# ========== RUN ==========
TOKEN = os.environ.get("DISCORD_TOKEN")
if not TOKEN:
    print("ERROR: DISCORD_TOKEN missing!")
else:
    bot.run(TOKEN)

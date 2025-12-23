import discord
from discord.ext import commands, tasks
import json
import os
import asyncio
from datetime import datetime, timedelta

# --- CONFIGURATION ---
TOKEN = 'YOUR_BOT_TOKEN_HERE' 
XP_PER_MESSAGE = 10
XP_PER_MINUTE_VOICE = 20
COOLDOWN_SECONDS = 5 

# MAP LEVELS TO ROLE NAMES (Make sure these roles exist in your server!)
# Format: { Level_Number : "Role Name" }
LEVEL_ROLES = {
    5: "Bronze Member",
    10: "Silver Member", 
    20: "Gold Member"
}

# Setup Intents
intents = discord.Intents.default()
intents.members = True
intents.presences = True
intents.message_content = True

bot = commands.Bot(command_prefix='!', intents=intents)

DATA_FILE = 'levels.json'
user_data = {}
cooldowns = {}

# --- HELPER FUNCTIONS ---

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r') as f:
            user_data = json.load(f)
    else:
        user_data = {}

def save_data():
    with open(DATA_FILE, 'w') as f:
        json.dump(user_data, f, indent=4)

def get_level_xp(level):
    return 100 + (level * 50) 

async def add_xp(ctx_or_member, amount, is_voice=False):
    if isinstance(ctx_or_member, discord.Member):
        user = ctx_or_member
        guild = user.guild
        channel = None
    else:
        user = ctx_or_member.author
        guild = ctx_or_member.guild
        channel = ctx_or_member.channel

    user_id = str(user.id)

    if user.bot:
        return

    if user_id not in user_data:
        user_data[user_id] = {'xp': 0, 'level': 1}

    user_data[user_id]['xp'] += amount
    
    current_xp = user_data[user_id]['xp']
    current_level = user_data[user_id]['level']
    xp_needed = get_level_xp(current_level)

    if current_xp >= xp_needed:
        # LEVEL UP LOGIC
        user_data[user_id]['level'] += 1
        user_data[user_id]['xp'] -= xp_needed 
        new_level = user_data[user_id]['level']
        save_data()

        # Send notification
        if channel:
            await channel.send(f"🎉 {user.mention} leveled up to **Level {new_level}**!")

        # --- NEW: CHECK FOR ROLE REWARDS ---
        if new_level in LEVEL_ROLES:
            role_name = LEVEL_ROLES[new_level]
            role = discord.utils.get(guild.roles, name=role_name)
            
            if role:
                try:
                    await user.add_roles(role)
                    if channel:
                        await channel.send(f"🌟 You have unlocked the **{role_name}** role!")
                except discord.Forbidden:
                    print(f"Error: Bot does not have permission to add role {role_name}")
            else:
                print(f"Error: Role '{role_name}' not found in server.")

# --- EVENTS ---

@bot.event
async def on_ready():
    print(f'Logged in as {bot.user.name}')
    load_data()
    check_voice_activity.start()

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    user_id = str(message.author.id)
    now = datetime.now()
    
    if user_id in cooldowns:
        if now - cooldowns[user_id] < timedelta(seconds=COOLDOWN_SECONDS):
            await bot.process_commands(message)
            return

    cooldowns[user_id] = now
    await add_xp(message, XP_PER_MESSAGE)
    save_data() 
    await bot.process_commands(message)

# --- VOICE XP LOOP ---

@tasks.loop(minutes=1)
async def check_voice_activity():
    for guild in bot.guilds:
        for member in guild.members:
            if member.voice and member.voice.channel:
                if not member.voice.self_deaf and not member.voice.afk:
                    await add_xp(member, XP_PER_MINUTE_VOICE, is_voice=True)
    save_data()

@check_voice_activity.before_loop
async def before_voice_check():
    await bot.wait_until_ready()

# --- COMMANDS ---

@bot.command()
async def rank(ctx, member: discord.Member = None):
    if not member:
        member = ctx.author
    
    user_id = str(member.id)
    
    if user_id in user_data:
        lvl = user_data[user_id]['level']
        xp = user_data[user_id]['xp']
        needed = get_level_xp(lvl)
        
        embed = discord.Embed(title=f"Rank for {member.display_name}", color=discord.Color.blue())
        embed.add_field(name="Level", value=str(lvl), inline=True)
        embed.add_field(name="XP", value=f"{xp} / {needed}", inline=True)
        embed.set_thumbnail(url=member.display_avatar.url)
        
        await ctx.send(embed=embed)
    else:
        await ctx.send(f"{member.display_name} has no XP yet!")

bot.run(TOKEN)

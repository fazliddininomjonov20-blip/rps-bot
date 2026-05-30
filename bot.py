#!/usr/bin/env python3
"""
The Hardest Rock Paper Scissors Ever - Telegram Bot
15-element RPS game for group play
"""

import logging
import random
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ContextTypes, MessageHandler, filters
)

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ─── Game Elements & Win Conditions ───────────────────────────────────────────
# Each element beats the listed elements
BEATS = {
    "🪨 Rock":      ["✂️ Scissors", "🔥 Fire", "🐍 Snake", "🧻 Sponge", "🌳 Tree"],
    "✂️ Scissors":  ["📄 Paper", "🐍 Snake", "🧻 Sponge", "🌳 Tree", "💧 Water"],
    "📄 Paper":     ["🪨 Rock", "🌬️ Air", "💧 Water", "🐺 Wolf", "🔫 Gun"],
    "🔥 Fire":      ["✂️ Scissors", "📄 Paper", "🐍 Snake", "🌳 Tree", "💧 Water"],
    "🌬️ Air":       ["🔥 Fire", "✂️ Scissors", "🐍 Snake", "🧻 Sponge", "🌳 Tree"],
    "💧 Water":     ["🔥 Fire", "🪨 Rock", "🌬️ Air", "🐺 Wolf", "🌳 Tree"],
    "🐍 Snake":     ["🧻 Sponge", "🌬️ Air", "💧 Water", "🐺 Wolf", "⚡ Lightning"],
    "👤 Human":     ["🐍 Snake", "🐺 Wolf", "🌳 Tree", "🧻 Sponge", "🌬️ Air"],
    "🌳 Tree":      ["🐍 Snake", "🌬️ Air", "💧 Water", "🧻 Sponge", "⚡ Lightning"],
    "🐺 Wolf":      ["🐍 Snake", "✂️ Scissors", "🔥 Fire", "⚡ Lightning", "🌬️ Air"],
    "🧻 Sponge":    ["💧 Water", "📄 Paper", "🌬️ Air", "🔫 Gun", "⚡ Lightning"],
    "🔫 Gun":       ["🪨 Rock", "✂️ Scissors", "🐍 Snake", "🌳 Tree", "🐺 Wolf"],
    "⚡ Lightning": ["🔥 Fire", "🪨 Rock", "🔫 Gun", "✂️ Scissors", "📄 Paper"],
    "😈 Devil":     ["⚡ Lightning", "🔫 Gun", "🔥 Fire", "🌬️ Air", "💧 Water"],
    "🐉 Dragon":    ["😈 Devil", "⚡ Lightning", "🔫 Gun", "🐺 Wolf", "👤 Human"],
}

ELEMENTS = list(BEATS.keys())

ELEMENT_NAMES = {e.split(" ", 1)[1]: e for e in ELEMENTS}  # "Rock" -> "🪨 Rock"

# ─── In-memory Game State ──────────────────────────────────────────────────────
# games[chat_id] = {
#   "players": {user_id: {"name": str, "choice": str|None, "score": int}},
#   "round": int,
#   "active": bool,
#   "host": user_id,
#   "max_rounds": int
# }
games = {}

# ─── Helpers ──────────────────────────────────────────────────────────────────

def get_winner(a: str, b: str) -> str:
    """Returns 'a', 'b', or 'tie'"""
    if a == b:
        return "tie"
    if b in BEATS.get(a, []):
        return "a"
    return "b"


def build_element_keyboard() -> InlineKeyboardMarkup:
    """3-column keyboard of all 15 elements"""
    buttons = []
    row = []
    for i, elem in enumerate(ELEMENTS):
        row.append(InlineKeyboardButton(elem, callback_data=f"pick:{elem}"))
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(buttons)


def format_scoreboard(game: dict) -> str:
    players = game["players"]
    lines = ["🏆 *Scoreboard*"]
    sorted_players = sorted(players.items(), key=lambda x: x[1]["score"], reverse=True)
    for uid, data in sorted_players:
        lines.append(f"  {data['name']}: {data['score']} pts")
    return "\n".join(lines)


def resolve_round(game: dict) -> str:
    """Resolve all matchups and return result text."""
    players = list(game["players"].items())
    results = []
    
    # Everyone vs everyone
    for i in range(len(players)):
        for j in range(i + 1, len(players)):
            uid_a, data_a = players[i]
            uid_b, data_b = players[j]
            ca, cb = data_a["choice"], data_b["choice"]
            if ca is None or cb is None:
                continue
            outcome = get_winner(ca, cb)
            if outcome == "tie":
                results.append(f"🤝 {data_a['name']} *{ca}* vs {data_b['name']} *{cb}* → Tie!")
            elif outcome == "a":
                game["players"][uid_a]["score"] += 1
                results.append(f"✅ {data_a['name']} *{ca}* beats {data_b['name']} *{cb}*!")
            else:
                game["players"][uid_b]["score"] += 1
                results.append(f"✅ {data_b['name']} *{cb}* beats {data_a['name']} *{ca}*!")
    
    return "\n".join(results) if results else "No valid matchups this round."


# ─── Command Handlers ──────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎮 *The Hardest RPS Ever Bot*\n\n"
        "Commands:\n"
        "• /newgame — Start a new game in this group\n"
        "• /join — Join the current game\n"
        "• /startround — Begin the next round (host only)\n"
        "• /score — Show scoreboard\n"
        "• /endgame — End the game and show final scores\n"
        "• /rules — How to play\n\n"
        "Works best in *group chats*! 👥",
        parse_mode="Markdown"
    )


async def rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    elements_list = "\n".join(f"  {e}" for e in ELEMENTS)
    await update.message.reply_text(
        "📖 *The Hardest RPS Ever — Rules*\n\n"
        f"*15 Elements:*\n{elements_list}\n\n"
        "*How to play:*\n"
        "1. Someone starts a game with /newgame\n"
        "2. Everyone joins with /join\n"
        "3. Host starts a round with /startround\n"
        "4. Each player gets a *private DM* to pick their element\n"
        "5. After everyone picks (or time runs out), results are revealed!\n"
        "6. Each win = 1 point. Play as many rounds as you like!\n\n"
        "*Each element beats 5 others!* Use /newgame to begin.",
        parse_mode="Markdown"
    )


async def newgame(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user = update.effective_user
    
    if chat_id in games and games[chat_id].get("active"):
        await update.message.reply_text(
            "⚠️ A game is already running! Use /endgame first or wait for it to finish."
        )
        return
    
    games[chat_id] = {
        "players": {
            user.id: {"name": user.first_name, "choice": None, "score": 0}
        },
        "round": 0,
        "active": True,
        "host": user.id,
        "waiting_picks": False,
    }
    
    await update.message.reply_text(
        f"🎮 *New Game Started!*\n\n"
        f"Host: {user.first_name}\n\n"
        f"Players, type /join to enter!\n"
        f"When ready, host uses /startround to begin.\n\n"
        f"💡 Make sure you've started a DM with me first — I need to send you private messages!",
        parse_mode="Markdown"
    )


async def join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user = update.effective_user
    
    if chat_id not in games or not games[chat_id].get("active"):
        await update.message.reply_text("No active game! Use /newgame to start one.")
        return
    
    game = games[chat_id]
    
    if game.get("waiting_picks"):
        await update.message.reply_text("⏳ A round is in progress! Join next round.")
        return
    
    if user.id in game["players"]:
        await update.message.reply_text(f"You're already in, {user.first_name}! 👍")
        return
    
    game["players"][user.id] = {"name": user.first_name, "choice": None, "score": 0}
    
    player_count = len(game["players"])
    await update.message.reply_text(
        f"✅ *{user.first_name}* joined the game! ({player_count} player{'s' if player_count != 1 else ''})\n\n"
        f"Waiting for more players... Host: /startround when ready!",
        parse_mode="Markdown"
    )


async def startround(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user = update.effective_user
    
    if chat_id not in games or not games[chat_id].get("active"):
        await update.message.reply_text("No active game! Use /newgame to start one.")
        return
    
    game = games[chat_id]
    
    if user.id != game["host"]:
        await update.message.reply_text("Only the host can start rounds!")
        return
    
    if len(game["players"]) < 2:
        await update.message.reply_text("Need at least 2 players! Others should /join first.")
        return
    
    if game.get("waiting_picks"):
        await update.message.reply_text("⏳ Round already in progress!")
        return
    
    # Reset choices
    for uid in game["players"]:
        game["players"][uid]["choice"] = None
    
    game["round"] += 1
    game["waiting_picks"] = True
    
    await update.message.reply_text(
        f"⚔️ *Round {game['round']} — PICK YOUR ELEMENT!*\n\n"
        f"Check your DMs — I'm sending everyone a private message to pick!\n"
        f"(If you don't get a DM, start a chat with me first: @{context.bot.username})",
        parse_mode="Markdown"
    )
    
    # Send DM to each player
    keyboard = build_element_keyboard()
    failed = []
    for uid, data in game["players"].items():
        try:
            await context.bot.send_message(
                chat_id=uid,
                text=f"🎮 *Round {game['round']}* — Pick your element!\n\n"
                     f"Choose wisely... your opponents are watching 👀\n\n"
                     f"*(Game in: {update.effective_chat.title or 'your group'})*",
                reply_markup=keyboard,
                parse_mode="Markdown"
            )
        except Exception as e:
            logger.warning(f"Couldn't DM {data['name']}: {e}")
            failed.append(data["name"])
    
    if failed:
        await update.message.reply_text(
            f"⚠️ Couldn't DM: {', '.join(failed)}\n"
            f"They need to start a conversation with @{context.bot.username} first!"
        )


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data
    user = query.from_user
    
    if not data.startswith("pick:"):
        return
    
    chosen = data[5:]
    
    # Find which game this user is in
    user_game_chat = None
    for chat_id, game in games.items():
        if user.id in game.get("players", {}) and game.get("waiting_picks"):
            user_game_chat = chat_id
            break
    
    if user_game_chat is None:
        await query.edit_message_text("⚠️ No active round found for you right now.")
        return
    
    game = games[user_game_chat]
    
    if game["players"][user.id]["choice"] is not None:
        await query.edit_message_text(
            f"You already chose *{game['players'][user.id]['choice']}* this round! ✅\n"
            f"Waiting for others...",
            parse_mode="Markdown"
        )
        return
    
    game["players"][user.id]["choice"] = chosen
    
    await query.edit_message_text(
        f"✅ Locked in: *{chosen}*\n\nWaiting for other players... 🕐",
        parse_mode="Markdown"
    )
    
    # Check if all players have picked
    all_picked = all(p["choice"] is not None for p in game["players"].values())
    
    if all_picked:
        await reveal_round(context, user_game_chat, game)


async def reveal_round(context: ContextTypes.DEFAULT_TYPE, chat_id: int, game: dict):
    """Reveal round results to the group chat."""
    game["waiting_picks"] = False
    
    # Build choices display
    choices_text = []
    for uid, data in game["players"].items():
        choice = data["choice"] or "❓ No pick"
        choices_text.append(f"  {data['name']}: {choice}")
    
    result_text = resolve_round(game)
    scoreboard = format_scoreboard(game)
    
    msg = (
        f"🎲 *Round {game['round']} Results!*\n\n"
        f"*Picks:*\n" + "\n".join(choices_text) + "\n\n"
        f"*Matchups:*\n{result_text}\n\n"
        f"{scoreboard}\n\n"
        f"Host: use /startround for next round or /endgame to finish!"
    )
    
    await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode="Markdown")


async def force_reveal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Host can force reveal even if not everyone picked."""
    chat_id = update.effective_chat.id
    user = update.effective_user
    
    if chat_id not in games or not games[chat_id].get("active"):
        await update.message.reply_text("No active game!")
        return
    
    game = games[chat_id]
    
    if user.id != game["host"]:
        await update.message.reply_text("Only the host can force reveal!")
        return
    
    if not game.get("waiting_picks"):
        await update.message.reply_text("No round in progress!")
        return
    
    # Mark non-pickers
    for uid, data in game["players"].items():
        if data["choice"] is None:
            data["choice"] = "⏭️ Skipped"
    
    await reveal_round(context, chat_id, game)


async def score(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    
    if chat_id not in games or not games[chat_id].get("active"):
        await update.message.reply_text("No active game!")
        return
    
    game = games[chat_id]
    scoreboard = format_scoreboard(game)
    await update.message.reply_text(
        f"📊 *Round {game['round']}*\n\n{scoreboard}",
        parse_mode="Markdown"
    )


async def endgame(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user = update.effective_user
    
    if chat_id not in games or not games[chat_id].get("active"):
        await update.message.reply_text("No active game!")
        return
    
    game = games[chat_id]
    
    if user.id != game["host"]:
        await update.message.reply_text("Only the host can end the game!")
        return
    
    # Find winner(s)
    max_score = max(p["score"] for p in game["players"].values())
    winners = [p["name"] for p in game["players"].values() if p["score"] == max_score]
    
    scoreboard = format_scoreboard(game)
    
    if len(winners) == 1:
        win_text = f"🏆 *Winner: {winners[0]}* with {max_score} points!"
    else:
        win_text = f"🤝 *It's a tie!* {', '.join(winners)} all have {max_score} points!"
    
    await update.message.reply_text(
        f"🎮 *Game Over after {game['round']} rounds!*\n\n"
        f"{scoreboard}\n\n"
        f"{win_text}\n\n"
        f"Thanks for playing! Use /newgame to play again! 🎉",
        parse_mode="Markdown"
    )
    
    del games[chat_id]


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    import sys
    if len(sys.argv) < 2:
        print("Usage: python bot.py YOUR_BOT_TOKEN")
        sys.exit(1)
    
    token = sys.argv[1]
    
    app = Application.builder().token(token).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", start))
    app.add_handler(CommandHandler("rules", rules))
    app.add_handler(CommandHandler("newgame", newgame))
    app.add_handler(CommandHandler("join", join))
    app.add_handler(CommandHandler("startround", startround))
    app.add_handler(CommandHandler("reveal", force_reveal))
    app.add_handler(CommandHandler("score", score))
    app.add_handler(CommandHandler("endgame", endgame))
    app.add_handler(CallbackQueryHandler(button_callback))
    
    print("🎮 Bot is running! Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()

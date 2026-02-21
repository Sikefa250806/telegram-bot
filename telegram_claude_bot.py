"""
Bot Telegram connecté à Claude (Anthropic)
Adapté pour déploiement sur Render.com
"""

import logging
import os
import threading
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
import anthropic

# ============================================================
# CONFIGURATION via variables d'environnement (Render)
# ============================================================
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
MODEL = "claude-haiku-4-5-20251001"
MAX_TOKENS = 1024

SYSTEM_PROMPT = """Tu es un assistant personnel utile et bienveillant.
Tu réponds toujours en français sauf si on te parle dans une autre langue.
Tu es concis, clair et amical."""

# ============================================================
# Serveur Flask (keep-alive pour Render free tier)
# ============================================================
flask_app = Flask(__name__)

@flask_app.route("/")
def home():
    return "Bot en ligne ✅"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    flask_app.run(host="0.0.0.0", port=port)

# ============================================================
# Initialisation
# ============================================================
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

claude = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
conversations = {}
MAX_HISTORY = 10


# ============================================================
# Fonctions du bot
# ============================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_name = update.effective_user.first_name
    await update.message.reply_text(
        f"👋 Bonjour {user_name} ! Je suis ton assistant personnel propulsé par Claude.\n\n"
        "Tu peux me poser n'importe quelle question directement ici.\n\n"
        "Commandes disponibles :\n"
        "• /start - Afficher ce message\n"
        "• /reset - Effacer l'historique de conversation\n"
        "• /aide - Afficher l'aide"
    )

async def aide(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 *Comment utiliser ce bot ?*\n\n"
        "Envoie-moi simplement un message et je te répondrai !\n\n"
        "Je me souviens du contexte de notre conversation.\n\n"
        "Pour recommencer une nouvelle conversation, utilise /reset.",
        parse_mode="Markdown"
    )

async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in conversations:
        del conversations[user_id]
    await update.message.reply_text("🔄 Historique effacé ! On repart de zéro.")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_message = update.message.text

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    if user_id not in conversations:
        conversations[user_id] = []

    conversations[user_id].append({"role": "user", "content": user_message})

    if len(conversations[user_id]) > MAX_HISTORY:
        conversations[user_id] = conversations[user_id][-MAX_HISTORY:]

    try:
        response = claude.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=conversations[user_id]
        )
        reply = response.content[0].text
        conversations[user_id].append({"role": "assistant", "content": reply})
        await update.message.reply_text(reply)

    except anthropic.AuthenticationError:
        await update.message.reply_text("❌ Erreur d'authentification. Vérifie ta clé API.")
    except Exception as e:
        logger.error(f"Erreur : {e}")
        await update.message.reply_text("😕 Désolé, une erreur s'est produite. Réessaie dans un moment.")


# ============================================================
# Lancement
# ============================================================
def main():
    # Lancer Flask en arrière-plan (keep-alive)
    t = threading.Thread(target=run_flask)
    t.daemon = True
    t.start()

    # Lancer le bot Telegram
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("aide", aide))
    app.add_handler(CommandHandler("reset", reset))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("✅ Bot démarré !")
    app.run_polling()

if __name__ == "__main__":
    main()

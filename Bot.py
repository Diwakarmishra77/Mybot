import os
import re
import requests
from flask import Flask
from threading import Thread
from telegram import Update
from telegram.ext import Application, MessageHandler, filters, ContextTypes

app_web = Flask(__name__)
@app_web.route('/')
def home():
    return "Bot is running"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app_web.run(host="0.0.0.0", port=port)

async def search_album(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.message.text.strip()
    album = None
    tracks_data = None

    if "music.apple.com" in query:
        match = re.search(r'/(\d{6,})', query)
        if match:
            album_id = match.group(1)
            lookup_url = f"https://itunes.apple.com/lookup?id={album_id}&entity=song&country=IN"
            tracks_data = requests.get(lookup_url).json()
            if tracks_data['resultCount'] > 0:
                album = tracks_data['results'][0]

    if album is None:
        search_url = f"https://itunes.apple.com/search?term={query}&entity=album&limit=1&country=IN"
        data = requests.get(search_url).json()
        if data['resultCount'] == 0:
            await update.message.reply_text("Album nahi mila")
            return
        album = data['results'][0]
        album_id = album['collectionId']
        lookup_url = f"https://itunes.apple.com/lookup?id={album_id}&entity=song&country=IN"
        tracks_data = requests.get(lookup_url).json()

    cover = album['artworkUrl100'].replace('100x100', '600x600')

    artists = []
    for item in tracks_data['results'][1:]:
        if item['artistName'] not in artists:
            artists.append(item['artistName'])
    if not artists:
        artists = [album['artistName']]

    artist_text = ", ".join(artists)
    artist_hashtags = "\n".join("#" + ''.join(e for e in a if e.isalnum()) for a in artists)
    album_hashtag = ''.join(e for e in album['collectionName'] if e.isalnum())
    explicit = "Yes" if album.get('collectionExplicitness') == 'explicit' else "No"

    text = (
        f"💾 Album Title: {album['collectionName']}\n"
        f"🧑‍🎤 Artist: {artist_text}\n"
        f"📅 Release Date: {album['releaseDate'][:10]}\n"
        f"🅰️ Explicit Lyrics: {explicit}\n"
        f"🔢 Tracks Amount: {album['trackCount']}\n"
        f"🎭 Genres: {album['primaryGenreName']}\n"
        f"#{album_hashtag}\n"
        f"{artist_hashtags}\n"
        f"@losslessmusi2"
    )
    await update.message.reply_photo(photo=cover, caption=text)

if __name__ == "__main__":
    Thread(target=run_web).start()
    token = os.environ.get("BOT_TOKEN")
    app = Application.builder().token(token).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, search_album))
    app.run_polling()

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

def split_artists(raw):
    parts = re.split(r'\s*,\s*|\s+&\s+', raw)
    return [p.strip() for p in parts if p.strip()]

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

    cover = album['artworkUrl100'].replace('100x100', '3000x3000')

    artists = []
    for name in split_artists(album['artistName']):
        if name not in artists:
            artists.append(name)

    total_ms = 0
    for item in tracks_data['results'][1:]:
        total_ms += item.get('trackTimeMillis', 0)
        for name in split_artists(item['artistName']):
            if name not in artists:
                artists.append(name)

    artist_text = ", ".join(artists)
    artist_hashtags = " ".join("#" + ''.join(e for e in a if e.isalnum()) for a in artists)

    clean_name = re.sub(r'\s*-\s*(EP|Single)$', '', album['collectionName'], flags=re.I)
    album_hashtag = ''.join(e for e in clean_name if e.isalnum())
    explicit = "Yes" if album.get('collectionExplicitness') == 'explicit' else "No"

    total_seconds = total_ms // 1000
    duration = f"{total_seconds // 60}:{total_seconds % 60:02d}"

    label = ""
    copyright_text = album.get('copyright', '')
    m = re.search(r'\d{4}\s+(.+)', copyright_text)
    if m:
        label = m.group(1).strip()

    lines = [
        f"💾 Album Title: {album['collectionName']}",
        f"🧑‍🎤 Artist: {artist_text}",
        f"📅 Release Date: {album['releaseDate'][:10]}",
        f"🅰️ Explicit Lyrics: {explicit}",
        f"🔢 Tracks Amount: {album['trackCount']}",
        f"🎭 Genres: {album['primaryGenreName']}",
    ]
    if label:
        lines.append(f"🏷️ Label: {label}")
    lines.append(f"⏱️ Total Duration: {duration}")
    lines.append(f"#{album_hashtag}")
    lines.append(artist_hashtags)
    lines.append("@losslessmusi2")

    text = "\n".join(lines)
    await update.message.reply_document(document=cover, caption=text)

if __name__ == "__main__":
    Thread(target=run_web).start()
    token = os.environ.get("BOT_TOKEN")
    app = Application.builder().token(token).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, search_album))
    app.run_polling()

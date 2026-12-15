import os
import re
import requests
import asyncio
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
    if not raw:
        return []
    raw = raw.replace("feat.", ",").replace("ft.", ",").replace("Feat.", ",")
    raw = raw.replace("(", "").replace(")", "")
    parts = re.split(r',|&| x | and ', raw)
    clean = []
    for p in parts:
        p = p.strip()
        if p and p.lower() not in [c.lower() for c in clean]:
            clean.append(p)
    return clean

def get_clean_name(name):
    name = name.replace(" - EP", "").replace(" - Single", "")
    return name.strip()

async def search_album(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.message.text.strip()

    # 1. ARTIST LINK - POORI DISCOGRAPHY
    if "music.apple.com" in query and "/artist/" in query:
        match = re.search(r'/([0-9]+)', query)
        if not match:
            await update.message.reply_text("Artist link sahi nahi hai")
            return

        artist_id = match.group(1)
        url = "https://itunes.apple.com/lookup?id=" + artist_id + "&entity=album&limit=200&country=IN"
        data = requests.get(url).json()

        if data['resultCount'] == 0:
            await update.message.reply_text("Artist nahi mila")
            return

        artist_name = data['results'][0]['artistName']
        all_items = []
        for r in data['results'][1:]:
            if r.get('wrapperType') == 'collection':
                all_items.append(r)

        seen = set()
        unique_items = []
        for item in all_items:
            key = item['collectionName'].lower() + item['releaseDate'][:10]
            if key not in seen:
                seen.add(key)
                unique_items.append(item)

        unique_items.sort(key=lambda x: x['releaseDate'], reverse=True)

        await update.message.reply_text("Discography bhej raha hu... Total: " + str(len(unique_items)))

        for album in unique_items:
            cover = album['artworkUrl100'].replace('100x100', '3000x3000')
            clean_name = get_clean_name(album['collectionName'])
            album_hashtag = ''.join(e for e in clean_name if e.isalnum())
            artist_hashtag = "#" + ''.join(e for e in artist_name if e.isalnum())

            ctype = "Album"
            if album['trackCount'] == 1:
                ctype = "Single"
            if " - EP" in album['collectionName']:
                ctype = "EP"

            text = ""
            text += "Album: " + album['collectionName'] + "\n"
            text += "Artist: " + artist_name + "\n"
            text += "Type: " + ctype + "\n"
            text += "Release Date: " + album['releaseDate'][:10] + "\n"
            text += "Tracks: " + str(album['trackCount']) + "\n"
            text += "Genre: " + album['primaryGenreName'] + "\n"
            text += "#" + album_hashtag + "\n"
            text += artist_hashtag + "\n"
            text += "@losslessmusi2"

            await update.message.reply_document(document=cover, caption=text)
            await asyncio.sleep(1)
        return

    # 2. ALBUM LINK YA NAAM
    album = None
    tracks_data = None

    if "music.apple.com" in query:
        match = re.search(r'/([0-9]+)', query)
        if match:
            album_id = match.group(1)
            lookup_url = "https://itunes.apple.com/lookup?id=" + album_id + "&entity=song&country=IN"
            tracks_data = requests.get(lookup_url).json()
            if tracks_data['resultCount'] > 0:
                album = tracks_data['results'][0]

    if album is None:
        search_url = "https://itunes.apple.com/search?term=" + query + "&entity=album&limit=1&country=IN"
        data = requests.get(search_url).json()
        if data['resultCount'] == 0:
            await update.message.reply_text("Album nahi mila")
            return
        album = data['results'][0]
        album_id = album['collectionId']
        lookup_url = "https://itunes.apple.com/lookup?id=" + str(album_id) + "&entity=song&country=IN"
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
    artist_hashtags = ""
    for a in artists:
        h = ''.join(e for e in a if e.isalnum())
        artist_hashtags += "#" + h + " "

    clean_name = get_clean_name(album['collectionName'])
    album_hashtag = ''.join(e for e in clean_name if e.isalnum())

    if album.get('collectionExplicitness') == 'explicit':
        explicit = "Yes"
    else:
        explicit = "No"

    total_seconds = total_ms // 1000
    duration = str(total_seconds // 60) + ":" + str(total_seconds % 60).zfill(2)

    label = ""
    copyright_text = album.get('copyright', '')
    m = re.search(r'([0-9]+) (.+)', copyright_text)
    if m:
        label = m.group(2).strip()

    lines = []
    lines.append("Album Title: " + album['collectionName'])
    lines.append("Artist: " + artist_text)
    lines.append("Release Date: " + album['releaseDate'][:10])
    lines.append("Explicit Lyrics: " + explicit)
    lines.append("Tracks Amount: " + str(album['trackCount']))
    lines.append("Genres: " + album['primaryGenreName'])
    if label:
        lines.append("Label: " + label)
    lines.append("Total Duration: " + duration)
    lines.append("#" + album_hashtag)
    lines.append(artist_hashtags.strip())
    lines.append("@losslessmusi2")

    text = "\n".join(lines)
    await update.message.reply_document(document=cover, caption=text)

if __name__ == "__main__":
    Thread(target=run_web).start()
    token = os.environ.get("BOT_TOKEN")
    app = Application.builder().token(token).build()
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, search_album))
    app.run_polling()

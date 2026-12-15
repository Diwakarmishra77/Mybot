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
    raw = re.sub(r'\s*\(?(feat\.?|ft\.?|featuring)\s+', ' , ', raw, flags=re.I)
    raw = re.sub(r'\s+\)', '', raw)
    parts = re.split(r'\s*,\s*|\s+&\s+|\s+x\s+|\s+and\s+', raw, flags=re.I)
    clean = []
    for p in parts:
        p = p.strip().strip('()')
        if p and p.lower() not in [c.lower() for c in clean]:
            clean.append(p)
    return clean

async def search_album(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.message.text.strip()

    # ============ 1. ARTIST LINK = POORI DISCOGRAPHY ============
    if "music.apple.com" in query and "/artist/" in query:
        match = re.search(r'/(\d{6,})', query)
        if not match:
            await update.message.reply_text("Artist link sahi nahi hai")
            return
        
        artist_id = match.group(1)
        url = f"https://itunes.apple.com/lookup?id={artist_id}&entity=album&limit=200&country=IN"
        data = requests.get(url).json()

        if data['resultCount'] == 0:
            await update.message.reply_text("Artist nahi mila")
            return

        artist_info = data['results'][0]
        artist_name = artist_info['artistName']
        
        all_items = [r for r in data['results'][1:] if r.get('wrapperType') == 'collection']
        
        # Duplicate hatana
        seen = set()
        unique_items = []
        for item in all_items:
            key = (item['collectionName'].lower(), item['releaseDate'][:10])
            if key not in seen:
                seen.add(key)
                unique_items.append(item)
        
        # Naye se purana sort
        unique_items.sort(key=lambda x: x['releaseDate'], reverse=True)

        await update.message.reply_text(f"🎤 {artist_name} ki poori Discography bhej raha hu...\nTotal: {len(unique_items)} items")

        for album in unique_items:
            cover = album['artworkUrl100'].replace('100x100', '3000x3000')
            clean_name = re.sub(r'\s*-\s*(EP|Single)$', '', album['collectionName'], flags=re.I)
            album_hashtag = ''.join(e for e in clean_name if e.isalnum())
            artist_hashtag = "#" + ''.join(e for e in artist_name if e.isalnum())

            ctype = album.get('collectionType', 'Album')
            if album['trackCount'] == 1:
                ctype = "Single"
            elif ' - EP' in album['collectionName']:
                ctype = "EP"
            
            text = (
                f"💾 {ctype}: {album['collectionName']}\n"
                f"🧑‍🎤 Artist: {artist_name}\n"
                f"📅 Release Date: {album['releaseDate'][:10]}\n"
                f"🔢 Tracks Amount: {album['trackCount']}\n"
                f"🎭 Genres: {album['primaryGenreName']}\n"
                f"#{album_hashtag}\n"
                f"{artist_hashtag}\n"
                f"@losslessmusi2"
            )
            await update.message.reply_document(document=cover, caption=text)
            await asyncio.sleep(1)
        return

    # ============ 2. ALBUM / SINGLE LINK YA NAAM ============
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
    artist_hashtags = " ".join("#" + ''.join(e for e in a if e.isalnum()) for a in artists if a)

    clean_name = re.sub(r'\s*-\s*(EP|Single)$', '', album['collection

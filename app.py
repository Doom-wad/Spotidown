import streamlit as st
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials
import yt_dlp
import os
import shutil
import zipfile
from mutagen.easyid3 import EasyID3
from mutagen.id3 import APIC, ID3
import requests

# ─── Configurações (use st.secrets no deploy) ───────────────────────────────
CLIENT_ID = st.secrets["SPOTIFY_CLIENT_ID"]     # ou os.getenv
CLIENT_SECRET = st.secrets["SPOTIFY_CLIENT_SECRET"]
DOWNLOAD_DIR = "downloads"

os.makedirs(DOWNLOAD_DIR, exist_ok=True)

sp = spotipy.Spotify(auth_manager=SpotifyClientCredentials(
    client_id=CLIENT_ID, client_secret=CLIENT_SECRET
))

def buscar_no_youtube(query):
    ydl_opts = {'quiet': True, 'extract_flat': True, 'noplaylist': True}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            r = ydl.extract_info(f"ytsearch:{query}", download=False)
            if r['entries']: return r['entries'][0]['url']
        except:
            pass
    return None

def baixar_musica(yt_url, track, progress_bar):
    artista = track['artists'][0]['name']
    titulo = track['name']
    album = track['album']['name']
    ano = track['album']['release_date'][:4]
    capa_url = track.get('album', {}).get('images', [{}])[0].get('url')

    filename = f"{DOWNLOAD_DIR}/{artista} - {titulo}.mp3"

    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '192'}],
        'outtmpl': filename.replace('.mp3', ''),
        'quiet': True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([yt_url])

    # Tags
    try:
        audio = EasyID3(filename)
        audio['title'] = titulo
        audio['artist'] = artista
        audio['album'] = album
        audio['date'] = ano
        audio.save()

        if capa_url:
            img_data = requests.get(capa_url).content
            audiofile = ID3(filename)
            audiofile['APIC'] = APIC(encoding=3, mime='image/jpeg', type=3, desc='Cover', data=img_data)
            audiofile.save()
    except:
        pass

    progress_bar.progress(1.0)

# ─── Interface Streamlit ──────────────────────────────────────────────────────
st.title("Meu Downloader Spotify → MP3")
st.write("Cole o link da música/álbum/playlist. Uso pessoal apenas!")

url = st.text_input("Link do Spotify:", placeholder="https://open.spotify.com/playlist/...")
qualidade = st.selectbox("Qualidade aproximada", ["192 kbps (padrão)", "320 kbps (se disponível)"])

if st.button("Iniciar Download") and url:
    if "track" in url:
        tracks = [sp.track(url)]
    elif "album" in url:
        tracks = sp.album_tracks(url)['items']
    elif "playlist" in url:
        results = sp.playlist_tracks(url)
        tracks = [item['track'] for item in results['items']]
        while results['next']:
            results = sp.next(results)
            tracks.extend([item['track'] for item in results['items']])
    else:
        st.error("Link inválido.")
        st.stop()

    st.success(f"Encontradas {len(tracks)} faixas. Iniciando...")

    progress_total = st.progress(0)
    status = st.empty()

    zip_path = "musicas.zip"
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for i, track in enumerate(tracks):
            query = f"{track['artists'][0]['name']} {track['name']} official audio"
            yt_url = buscar_no_youtube(query)

            if yt_url:
                status.text(f"Baixando {i+1}/{len(tracks)}: {track['name']}")
                prog_bar = st.progress(0)
                baixar_musica(yt_url, track, prog_bar)
                zipf.write(f"{DOWNLOAD_DIR}/{track['artists'][0]['name']} - {track['name']}.mp3")
                prog_bar.empty()
            else:
                status.text(f"Não encontrado: {track['name']}")

            progress_total.progress((i + 1) / len(tracks))

    status.success("Download concluído!")
    with open(zip_path, "rb") as f:
        st.download_button("Baixar ZIP com todas as músicas", f, file_name="musicas_spotify.zip")

    # Limpeza (opcional)
    shutil.rmtree(DOWNLOAD_DIR)
    os.remove(zip_path)
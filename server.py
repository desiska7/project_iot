"""
=====================================================
SMART BLIND CANE — Railway Server
ESP32 HTTP POST  →  gTTS  →  Telegram Voice Note

2 Sensor HC-SR04:
  - DEPAN : deteksi rintangan/halangan  → BAHAYA / WASPADA
  - BAWAH : deteksi lubang              → LUBANG
=====================================================
Deploy ke Railway:
  1. Upload file ini + requirements.txt + Procfile
  2. Set environment variables di Railway dashboard:
     BOT_TOKEN = token bot telegram kamu
     CHAT_ID   = chat id kamu
=====================================================
"""

import os
import io
import asyncio
from flask import Flask, request, jsonify
from gtts import gTTS
from telegram import Bot

app = Flask(__name__)

# =====================================================
# KONFIGURASI — diambil dari environment variable Railway
# =====================================================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8931629816:AAHyti1mw0bgmZWtHN3vBdve50vK6HM5JvQ")
CHAT_ID   = os.environ.get("CHAT_ID",   "5687430531")

# =====================================================
# PESAN SUARA PER STATUS
# Key format: "STATUS_SUMBER" → cek spesifik per sensor dulu,
# fallback ke "STATUS" saja kalau sumber tidak cocok.
# =====================================================
PESAN = {
    # Sensor DEPAN
    "BAHAYA_DEPAN" : "Bahaya! Ada rintangan sangat dekat di depan. Segera berhenti!",
    "WASPADA_DEPAN": "Peringatan. Ada rintangan di depan. Hati-hati.",

    # Sensor BAWAH
    "LUBANG_BAWAH" : "Peringatan! Terdeteksi lubang atau jalan tidak rata di bawah. Hati-hati melangkah.",

    # Fallback (jika sumber tidak dikirim / tidak dikenal)
    "BAHAYA"       : "Bahaya! Ada rintangan sangat dekat. Segera berhenti!",
    "WASPADA"      : "Peringatan. Ada rintangan di depan. Hati-hati.",
    "LUBANG"       : "Peringatan! Terdeteksi lubang atau jalan tidak rata. Hati-hati melangkah.",
}

# =====================================================
# GENERATE AUDIO DENGAN gTTS
# =====================================================
def buat_audio(teks: str) -> io.BytesIO:
    tts = gTTS(text=teks, lang="id", slow=False)
    buf = io.BytesIO()
    tts.write_to_fp(buf)
    buf.name = "warning.ogg"
    buf.seek(0)
    return buf

# =====================================================
# KIRIM VOICE NOTE KE TELEGRAM
# =====================================================
async def kirim_voice(pesan: str):
    bot   = Bot(token=BOT_TOKEN)
    audio = await asyncio.to_thread(buat_audio, pesan)
    await bot.send_voice(chat_id=CHAT_ID, voice=audio)

# =====================================================
# ENDPOINT — dipanggil oleh ESP32
# POST /alert
# Body JSON: {"status": "BAHAYA", "sumber": "DEPAN", "jarak": 25}
#            {"status": "WASPADA", "sumber": "DEPAN", "jarak": 60}
#            {"status": "LUBANG",  "sumber": "BAWAH", "jarak": 45}
# =====================================================
@app.route("/alert", methods=["POST"])
def alert():
    data   = request.get_json(force=True, silent=True) or {}
    status = data.get("status", "").upper().strip()
    sumber = data.get("sumber", "").upper().strip()
    jarak  = data.get("jarak", "?")

    print(f"[ESP32] Status={status}  Sumber={sumber}  Jarak={jarak} cm")

    # Cari pesan: coba kunci spesifik dulu, lalu fallback ke status saja
    kunci_spesifik = f"{status}_{sumber}"
    if kunci_spesifik in PESAN:
        pesan = PESAN[kunci_spesifik]
    elif status in PESAN:
        pesan = PESAN[status]
    else:
        print(f"[Server] Status '{status}' / sumber '{sumber}' tidak dikenal atau AMAN.")
        return jsonify({"ok": False, "msg": "Status tidak dikenal atau AMAN"}), 200

    try:
        asyncio.run(kirim_voice(pesan))
        print(f"[Telegram] ✅ Voice note terkirim: {pesan}")
        return jsonify({"ok": True, "msg": "Voice note terkirim", "sumber": sumber}), 200
    except Exception as e:
        print(f"[Telegram] ❌ Error: {e}")
        return jsonify({"ok": False, "msg": str(e)}), 500

# =====================================================
# HEALTH CHECK — untuk Railway
# =====================================================
@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "Smart Blind Cane server aktif ✅ (2 sensor: DEPAN + BAWAH)"}), 200

# =====================================================
# ENTRY POINT
# =====================================================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

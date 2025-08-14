from flask import Flask, render_template, request, jsonify
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
import google.generativeai as genai
import requests
import json
import mysql.connector

# === Konfigurasi API Gemini ===
API_KEY = "AIzaSyDeVuN_YX1J3EdiV2dvjbCOLoPYyn7M95Y"  # ***Saran: pindahkan ke env var, jangan commit ke repo***
genai.configure(api_key=API_KEY)
try:
    gemini_model = genai.GenerativeModel("gemini-1.5-flash")
except Exception:
    gemini_model = None  # Jika SDK tidak tersedia atau inisialisasi gagal, tetap jalankan server

app = Flask(__name__)
chat_history_ids = None

# === Koneksi ke MySQL ===
try:
    db = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="chatbot_db"
    )
    cursor = db.cursor()
except Exception as e:
    print("Gagal koneksi DB:", e)
    db = None
    cursor = None

# === Load DialoGPT ===
# Pastikan model sudah di-download / tersedia; proses ini butuh memory & internet saat pertama kali.
tokenizer = AutoTokenizer.from_pretrained("microsoft/DialoGPT-medium")
model = AutoModelForCausalLM.from_pretrained("microsoft/DialoGPT-medium")

# === Simpan ke DB ===
def save_to_db(user_message, response, mode):
    if cursor is None:
        print("DB belum terkoneksi — melewatkan penyimpanan.")
        return
    try:
        cursor.execute(
            "INSERT INTO chatbot_log (user_message, response, mode) VALUES (%s, %s, %s)",
            (user_message, response, mode)
        )
        db.commit()
    except Exception as e:
        print("Gagal menyimpan ke database:", e)

# === Cek dari database ===
def check_bpti_info_from_db(message):
    if cursor is None:
        return None
    try:
        words = [w for w in message.lower().split() if w.strip()]
        if not words:
            return None
        # Buat kondisi: (keyword LIKE %w% OR category LIKE %w%) OR ...
        conditions = " OR ".join(["(keyword LIKE %s OR category LIKE %s)"] * len(words))
        values = []
        for w in words:
            val = f"%{w}%"
            values.extend([val, val])
        query = f"SELECT response FROM bpti_info WHERE {conditions} LIMIT 1"
        cursor.execute(query, values)
        result = cursor.fetchone()
        return result[0] if result else None
    except Exception as e:
        print("Gagal query ke bpti_info:", e)
        return None

# === Fallback manual ===
def check_bpti_uhamka(msg):
    msg = msg.lower()

    # ====== VISI & MISI ======
    if "visi" in msg and "misi" in msg:
        return (
            "Visi: Menjadi pusat layanan TI unggul dan inovatif.\n"
            "Misi:\n"
            "1) Menyediakan infrastruktur TI yang modern dan andal,\n"
            "2) Memberikan layanan akademik dan administrasi yang efektif,\n"
            "3) Menjamin keamanan dan pengembangan sistem informasi,\n"
            "4) Mengembangkan kompetensi SDM di bidang teknologi informasi,\n"
            "5) Mendukung transformasi digital di lingkungan UHAMKA."
        )

    # ====== STRUKTUR ORGANISASI ======
    if "struktur" in msg or "susunan" in msg:
        return (
            "📌 Struktur Organisasi BPTI UHAMKA\n\n"
            "Kepala: Endy Syaiful Alim, S.T., M.T\n"
            "Sekretaris: Tirta Anhari, S.T., M.Kom\n\n"
            "Kepala Bagian:\n"
            "- Nofiar Hadi, S.T., M.Kom — Aplikasi dan Database\n"
            "- Bahar Sobari, S.T., M.Kom — Website dan Multimedia\n"
            "- Nuroji, S.T., M.Kom — Jaringan dan Server\n"
            "- Rahmat Maulana, S.Kom — Kesekretariatan\n\n"
            "Staff Tetap:\n"
            "- M. Fathan Aulia, S.T — Aplikasi dan Development\n"
            "- Fadli Hardiyanto, S.T — Data dan Development\n"
            "- M. Rizal Pangestu, S.T — Website Development\n"
            "- Dwi Febriyadi, S.T — Layanan dan Manajemen Server\n"
            "- Yustika Ramadhani, S.T — Layanan, Kesekretariatan dan Keamanan Jaringan\n"
            "- Dheka Abdya Pratama, S.T — Kesekretariatan, Konten dan Streaming\n\n"
            "Staff Magang:\n"
            "- Israna Ahmad — Aplikasi dan Development\n"
            "- Arielio Bayu Aji — Aplikasi dan Development\n"
            "- M. Gabriel Somoal, S.T — Aplikasi dan Development\n"
            "- Sabrina Qodri Nova, S.T — Website Development\n"
            "- Siti Najma Irananda — Web Admin, Data dan Broadcasting\n"
            "- Oktavari Budi Arief — Monitoring dan Mitigasi Networking\n"
            "- Salsa Anisa — Web Admin, Data dan Kesekretariatan"
        )

    # ====== MAHASISWA MAGANG BPTI BATCH 1 ======
    if "magang" in msg and ("batch 1" in msg or "batch satu" in msg):
        return (
            "👨‍🎓 Mahasiswa Magang BPTI Batch 1:\n"
            "A. Reno Dwi Pranowo — Artificial Intelligence\n"
            "B. Amarta Saputra Nepa — Networking\n"
            "C. Bimo Prasetyo Wibowo — UI & UX\n"
            "D. Nasab Mughyfah Fadri — Networking"
        )

    # ====== PERDIVISI ======
    if "siapa" in msg and ("aplikasi" in msg or "database" in msg):
        return (
            "🖥 Divisi Aplikasi & Database:\n"
            "- Kepala: Nofiar Hadi, S.T., M.Kom\n"
            "- Staff Tetap: M. Fathan Aulia, S.T; Fadli Hardiyanto, S.T.\n"
            "- Staff Magang: Israna Ahmad; Arielio Bayu Aji; M. Gabriel Somoal, S.T."
        )

    if "siapa" in msg and ("website" in msg or "multimedia" in msg):
        return (
            "🌐 Divisi Website & Multimedia:\n"
            "- Kepala: Bahar Sobari, S.T., M.Kom\n"
            "- Staff Tetap: M. Rizal Pangestu, S.T.\n"
            "- Staff Magang: Sabrina Qodri Nova, S.T; Siti Najma Irananda; Salsa Anisa."
        )

    if "siapa" in msg and ("jaringan" in msg or "server" in msg):
        return (
            "🔌 Divisi Jaringan & Server:\n"
            "- Kepala: Nuroji, S.T., M.Kom\n"
            "- Staff Tetap: Dwi Febriyadi, S.T; Yustika Ramadhani, S.T.\n"
            "- Staff Magang: Oktavari Budi Arief."
        )

    if "siapa" in msg and ("kesekretariatan" in msg or "sekretariat" in msg):
        return (
            "📋 Divisi Kesekretariatan:\n"
            "- Kepala: Rahmat Maulana, S.Kom\n"
            "- Staff Tetap: Dheka Abdya Pratama, S.T; Yustika Ramadhani, S.T.\n"
            "- Staff Magang: Salsa Anisa."
        )

    return None

    return None


    if "pkl" in msg or "magang" in msg:
        return (
            "📚 Program PKL/Magang di BPTI UHAMKA\n\n"
            "📌 Divisi & Pembimbing:\n"
            "- Artificial Intelligence → Muhammad Gabriel Somoal, S.T.\n"
            "- UI/UX → Dheka Abdya Pratama, S.T.\n"
            "- Networking/DevOps → Oktavari Budi Arief\n"
            "- Software Engineer → Sabrina Qodri Nova, S.T.\n"
            "- Multimedia & Broadcasting → Dheka Abdya Pratama, S.T.\n\n"
            "👥 Kuota: 15 orang/batch (gelombang)\n"
            "⏳ Durasi: Minimal 3 bulan\n\n"
            "📍 Lokasi:\n"
            "Gedung BPTI Center, FKIP UHAMKA\n"
            "Jl. Tanah Merdeka No.20, Rambutan, Ciracas, Jakarta Timur 13830\n\n"
            "📞 Kontak:\n"
            "PJ PKL → +62 821-2240-5360 (Muhammad Gabriel Somoal, S.T.)\n"
            "Legalitas & Surat → +62 877-8879-6954 (Dheka Abdya Pratama, S.T.)\n"
            "☎ Telepon kantor → +62 877-2626-9479\n"
            "✉ Email: bpti@uhamka.ac.id\n\n"
            "🌐 Info lebih lanjut:\n"
            "- Website: https://bpti.uhamka.ac.id/program-pkl/"
            "- Formulir pendaftaran dapat dilihat di menu PKL/Magang"
        )

    if "alamat" in msg and "bpti" in msg:
        return "📍 Jl. Tanah Merdeka No.20, RT.11/RW.2, Rambutan, Kec. Ciracas, Kota Jakarta Timur, Daerah Khusus Ibukota Jakarta 13830"

    if "email" in msg and "bpti" in msg:
        return "✉ Email resmi BPTI: bpti@uhamka.ac.id"

    return None

# === Gemini SDK ===
def ask_gemini_sdk(message):
    if gemini_model is None:
        return "Gemini SDK tidak tersedia atau gagal inisialisasi."
    try:
        # Note: SDK method might differ tergantung versi library; ini contoh panggilan.
        response = gemini_model.generate_content(message)
        return response.text.strip()
    except Exception as e:
        return f"Gagal dengan Gemini SDK: {e}"

# === Gemini REST ===
def ask_gemini_rest(message):
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
    headers = {
        "Content-Type": "application/json",
        "X-goog-api-key": API_KEY
    }
    payload = {
        "contents": [{"parts": [{"text": message}]}]
    }

    try:
        response = requests.post(url, headers=headers, data=json.dumps(payload))
        data = response.json()
        return data['candidates'][0]['content']['parts'][0]['text']
    except Exception as e:
        return f"Gagal dengan REST API: {e}"

# === ROUTES ===
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dialo', methods=['POST'])
def ask_dialo():
    global chat_history_ids
    user_message = request.form.get('message', '').strip()
    if not user_message:
        return jsonify({'reply': 'Silakan masukkan pesan.'})

    db_response = check_bpti_info_from_db(user_message)
    if db_response:
        save_to_db(user_message, db_response, "BPTI-DB")
        return jsonify({'reply': db_response})

    fallback = check_bpti_uhamka(user_message)
    if fallback:
        save_to_db(user_message, fallback, "Fallback-BPTI")
        return jsonify({'reply': fallback})

    # Tokenisasi input baru
    new_input_ids = tokenizer.encode(user_message + tokenizer.eos_token, return_tensors='pt')
    input_ids = torch.cat([chat_history_ids, new_input_ids], dim=-1) if chat_history_ids is not None else new_input_ids

    # Pastikan model.generate dipanggil dengan pengamanan
    try:
        chat_history_ids = model.generate(
            input_ids,
            max_length=1000,
            pad_token_id=tokenizer.eos_token_id,
            temperature=0.7,
            top_k=50,
            top_p=0.95,
            do_sample=True,
            num_return_sequences=1
        )
        output = tokenizer.decode(chat_history_ids[:, input_ids.shape[-1]:][0], skip_special_tokens=True)
    except Exception as e:
        output = f"Gagal menghasilkan respons DialoGPT: {e}"

    save_to_db(user_message, output, "DialoGPT")
    return jsonify({'reply': output})

@app.route('/gemini', methods=['POST'])
def ask_sdk():
    message = request.form.get('message', '').strip()
    if not message:
        return jsonify({'reply': 'Silakan masukkan pesan.'})

    db_response = check_bpti_info_from_db(message)
    if db_response:
        save_to_db(message, db_response, "BPTI-DB")
        return jsonify({'reply': db_response})

    fallback = check_bpti_uhamka(message)
    if fallback:
        save_to_db(message, fallback, "Fallback-BPTI")
        return jsonify({'reply': fallback})

    reply = ask_gemini_sdk(message)
    save_to_db(message, reply, "Gemini SDK")
    return jsonify({'reply': reply})

@app.route('/gemini_rest', methods=['POST'])
def ask_rest():
    message = request.form.get('message', '').strip()
    if not message:
        return jsonify({'reply': 'Silakan masukkan pesan.'})

    db_response = check_bpti_info_from_db(message)
    if db_response:
        save_to_db(message, db_response, "BPTI-DB")
        return jsonify({'reply': db_response})

    fallback = check_bpti_uhamka(message)
    if fallback:
        save_to_db(message, fallback, "Fallback-BPTI")
        return jsonify({'reply': fallback})

    reply = ask_gemini_rest(message)
    save_to_db(message, reply, "Gemini REST")
    return jsonify({'reply': reply})

# === Jalankan Aplikasi ===
if __name__ == '__main__':
    app.run(debug=True)

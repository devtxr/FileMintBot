import os
import asyncio
import uuid
from threading import Thread
from flask import Flask, request, send_file, jsonify
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, Message
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

# --- FLASK WEB SERVER & API ENDPOINTS ---
web_app = Flask(__name__)
UPLOAD_FOLDER = "api_temp"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

DOMAIN_URL = "https://filemintbot.onrender.com"

@web_app.route('/')
def home():
    return "FileMintBot API & Web Server is running successfully!"

# REST API Endpoint for PDF Conversion
@web_app.route('/api/convert', methods=['POST'])
def api_convert():
    if 'file' not in request.files:
        return jsonify({"status": "error", "message": "No file provided"}), 400
    
    file = request.files['file']
    mode = request.form.get("mode", "img2pdf") # Default conversion mode: PDF

    if file.filename == '':
        return jsonify({"status": "error", "message": "No selected file"}), 400

    if mode != "img2pdf":
        return jsonify({
            "status": "error", 
            "message": f"Mode '{mode}' is not supported via API. Currently, API only supports PDF conversion ('img2pdf'). Other modes are available directly in the Telegram Bot interface."
        }), 400

    unique_id = str(uuid.uuid4())[:8]
    input_filename = f"{unique_id}_{file.filename}"
    input_path = os.path.join(UPLOAD_FOLDER, input_filename)
    file.save(input_path)

    output_filename = f"converted_{unique_id}.pdf"
    output_path = os.path.join(UPLOAD_FOLDER, output_filename)

    try:
        with Image.open(input_path) as img:
            img = img.convert("RGB")
            img.save(output_path, "PDF", resolution=100.0)
        
        return send_file(output_path, as_attachment=True)

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        if os.path.exists(input_path):
            os.remove(input_path)

def run_web():
    port = int(os.getenv("PORT", 8080))
    web_app.run(host="0.0.0.0", port=port)

# Start web server in background thread to satisfy Render's port check
Thread(target=run_web, daemon=True).start()
# ---------------------------------------------

API_ID = int(os.getenv("API_ID", "123456"))
API_HASH = os.getenv("API_HASH", "your_api_hash")
BOT_TOKEN = os.getenv("BOT_TOKEN", "your_bot_token")

app = Client("FileMintBot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)

user_data = {}
user_files = {}

def get_main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📄 PDF", callback_data="menu_pdf"), InlineKeyboardButton("🖼 Image", callback_data="menu_image")],
        [InlineKeyboardButton("🎬 Video", callback_data="menu_video"), InlineKeyboardButton("🎵 Audio", callback_data="menu_audio")],
        [InlineKeyboardButton("📁 Document", callback_data="menu_doc")],
        [InlineKeyboardButton("🔌 API Integration", callback_data="menu_api")]
    ])

def txt_to_pdf(txt_path, pdf_path):
    c = canvas.Canvas(pdf_path, pagesize=letter)
    width, height = letter
    y = height - 40
    
    with open(txt_path, 'r', encoding='utf-8', errors='ignore') as file:
        lines = file.readlines()

    for line in lines:
        if y < 40:
            c.showPage()
            y = height - 40
        c.drawString(40, y, line.strip())
        y -= 15
    c.save()

@app.on_message(filters.command("start"))
async def start_cmd(client: Client, message: Message):
    text = (
        "👋 Welcome to Telegram Bot Converter!\n\n"
        "I can convert various types of files directly in Telegram:\n"
        "PDF, Image, Video, Audio, and Document.\n\n"
        "Choose a converter category or check API docs below 👇"
    )
    await message.reply_text(text, reply_markup=get_main_keyboard())

@app.on_callback_query()
async def cb_handler(client: Client, callback: CallbackQuery):
    data = callback.data
    user_id = callback.from_user.id

    await callback.answer()

    if data == "main_menu":
        await callback.message.edit_text("Choose a converter category below to get started 👇", reply_markup=get_main_keyboard())

    elif data == "menu_api":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Back", callback_data="main_menu")]
        ])
        
        api_text = (
            "🔌 **API Integration Documentation (PDF Only)**\n\n"
            "You can use our REST API to convert images to PDF programmatically!\n\n"
            f"📌 **Endpoint:** `{DOMAIN_URL}/api/convert`\n"
            "📌 **Method:** `POST`\n"
            "📌 **Content-Type:** `multipart/form-data`\n\n"
            "**Parameters:**\n"
            "• `file`: Your image file object (Required)\n"
            "• `mode`: `img2pdf` (Default)\n\n"
            "**Example Request (cURL):**\n"
            "```bash\n"
            f"curl -X POST {DOMAIN_URL}/api/convert \\\n"
            "  -F 'file=@photo.jpg' \\\n"
            "  -F 'mode=img2pdf' \\\n"
            "  --output result.pdf\n"
            "```\n"
            "**Python Example:**\n"
            "```python\n"
            "import requests\n"
            f"url = '{DOMAIN_URL}/api/convert'\n"
            "files = {'file': open('photo.jpg', 'rb')}\n"
            "res = requests.post(url, files=files, data={'mode': 'img2pdf'})\n"
            "open('output.pdf', 'wb').write(res.content)\n"
            "```"
        )
        await callback.message.edit_text(api_text, reply_markup=kb, disable_web_page_preview=True)

    elif data == "menu_pdf":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("Word → PDF", callback_data="conv_doc2pdf")],
            [InlineKeyboardButton("Image → PDF", callback_data="conv_img2pdf")],
            [InlineKeyboardButton("PDF → Image", callback_data="conv_pdf2img")],
            [InlineKeyboardButton("Merge PDF", callback_data="conv_pdfmerge")],
            [InlineKeyboardButton("Split PDF", callback_data="conv_pdfsplit")],
            [InlineKeyboardButton("Compress PDF", callback_data="conv_pdfcompress")],
            [InlineKeyboardButton("⬅️ Back", callback_data="main_menu")]
        ])
        await callback.message.edit_text("📄 **PDF**\n\nSelect conversion type:", reply_markup=kb)

    elif data == "menu_image":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("JPG → PNG", callback_data="conv_jpg2png"), InlineKeyboardButton("PNG → JPG", callback_data="conv_png2jpg")],
            [InlineKeyboardButton("PNG → WEBP", callback_data="conv_png2webp"), InlineKeyboardButton("WEBP → PNG", callback_data="conv_webp2png")],
            [InlineKeyboardButton("WEBP → JPG", callback_data="conv_webp2jpg"), InlineKeyboardButton("JPG → WEBP", callback_data="conv_jpg2webp")],
            [InlineKeyboardButton("Resize Image", callback_data="conv_imgresize")],
            [InlineKeyboardButton("Compress Image", callback_data="conv_imgcompress")],
            [InlineKeyboardButton("⬅️ Back", callback_data="main_menu")]
        ])
        await callback.message.edit_text("🖼 **Image**\n\nSelect conversion type:", reply_markup=kb)

    elif data == "menu_video":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("MP4 → AVI", callback_data="conv_mp42avi"), InlineKeyboardButton("AVI → MP4", callback_data="conv_avi2mp4")],
            [InlineKeyboardButton("MP4 → GIF", callback_data="conv_mp42gif")],
            [InlineKeyboardButton("Compress Video", callback_data="conv_vidcompress")],
            [InlineKeyboardButton("Extract Audio", callback_data="conv_video2audio")],
            [InlineKeyboardButton("⬅️ Back", callback_data="main_menu")]
        ])
        await callback.message.edit_text("🎬 **Video**\n\nSelect conversion type:", reply_markup=kb)

    elif data == "menu_audio":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("MP3 → WAV", callback_data="conv_mp32wav"), InlineKeyboardButton("WAV → MP3", callback_data="conv_wav2mp3")],
            [InlineKeyboardButton("OGG → MP3", callback_data="conv_ogg2mp3")],
            [InlineKeyboardButton("Trim Audio", callback_data="conv_audiotrim")],
            [InlineKeyboardButton("⬅️ Back", callback_data="main_menu")]
        ])
        await callback.message.edit_text("🎵 **Audio**\n\nSelect conversion type:", reply_markup=kb)

    elif data == "menu_doc":
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("DOCX → PDF", callback_data="conv_docx2pdf")],
            [InlineKeyboardButton("XLSX → PDF", callback_data="conv_xlsx2pdf")],
            [InlineKeyboardButton("PPTX → PDF", callback_data="conv_pptx2pdf")],
            [InlineKeyboardButton("TXT → PDF", callback_data="conv_txt2pdf")],
            [InlineKeyboardButton("⬅️ Back", callback_data="main_menu")]
        ])
        await callback.message.edit_text("📁 **Document**\n\nSelect conversion type:", reply_markup=kb)

    elif data.startswith("conv_"):
        mode = data.replace("conv_", "")
        user_data[user_id] = mode
        user_files[user_id] = []
        
        extra_msg = ""
        if mode == "pdfmerge":
            extra_msg = "\n(Send 2 or more PDF files one by one, then type /done to merge)."

        await callback.message.edit_text(f"✅ Mode Selected: `{mode}`\n\nNow send your file to convert.{extra_msg}")

@app.on_message(filters.command("done"))
async def done_handler(client: Client, message: Message):
    user_id = message.from_user.id
    if user_data.get(user_id) == "pdfmerge" and user_files.get(user_id):
        status_msg = await message.reply_text("🔄 Merging PDFs...")
        merger = PdfWriter()
        
        for pdf in user_files[user_id]:
            merger.append(pdf)
            
        output_path = os.path.abspath(f"merged_{user_id}.pdf")
        merger.write(output_path)
        merger.close()

        if os.path.exists(output_path):
            await message.reply_document(document=output_path)
            os.remove(output_path)
        
        for pdf in user_files[user_id]:
            if os.path.exists(pdf): os.remove(pdf)
        del user_data[user_id]
        del user_files[user_id]
        await status_msg.delete()

@app.on_message(filters.document | filters.photo | filters.video | filters.audio)
async def process_file(client: Client, message: Message):
    user_id = message.from_user.id
    if user_id not in user_data:
        await message.reply_text("Please press `/start` and select a conversion mode first.")
        return

    mode = user_data[user_id]
    status_msg = await message.reply_text("📥 Downloading file...")
    
    if message.photo:
        file_path = await client.download_media(message.photo)
    else:
        file_path = await message.download()

    file_path = os.path.abspath(file_path)
    output_path = os.path.abspath(f"converted_{user_id}")

    try:
        if mode == "pdfmerge":
            user_files[user_id].append(file_path)
            await status_msg.edit_text(f"✅ Received file {len(user_files[user_id])}. Send another PDF or type `/done` to finish.")
            return

        await status_msg.edit_text("🔄 Processing file...")

        # --- IMAGE OPERATIONS ---
        if mode in ["jpg2png", "png2jpg", "png2webp", "webp2png", "webp2jpg", "jpg2webp"]:
            target_ext = mode.split("2")[1]
            output_file = f"{output_path}.{target_ext}"
            
            with Image.open(file_path) as img:
                img = img.convert("RGB")
                if target_ext == "webp":
                    img.save(output_file, "WEBP", quality=80, method=0)
                else:
                    img.save(output_file)
            
            if os.path.exists(output_file):
                await message.reply_document(document=output_file)
                os.remove(output_file)

        elif mode == "imgcompress":
            output_file = f"{output_path}_compressed.jpg"
            with Image.open(file_path) as img:
                img = img.convert("RGB")
                img.save(output_file, optimize=True, quality=50)
            
            if os.path.exists(output_file):
                await message.reply_document(document=output_file)
                os.remove(output_file)

        elif mode == "img2pdf":
            output_file = f"{output_path}.pdf"
            with Image.open(file_path) as img:
                img = img.convert("RGB")
                img.save(output_file, "PDF", resolution=100.0)
            
            if os.path.exists(output_file):
                await message.reply_document(document=output_file)
                os.remove(output_file)

        # --- PDF OPERATIONS ---
        elif mode == "pdf2img":
            proc = await asyncio.create_subprocess_exec(
                "pdftoppm", "-png", "-r", "100", file_path, f"{output_path}_page",
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            await proc.communicate()
            
            generated_files = sorted([
                os.path.abspath(f) for f in os.listdir(".") 
                if f.startswith(f"converted_{user_id}_page")
            ])
            
            if generated_files:
                for img_file in generated_files:
                    await message.reply_document(document=img_file)
                    if os.path.exists(img_file):
                        os.remove(img_file)
            else:
                raise Exception("PDF to Image conversion failed.")

        elif mode == "pdfsplit":
            reader = PdfReader(file_path)
            for i, page in enumerate(reader.pages):
                writer = PdfWriter()
                writer.add_page(page)
                split_file = f"{output_path}_page_{i+1}.pdf"
                writer.write(split_file)
                writer.close()
                if os.path.exists(split_file):
                    await message.reply_document(document=split_file)
                    os.remove(split_file)

        elif mode == "pdfcompress":
            output_file = f"{output_path}_compressed.pdf"
            proc = await asyncio.create_subprocess_exec(
                "gs", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.4",
                "-dPDFSETTINGS=/ebook", "-dNOPAUSE", "-dQUIET", "-dBATCH",
                f"-sOutputFile={output_file}", file_path,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            await proc.communicate()
            final_file = output_file if os.path.exists(output_file) else file_path
            if os.path.exists(final_file):
                await message.reply_document(document=final_file)
                if os.path.exists(output_file): os.remove(output_file)

        # --- VIDEO & AUDIO OPERATIONS (FFmpeg) ---
        elif mode in ["mp42avi", "avi2mp4", "mp42gif", "video2audio", "mp32wav", "wav2mp3", "ogg2mp3", "vidcompress"]:
            ext_map = {
                "mp42avi": "avi", "avi2mp4": "mp4", "mp42gif": "gif",
                "video2audio": "mp3", "mp32wav": "wav", "wav2mp3": "mp3", 
                "ogg2mp3": "mp3", "vidcompress": "mp4"
            }
            target_ext = ext_map[mode]
            output_file = f"{output_path}.{target_ext}"
            
            cmd = ["ffmpeg", "-y", "-i", file_path]
            if mode == "video2audio":
                cmd.extend(["-vn", "-acodec", "libmp3lame", "-q:a", "2"])
            elif mode == "vidcompress":
                cmd.extend(["-vcodec", "libx264", "-crf", "28"])
            cmd.append(output_file)

            proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            stdout, stderr = await proc.communicate()

            if os.path.exists(output_file):
                if mode == "video2audio":
                    await message.reply_audio(audio=output_file)
                else:
                    await message.reply_document(document=output_file)
                os.remove(output_file)
            else:
                raise Exception(f"FFmpeg processing failed: {stderr.decode()}")

        # --- DOCUMENT OPERATIONS ---
        elif mode == "txt2pdf":
            output_file = f"{output_path}.pdf"
            txt_to_pdf(file_path, output_file)
            if os.path.exists(output_file):
                await message.reply_document(document=output_file)
                os.remove(output_file)

        elif mode in ["doc2pdf", "docx2pdf", "xlsx2pdf", "pptx2pdf"]:
            cmd = ["soffice", "--headless", "--convert-to", "pdf", file_path, "--outdir", "."]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await proc.communicate()

            gen_pdf = os.path.abspath(os.path.splitext(file_path)[0] + ".pdf")
            
            if os.path.exists(gen_pdf):
                await message.reply_document(document=gen_pdf)
                os.remove(gen_pdf)
            else:
                raise Exception("LibreOffice conversion failed. Docker environment is required for Office files.")

        await status_msg.delete()
        del user_data[user_id]

    except Exception as e:
        await status_msg.edit_text(f"❌ Conversion failed: `{str(e)}`")
    finally:
        if mode != "pdfmerge" and file_path and os.path.exists(file_path):
            os.remove(file_path)

if __name__ == "__main__":
    app.run()

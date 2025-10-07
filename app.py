import os
import math
from flask import Flask, request, send_file, render_template
from werkzeug.utils import secure_filename

app = Flask(__name__)
UPLOAD_DIR = 'uploads'
TRIMMED_DIR = 'trimmed'
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(TRIMMED_DIR, exist_ok=True)

def get_mp3_bitrate_kbps(filename, duration_seconds):
    try:
        file_size_bytes = os.path.getsize(filename)
        return (file_size_bytes * 8) // (1000 * duration_seconds)
    except Exception as e:
        print("Error:", e)
        return None

def get_mp3_duration_seconds(filename, max_frames=10000):
    try:
        with open(filename, 'rb') as f:
            data = f.read()

        offset = 0
        if data[0:3] == b'ID3':
            tag_size = (data[6] << 21) | (data[7] << 14) | (data[8] << 7) | data[9]
            offset = 10 + tag_size

        total_samples = 0
        sample_rate = None
        frame_count = 0

        while offset < len(data) - 4 and frame_count < max_frames:
            if data[offset] == 0xFF and (data[offset + 1] & 0xE0) == 0xE0:
                bitrate_index = (data[offset + 2] >> 4) & 0x0F
                sample_rate_index = (data[offset + 2] >> 2) & 0x03
                padding = (data[offset + 2] >> 1) & 0x01

                sample_rate_table = [44100, 48000, 32000, None]
                sr = sample_rate_table[sample_rate_index]
                if sr is None:
                    offset += 1
                    continue

                frame_size = int((144000 * 128) // sr + padding)
                offset += frame_size
                total_samples += 1152
                sample_rate = sr
                frame_count += 1
            else:
                offset += 1

        if frame_count == 0 or sample_rate is None:
            return None

        return round(total_samples / sample_rate, 2)
    except Exception as e:
        print("Error:", e)
        return None

def trim_mp3_cbr(input_path, output_path, start_sec, end_sec, bitrate_kbps=128):
    bytes_per_sec = (bitrate_kbps * 1000) // 8
    start_byte = start_sec * bytes_per_sec
    end_byte = end_sec * bytes_per_sec

    with open(input_path, 'rb') as f:
        data = f.read()

    trimmed_data = data[start_byte:end_byte]

    with open(output_path, 'wb') as f:
        f.write(trimmed_data)

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        mp3_file = request.files['mp3']
        start = int(request.form['start'])
        end = int(request.form['end'])

        filename = secure_filename(mp3_file.filename)
        input_path = os.path.join(UPLOAD_DIR, filename)
        mp3_file.save(input_path)

        duration = get_mp3_duration_seconds(input_path)
        bitrate = get_mp3_bitrate_kbps(input_path, math.floor(duration - 7)) if duration else 128

        output_path = os.path.join(TRIMMED_DIR, 'trimmed_{}'.format(filename))
        trim_mp3_cbr(input_path, output_path, start, end, bitrate)

        return send_file(output_path, as_attachment=True)

    return render_template('index.html')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)
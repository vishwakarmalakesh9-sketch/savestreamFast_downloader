import io
import os
import tempfile
from flask import Flask, render_template_string, request, send_file
import yt_dlp

app = Flask(__name__)

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SaveStream - Fast Video Downloader</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #0b0f19; color: #f8fafc; margin: 0; padding: 20px; text-align: center; }
        .container { max-width: 650px; margin: 40px auto; background: #1e293b; padding: 30px; border-radius: 16px; box-shadow: 0 10px 25px rgba(0,0,0,0.6); border: 1px solid #334155; }
        h1 { color: #38bdf8; margin-bottom: 5px; font-size: 28px; letter-spacing: 0.5px; }
        p { color: #94a3b8; font-size: 15px; margin-bottom: 25px; }
        input[type="text"] { width: 92%; padding: 15px; margin-bottom: 20px; border-radius: 10px; border: 1px solid #475569; background: #0f172a; color: white; font-size: 16px; outline: none; transition: border 0.3s; }
        input[type="text"]:focus { border-color: #38bdf8; }
        .btn { background: linear-gradient(135deg, #2563eb, #1d4ed8); color: white; border: none; padding: 15px 25px; font-size: 16px; border-radius: 10px; cursor: pointer; font-weight: bold; width: 100%; transition: opacity 0.2s; }
        .btn:hover { opacity: 0.9; }
        .quality-list { margin-top: 30px; text-align: left; background: #0f172a; padding: 20px; border-radius: 12px; border: 1px solid #334155; max-height: 400px; overflow-y: auto; }
        .quality-item { display: flex; justify-content: space-between; align-items: center; background: #1e293b; padding: 12px 18px; margin-bottom: 12px; border-radius: 8px; border: 1px solid #334155; }
        .dl-btn { background: #10b981; color: white; border: none; padding: 10px 20px; border-radius: 8px; cursor: pointer; font-weight: bold; text-decoration: none; font-size: 14px; }
        .dl-btn:hover { background: #059669; }
        .error { color: #f87171; background: #7f1d1d; padding: 12px; border-radius: 8px; margin-top: 20px; font-weight: 500; }
        
        /* Ad Modal Styling */
        .ad-modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.85); z-index: 1000; justify-content: center; align-items: center; }
        .ad-box { background: #1e293b; padding: 30px; border-radius: 16px; width: 85%; max-width: 420px; border: 2px solid #38bdf8; text-align: center; box-shadow: 0 15px 35px rgba(0,0,0,0.7); }
        .ad-banner { background: #0f172a; height: 160px; display: flex; justify-content: center; align-items: center; margin: 20px 0; border-radius: 10px; color: #94a3b8; font-size: 14px; border: 1px dashed #475569; }
        .skip-btn { background: #f59e0b; color: #000; border: none; padding: 12px 24px; border-radius: 8px; font-weight: bold; cursor: pointer; font-size: 15px; }
        .skip-btn:hover { background: #d97706; }
        
        /* Banner Ads */
        .banner-ad { background: #1e293b; border: 1px dashed #475569; padding: 12px; margin: 20px auto; max-width: 650px; border-radius: 10px; color: #64748b; font-size: 13px; text-align: center; }
    </style>
</head>
<body>

    <div class="banner-ad">[ Sponsored Ad / Top Banner ]</div>

    <div class="container">
        <h1>SaveStream</h1>
        <p>Paste YouTube or Instagram video link below</p>

        <form id="urlForm" method="POST" action="/fetch">
            <input type="text" id="videoUrl" name="url" placeholder="Paste link here..." value="{{ url or '' }}" required>
            <button type="button" class="btn" onclick="triggerAdBeforeFetch()">Get Video Qualities</button>
        </form>

        {% if error %}
            <div class="error">{{ error }}</div>
        {% endif %}

        {% if formats %}
            <div class="quality-list">
                <h3 style="color: #38bdf8; margin-top: 0; font-size: 17px; border-bottom: 1px solid #334155; padding-bottom: 10px;">{{ title }}</h3>
                {% for f in formats %}
                    <div class="quality-item">
                        <div>
                            <strong style="font-size: 15px;">{{ f.label }}</strong>
                            <span style="color: #94a3b8; font-size: 13px; display: block;">Format: {{ f.ext }}</span>
                        </div>
                        <button type="button" class="dl-btn" onclick="triggerAdBeforeDownload('{{ url }}', '{{ f.format_id }}')">Download</button>
                    </div>
                {% endfor %}
            </div>
        {% endif %}
    </div>

    <div class="banner-ad">[ Sponsored Ad / Bottom Banner ]</div>

    <!-- Hidden Form for Direct Download -->
    <form id="downloadForm" method="POST" action="/download" style="display:none;">
        <input type="hidden" name="url" id="dlUrl">
        <input type="hidden" name="format_id" id="dlFormatId">
    </form>

    <!-- Popup Interstitial Ad Modal -->
    <div id="adModal" class="ad-modal">
        <div class="ad-box">
            <h3 style="margin-top:0; color:#38bdf8;">Advertisement</h3>
            <div class="ad-banner">
                Your Ad Here<br>(AdSense / Adsterra Code)
            </div>
            <button id="skipAdBtn" class="skip-btn" onclick="completeAdAction()">Skip Ad & Continue ➔</button>
        </div>
    </div>

    <script>
        let pendingAction = null;

        function triggerAdBeforeFetch() {
            const urlInput = document.getElementById('videoUrl').value.trim();
            if (!urlInput) {
                alert("Please paste a video link first!");
                return;
            }
            pendingAction = 'fetch';
            document.getElementById('adModal').style.display = 'flex';
        }

        function triggerAdBeforeDownload(url, formatId) {
            document.getElementById('dlUrl').value = url;
            document.getElementById('dlFormatId').value = formatId;
            pendingAction = 'download';
            document.getElementById('adModal').style.display = 'flex';
        }

        function completeAdAction() {
            document.getElementById('adModal').style.display = 'none';
            if (pendingAction === 'fetch') {
                document.getElementById('urlForm').submit();
            } else if (pendingAction === 'download') {
                document.getElementById('downloadForm').submit();
            }
        }
    </script>
</body>
</html>
"""

@app.route('/', methods=['GET'])
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/fetch', methods=['POST'])
def fetch_info():
    url = request.form.get('url', '').strip()
    if not url:
        return render_template_string(HTML_TEMPLATE, error="Please enter a valid link.")

    is_instagram = 'instagram.com' in url.lower()
    ydl_opts = {'quiet': True, 'no_warnings': True}

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            title = info.get('title', 'Video')
            formats_list = []

            if is_instagram:
                formats_list.append({
                    'format_id': 'best',
                    'label': 'Instagram Original Quality',
                    'ext': 'mp4'
                })
            else:
                seen_heights = set()
                raw_formats = info.get('formats', [])
                
                # Sabhi resolutions ko descending order mein sort karna (4K, 1080p, 720p, 360p, 144p...)
                sorted_formats = sorted(raw_formats, key=lambda x: x.get('height') or 0, reverse=True)

                for f in sorted_formats:
                    height = f.get('height')
                    vcodec = f.get('vcodec', 'none')
                    ext = f.get('ext')

                    if height and vcodec != 'none' and ext in ['mp4', 'webm', 'mkv']:
                        if height not in seen_heights:
                            seen_heights.add(height)
                            
                            # Quality Label निर्धारण
                            if height >= 2160:
                                label = f"4K Ultra HD ({height}p)"
                            elif height >= 1440:
                                label = f"2K QHD ({height}p)"
                            elif height >= 1080:
                                label = f"Full HD ({height}p)"
                            elif height >= 720:
                                label = f"HD ({height}p)"
                            elif height >= 480:
                                label = f"Standard ({height}p)"
                            elif height >= 360:
                                label = f"Medium ({height}p)"
                            elif height >= 240:
                                label = f"Low ({height}p)"
                            else:
                                label = f"Basic ({height}p)"

                            fmt_id = f"bestvideo[height={height}]+bestaudio/best[height={height}]/best"
                            formats_list.append({
                                'format_id': fmt_id,
                                'label': label,
                                'ext': 'mp4'
                            })

                if not formats_list:
                    formats_list.append({
                        'format_id': 'best',
                        'label': 'Best Available Quality',
                        'ext': 'mp4'
                    })

                # Audio Only Option
                formats_list.append({
                    'format_id': 'bestaudio/best',
                    'label': 'Audio Only (MP3/M4A)',
                    'ext': 'm4a'
                })

            return render_template_string(HTML_TEMPLATE, formats=formats_list, title=title, url=url)

    except Exception as e:
        return render_template_string(HTML_TEMPLATE, error="Could not fetch video info. Please check the link and try again.", url=url)

@app.route('/download', methods=['POST'])
@app.route('/download', methods=['POST'])
def download_video():
  url = request.form.get('url')
  format_id = request.form.get('format_id', 'best')

  temp_dir = tempfile.mkdtemp()
  out_template = os.path.join(temp_dir, '%(title)s.%(ext)s')

  ydl_opts = {
      'format': format_id,
      'outtmpl': out_template,
      'quiet': True,
      'noplaylist': True,
      'merge_output_format': 'mp4',
  }

  try:
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
      info = ydl.extract_info(url, download=True)
      file_path = ydl.prepare_filename(info)

    if not os.path.exists(file_path):
      files = os.listdir(temp_dir)
      if files:
        file_path = os.path.join(temp_dir, files[0])

    with open(file_path, 'rb') as f:
      file_data = io.BytesIO(f.read())

    filename = os.path.basename(file_path)

    try:
      os.remove(file_path)
      os.rmdir(temp_dir)
    except:
      pass

    file_data.seek(0)
    return send_file(file_data, as_attachment=True, download_name=filename)

  except Exception as e:
    return render_template_string(
        HTML_TEMPLATE,
        error='Download failed. Large files take time to process, please'
        ' try again.',
    )
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)b 
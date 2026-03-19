import re
from html import unescape
from flask import Flask, jsonify, render_template, request
from playwright.sync_api import sync_playwright

app = Flask(__name__)

def extract_url(text):
    match = re.search(r'https?://[^\s]+', text or "")
    return match.group(0) if match else None

def clean_url(url):
    if not url:
        return ""
    url = str(url).replace("\\/", "/")
    url = unescape(url).strip().strip('"').strip("'")
    if url.startswith("//"):
        url = "https:" + url
    return url

def add_unique(lst, value):
    value = clean_url(value)
    if value and value not in lst:
        lst.append(value)

def is_real_media_url(url):
    if not url:
        return False
    low = url.lower()
    bad_hosts = [
        "item.taobao.com",
        "h5api.m.taobao.com",
        "gm.mmstat.com",
        "umdc.taobao.com",
        "umdcv4.taobao.com",
        "login.taobao.com",
    ]
    if any(b in low for b in bad_hosts):
        return False
    return any(ext in low for ext in [".mp4", ".m3u8", ".mov", ".m4v"])

def parse_taobao(input_text):
    url = extract_url(input_text)
    if not url:
        raise ValueError("没有识别到链接")

    print("=" * 60)
    print("解析:", url)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled"
            ]
        )

        context = browser.new_context(
            storage_state="taobao_login.json",
            permissions=[],
            locale="zh-CN",
            viewport={"width": 1366, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/126.0.0.0 Safari/537.36"
            )
        )

        page = context.new_page()

        # 先打开淘宝首页，让登录态“热身”
        print("先打开淘宝首页...")
        page.goto("https://www.taobao.com", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)

        print("首页标题:", page.title())
        print("首页地址:", page.url)

        # 再打开商品页
        print("再打开商品页...")
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(8000)

        final_url = page.url
        final_title = page.title() or ""

        print("最终:", final_url)
        print("标题:", final_title)

        # 如果还是登录页，直接报错
        if "login.taobao.com" in final_url.lower() or final_title.strip() == "登录":
            browser.close()
            raise Exception("淘宝登录态没有生效。请先运行 python login.py 重新登录，并确认登录成功后再试。")

        video_urls = []
        image_urls = []

        html = page.content()

        media_patterns = [
            r'https?:\\/\\/[^"\']+?\.mp4[^"\']*',
            r'https?:\\/\\/[^"\']+?\.m3u8[^"\']*',
            r'https?://[^"\']+?\.mp4[^"\']*',
            r'https?://[^"\']+?\.m3u8[^"\']*',
            r'//[^"\']+?\.mp4[^"\']*',
            r'//[^"\']+?\.m3u8[^"\']*',
        ]

        for pattern in media_patterns:
            for match in re.findall(pattern, html, flags=re.I):
                match = clean_url(match)
                if is_real_media_url(match):
                    add_unique(video_urls, match)

        for img in page.locator("img").all():
            try:
                src = img.get_attribute("src") or img.get_attribute("data-src")
                src = clean_url(src)
                if not src or not src.startswith("http"):
                    continue

                low = src.lower()
                if any(bad in low for bad in [
                    "logo", "icon", "avatar", "sprite",
                    "wangwang", "alihealth", "login"
                ]):
                    continue

                add_unique(image_urls, src)
            except Exception:
                pass

        print("视频数量:", len(video_urls))
        for i, v in enumerate(video_urls[:10], 1):
            print(f"视频{i}: {v}")

        print("图片数量:", len(image_urls))

        result = {
            "title": final_title,
            "videos": video_urls[:10],
            "images": image_urls[:20],
            "source_url": final_url
        }

        browser.close()
        return result

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/api/parse", methods=["POST"])
def api():
    try:
        data = request.get_json()
        result = parse_taobao(data.get("url"))
        return jsonify({"success": True, "data": result})
    except Exception as e:
        print("错误:", str(e))
        return jsonify({"success": False, "message": str(e)})

if __name__ == "__main__":
    app.run(debug=True)
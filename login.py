from playwright.sync_api import sync_playwright

def save_login():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        context = browser.new_context(
            locale="zh-CN"
        )

        page = context.new_page()

        print("正在打开淘宝登录页...")
        page.goto("https://login.taobao.com", timeout=60000)

        print("\n👉 请在弹出的浏览器中手动登录淘宝")
        print("👉 登录成功后，回到这里按 Enter\n")

        input("按 Enter 保存登录状态...")

        context.storage_state(path="taobao_login.json")

        print("\n✅ 登录状态已保存到 taobao_login.json")

        browser.close()

if __name__ == "__main__":
    save_login()
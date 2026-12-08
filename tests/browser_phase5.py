"""Gate Chromium native tùy chọn. Dùng fixture SMTP test-only, không thêm dependency runtime.

Chạy với Playwright có sẵn và Gateway, User/Loan/Payment đã seed trên môi trường cô lập.
Test đọc OTP từ file capture cục bộ. Mọi HTTP fetch của UI vẫn đi qua Gateway thật.
"""
import hashlib
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from tempfile import gettempdir
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("F168_GATEWAY_URL", "http://127.0.0.1:8080")
API = "/api/v1"


def visit(page, path):
    page.goto(BASE + path, wait_until="domcontentloaded")


def login(page, email, password, path="/dang-nhap"):
    visit(page, path)
    page.get_by_label("Email", exact=True).fill(email)
    page.get_by_label("Mật khẩu", exact=True).fill(password)
    page.get_by_role("button", name="Đăng nhập", exact=True).click()


def otp(address, prefix):
    name = hashlib.sha256(address.encode()).hexdigest()
    path = Path(gettempdir()) / (prefix + name)
    value = path.read_text()
    path.unlink()
    return value


def pay_form(page, email, number):
    page.get_by_role("link", name=f"Thanh toán kỳ {number}", exact=True).click()
    with page.expect_response(lambda r: r.url.endswith("/payment-otp-requests")) as sent:
        page.get_by_role("button", name="Gửi mã thanh toán", exact=True).click()
    assert sent.value.status == 201
    page.get_by_label("Mã thanh toán", exact=True).fill(otp(email, "f168-test-mail-"))
    page.get_by_role("button", name="Xác minh mã").click()
    expect(page.get_by_role("button", name="Xác nhận trả", exact=False)).to_be_enabled()


def width_ok(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


def illustrated(page, name):
    asset = f"/illustrations/{name}.svg"
    picture = page.locator(f'img[src="{asset}"]')
    expect(picture).to_be_visible()
    page.wait_for_function(
        '(url) => Array.from(document.images).some(pic => pic.getAttribute("src") === url && pic.naturalWidth > 0)',
        arg=asset,
    )
    width_ok(page)


def visual_examples(browser, screenshots):
    page = browser.new_page(viewport={"width": 1390, "height": 950})
    remote_requests = []
    page.on("request", lambda request: remote_requests.append(request.url)
            if not request.url.startswith(BASE + "/") else None)
    visit(page, "/")
    expect(page.get_by_role("heading", name="Chào mừng đến F168")).to_be_visible()
    illustrated(page, "welcome")
    page.screenshot(path=str(screenshots / "F168_Phase5_2_Guest.png"))
    page.get_by_role("link", name="Đăng nhập", exact=True).click()
    expect(page.get_by_role("heading", name="Đăng nhập")).to_be_visible()
    illustrated(page, "login")
    assert page.locator(".login-fields").bounding_box()["x"] < page.locator(".login-visual").bounding_box()["x"]
    page.screenshot(path=str(screenshots / "F168_Phase5_2_Login.png"))
    assert remote_requests == []
    page.close()



def request_api(page, path):
    result = page.evaluate("""async path => {
        const r = await fetch(path, { headers: { Authorization: 'Bearer ' + sessionStorage.getItem('f168.access') } })
        return { status: r.status, body: await r.json() }
    }""", API + path)
    assert result["status"] == 200
    return result["body"]


def password_toggle(page):
    password = page.get_by_label("Mật khẩu", exact=True)
    value = password.input_value()
    expect(password).to_have_attribute("type", "password")
    button = page.get_by_role("button", name="Hiện mật khẩu")
    button.focus()
    page.keyboard.press("Space")
    expect(password).to_have_attribute("type", "text")
    expect(password).to_have_value(value)
    expect(page.get_by_role("button", name="Ẩn mật khẩu")).to_be_focused()
    page.keyboard.press("Enter")
    expect(password).to_have_attribute("type", "password")


def guest(browser, screenshots):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    called = []
    page.on("request", lambda req: called.append(req.url) if "/api/v1/loan-products" in req.url else None)
    visit(page, "/")
    expect(page.get_by_role("heading", name="Chào mừng đến F168")).to_be_visible()
    expect(page.get_by_role("link", name="Đăng ký", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="Gói vay", exact=True)).to_have_count(0)
    expect(page.get_by_role("link", name="Trạng thái hệ thống & Swagger")).to_be_visible()
    width_ok(page)
    illustrated(page, "welcome")
    page.screenshot(path=str(screenshots / "F168_Phase5_2_Guest_Mobile.png"), full_page=True)
    for path in ("/goi-vay", "/goi-vay/f1680000-0000-4000-8000-000000000001"):
        visit(page, path)
        expect(page.get_by_role("heading", name="Đăng nhập")).to_be_visible()
        illustrated(page, "login")
        assert page.get_by_role("button", name="Đăng nhập", exact=True).bounding_box()["y"] < page.locator(".login-visual").bounding_box()["y"]
    assert len(called) == 0
    link = "/goi-vay/f1680000-0000-4000-8000-000000000001"
    login(page, os.environ["DEMO_CUSTOMER_EMAIL"], os.environ["DEMO_CUSTOMER_PASSWORD"], link)
    expect(page.get_by_role("heading", name="Vay Tiêu Dùng Nhanh")).to_be_visible()
    assert page.url == BASE + link
    page.close()
    print("PASS Guest welcome without product fetch, both deep-link guards and login next", flush=True)


def paste(page, locator, value):
    locator.focus()
    page.keyboard.press("Control+a")
    locator.evaluate("""(input, value) => {
      const data = new DataTransfer();
      data.setData('text/plain', value);
      input.dispatchEvent(new ClipboardEvent('paste', {clipboardData: data, bubbles: true, cancelable: true}));
    }""", value)


def preview_and_apply(page, expected):
    page.get_by_role("link", name="Xem gói Vay Tiêu Dùng Nhanh").click()
    amount = page.get_by_label("Số tiền muốn vay")
    expect(amount).to_have_value("5.000.000")
    paste(page, amount, "5.55")
    page.get_by_role("button", name="Xem lịch dự kiến").click()
    expect(page.get_by_role("alert").filter(has_text="nguyên dương")).to_be_visible()
    paste(page, amount, "12.000.000")
    expect(amount).to_have_value("12.000.000")
    page.get_by_label("Kỳ hạn").select_option("12")
    with page.expect_response(lambda r: r.url.endswith("/preview")) as preview:
        page.get_by_role("button", name="Xem lịch dự kiến").click()
    data = preview.value.json()
    assert preview.value.request.post_data_json["requested_amount"] == 12_000_000
    assert preview.value.status == 200 and data["total_interest"] == 780_000 and data["total_payable"] == 12_780_000
    expect(page.get_by_text("12.780.000 ₫", exact=True)).to_be_visible()
    expect(page.get_by_role("row")).to_have_count(13)
    if expected == "APPROVED":
        amount.fill("10000000")
        expect(amount).to_have_value("10.000.000")
        expect(page.get_by_role("button", name="Nộp đơn vay")).to_have_count(0)
        amount.evaluate("(input) => input.setSelectionRange(2, 2)")
        amount.press("Delete")
        expect(amount).to_have_value("1.000.000")
        assert amount.evaluate("(input) => input.selectionStart") == 3
        amount.fill("12000000")
        expect(amount).to_have_value("12.000.000")
        page.get_by_role("button", name="Xem lịch dự kiến").click()
    posts = []
    page.on("request", lambda r: posts.append(r) if r.method == "POST" and r.url.endswith("/loan-applications") else None)
    with page.expect_response(lambda r: r.url.endswith("/loan-applications") and r.request.method == "POST") as app:
        page.get_by_role("button", name="Nộp đơn vay").evaluate("(button) => { button.click(); button.click(); }")
    assert app.value.status == 201 and app.value.json()["status"] == expected
    expect(page.get_by_text("Đã duyệt" if expected == "APPROVED" else "Từ chối", exact=True)).to_be_visible()
    page.get_by_role("link", name="Xem chi tiết đơn").click()
    expect(page.get_by_role("heading", name="Chi tiết đơn vay")).to_be_visible()
    page.get_by_role("link", name="← Khoản vay của tôi").click()
    expect(page.get_by_role("link", name="Xem đơn").first).to_have_attribute("href", "/don-vay/" + app.value.json()["id"])
    if expected == "APPROVED":
        expect(page.get_by_role("link", name="Xem khoản vay")).to_have_attribute("href", "/khoan-vay/" + app.value.json()["loan_id"])
    if expected == "REJECTED":
        page.get_by_role("link", name="Xem đơn").first.click()
    assert len(posts) == 1


def register_and_apply(browser):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    address = "f168-browser-" + uuid4().hex[:10] + "@example.com"
    password = uuid4().hex
    visit(page, "/dang-ky")
    page.get_by_label("Họ và tên").fill("Khách thử giao diện")
    page.get_by_label("Email", exact=True).fill(address)
    page.get_by_label("Mật khẩu", exact=True).fill(password)
    password_toggle(page)
    page.get_by_role("button", name="Đăng ký và gửi mã").click()
    expect(page.get_by_role("heading", name="Xác minh email")).to_be_visible()
    expect(page.get_by_role("button", name="Gửi lại sau", exact=False)).to_be_disabled()
    # Mã sai kiểm envelope và request ID. Mã thật chỉ đọc từ capture test.
    code = otp(address, "f168-ui-user-mail-")
    # Vào verify qua đường khác không có state cooldown. User vẫn thực thi giới hạn thật.
    visit(page, "/dang-nhap")
    page.get_by_role("link", name="Xác minh email", exact=True).click()
    expect(page.get_by_role("heading", name="Xác minh email")).to_be_visible()
    email_field = page.get_by_label("Email", exact=True)
    email_field.fill(address)
    expect(email_field).to_have_value(address)
    with page.expect_response(lambda r: r.url.endswith("/auth/resend-verification"), timeout=8000) as limited:
        page.get_by_role("button", name="Gửi lại mã", exact=True).click()
    assert limited.value.status == 429
    field = page.get_by_label("Mã xác minh")
    field.fill("000000" if code != "000000" else "111111")
    page.get_by_role("button", name="Xác minh", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("Mã yêu cầu")
    field.fill(code)
    page.get_by_role("button", name="Xác minh", exact=True).click()
    expect(page.get_by_role("heading", name="Đăng nhập")).to_be_visible()
    login(page, address, password)
    expect(page.get_by_text("Chưa có khoản vay.", exact=False)).to_be_visible()
    new_profile = request_api(page, "/users/me")
    assert all(new_profile[field] is None for field in ("phone", "date_of_birth", "address"))
    page.get_by_role("link", name="Lịch sử", exact=True).click()
    expect(page.get_by_text("Chưa có giao dịch thanh toán.")).to_be_visible()
    visit(page, "/")
    preview_and_apply(page, "APPROVED")
    width_ok(page)
    page.get_by_role("button", name="Đăng xuất").click()
    assert page.evaluate("sessionStorage.getItem('f168.access') === null")
    page.close()
    print("PASS 390px Register/OTP validation + login + empty + preview/APPROVED + logout", flush=True)


def lose_response(page, method_log, path):
    """Loan và Payment hoàn tất bình thường. Chromium không nhận response của POST đầu."""
    def intercept(route):
        if route.request.method != "POST":
            route.continue_()
            return
        upstream = route.fetch()
        method_log.append((route.request.headers.get("idempotency-key"), route.request.post_data, upstream.json()["id"]))
        if len(method_log) == 1:
            assert upstream.status == 201 and upstream.json()["status"] == "SUCCESS"
            route.abort("failed")
        else:
            route.fulfill(response=upstream)
    page.route(path, intercept)


def application_race(page):
    # Điều hướng trước khi POST thật được gửi, rồi thả đúng một POST qua Gateway.
    visit(page, "/")
    page.get_by_role("link", name="Xem gói Hỗ Trợ Lãi Suất 0%").click()
    page.get_by_label("Kỳ hạn").select_option("6")
    page.get_by_role("button", name="Xem lịch dự kiến").click()
    expect(page.get_by_role("button", name="Nộp đơn vay")).to_be_enabled()
    page.evaluate("""() => {
      const original = window.fetch;
      window.fetch = (path, options) => {
        if (path === '/api/v1/loan-applications' && options.method === 'POST') {
          return new Promise(resolve => {window.releaseApplication = () => resolve(original(path, options));});
        }
        return original(path, options);
      };
    }""")
    page.get_by_role("button", name="Nộp đơn vay").click()
    page.wait_for_function("typeof window.releaseApplication === 'function'")
    with page.expect_response(lambda r: "/api/v1/loan-applications?offset=0" in r.url) as before:
        page.get_by_role("navigation", name="Điều hướng chính").get_by_role("link", name="Khoản vay của tôi").click()
    assert before.value.json()["total"] == 2
    with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/loan-applications")) as created:
        page.evaluate("() => {window.releaseApplication()}")
    assert created.value.status == 201 and created.value.json()["status"] == "REJECTED"
    expect(page.get_by_role("link", name="Xem đơn").first).to_have_attribute("href", "/don-vay/" + created.value.json()["id"])
    expect(page.get_by_role("row").filter(has=page.get_by_role("cell", name="2.000.000 ₫", exact=True))).to_contain_text("Từ chối")


def customer(browser, screenshots):
    email, password = os.environ["DEMO_CUSTOMER_EMAIL"], os.environ["DEMO_CUSTOMER_PASSWORD"]
    page = browser.new_page(viewport={"width": 1390, "height": 950})
    login(page, email, password, "/khoan-vay")
    expect(page.get_by_role("heading", name="Khoản vay của tôi")).to_be_visible()
    width_ok(page)
    visit(page, "/quan-tri")
    expect(page.get_by_role("heading", name="Khoản vay của tôi")).to_be_visible()
    page.get_by_role("link", name="Hồ sơ của tôi").click()
    expect(page.get_by_role("heading", name="Khách hàng demo")).to_be_visible()
    email_field = page.get_by_label("Email", exact=True)
    expect(email_field).to_have_attribute("readonly", "")
    phone = page.get_by_label("Số điện thoại", exact=True)
    birth = page.get_by_label("Ngày sinh", exact=True)
    location = page.get_by_label("Địa chỉ", exact=True)
    date_limit = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).date().isoformat()
    expect(birth).to_have_attribute("max", date_limit)
    phone.fill("0900000001")
    birth.fill("2004-02-29")
    location.fill("  12 Đường Minh Họa, Phường Mẫu  ")
    with page.expect_response(lambda r: r.request.method == "PATCH" and r.url.endswith("/users/me")) as saved:
        page.get_by_role("button", name="Lưu hồ sơ").click()
    assert saved.value.status == 200
    assert set(saved.value.request.post_data_json) == {"date_of_birth", "address", "phone"}
    expect(page.get_by_text("Đã lưu hồ sơ.")).to_be_visible()
    assert request_api(page, "/users/me")["phone"] == "0900000001"
    page.reload()
    expect(birth).to_have_value("2004-02-29")
    expect(location).to_have_value("12 Đường Minh Họa, Phường Mẫu")
    expect(phone).to_have_value("0900000001")
    values = page.evaluate("JSON.stringify([Object.values(sessionStorage), Object.values(localStorage)])")
    assert "2004-02-29" not in values and "Phường Mẫu" not in values
    page.screenshot(path=str(screenshots / "F168_Phase5_2_Profile.png"), mask=[email_field])
    page.set_viewport_size({"width": 390, "height": 844})
    width_ok(page)
    page.screenshot(path=str(screenshots / "F168_Phase5_2_Profile_Mobile.png"), mask=[email_field], full_page=True)
    phone.fill("")
    birth.fill("")
    location.fill("")
    with page.expect_response(lambda r: r.request.method == "PATCH" and r.url.endswith("/users/me")) as cleared:
        page.get_by_role("button", name="Lưu hồ sơ").click()
    assert cleared.value.request.post_data_json == {"phone": None, "date_of_birth": None, "address": None}
    expect(page.get_by_text("Đã lưu hồ sơ.")).to_be_visible()
    assert all(request_api(page, "/users/me")[field] is None for field in ("phone", "date_of_birth", "address"))

    page.set_viewport_size({"width": 1390, "height": 950})
    visit(page, "/")
    illustrated(page, "products")
    banner = page.locator(".products-banner")
    assert banner.bounding_box()["height"] <= 180
    expect(page.get_by_role("link", name="Xem gói Vay Tiêu Dùng Nhanh")).to_be_visible()
    page.screenshot(path=str(screenshots / "F168_Phase5_2_Products.png"))
    print("PASS visual assets, compact product banner, profile PATCH/null/F5, no profile in storage", flush=True)
    preview_and_apply(page, "REJECTED")
    expect(page.get_by_text("Tài khoản đã có một khoản vay đang hoạt động.")).to_be_visible()
    application_race(page)
    page.get_by_role("link", name="Xem khoản vay").click()
    expect(page.get_by_text("12.000.000 ₫", exact=True)).to_have_count(2)
    loan_path = "/" + page.url.split(BASE + "/", 1)[1]
    pay_form(page, email, 1)
    pay_path = page.url
    posts = []
    route_path = "**/api/v1/payment-transactions"
    lose_response(page, posts, route_path)
    page.get_by_role("button", name="Xác nhận trả", exact=False).click()
    expect(page.get_by_role("alert")).to_contain_text("Không nhận được phản hồi")
    with page.expect_response(lambda r: r.url.endswith("/payment-transactions") and r.request.method == "POST") as replay:
        page.get_by_role("button", name="Gửi lại cùng giao dịch").click()
    assert replay.value.status == 200 and replay.value.json()["status"] == "SUCCESS"
    assert len(posts) == 2 and posts[0] == posts[1] and posts[0][0]
    expect(page.get_by_role("link", name="Xem giao dịch")).to_be_visible()
    page.unroute(route_path)
    page.reload()
    expect(page.get_by_text("Kỳ này hiện không thể thanh toán.", exact=False)).to_be_visible()
    assert page.url == pay_path
    visit(page, loan_path)
    expect(page.get_by_text("11.000.000 ₫", exact=True).first).to_be_visible()
    expect(page.get_by_text("Đã trả", exact=True)).to_have_count(1)

    # Kiểm refresh với một POST đã commit nhưng client vẫn giữ dấu chưa rõ.
    pay_otp_cooldown(page)
    pay_form(page, email, 2)
    posts.clear()
    lose_response(page, posts, route_path)
    page.get_by_role("button", name="Xác nhận trả", exact=False).click()
    expect(page.get_by_role("alert")).to_contain_text("Không nhận được phản hồi")
    serialized = page.evaluate("JSON.stringify(Object.values(sessionStorage))")
    assert json.loads(posts[0][1])["payment_authorization"] not in serialized
    page.reload()
    expect(page.get_by_role("link", name="Xem giao dịch")).to_be_visible()
    expect(page.get_by_role("button", name="Gửi lại cùng giao dịch")).to_have_count(0)
    assert len(posts) == 1
    page.unroute(route_path)
    history = request_api(page, "/payment-transactions")
    assert history["total"] == 2 and {row["amount"] for row in history["items"]} == {1_120_000, 1_110_000}
    visit(page, "/giao-dich")
    page.get_by_role("link", name="Xem giao dịch").first.click()
    expect(page.get_by_role("heading", name="Chi tiết giao dịch")).to_be_visible()
    page.reload()
    expect(page.get_by_text("Thành công", exact=True)).to_be_visible()
    visit(page, loan_path)
    expect(page.get_by_text("10.000.000 ₫", exact=True)).to_be_visible()
    expect(page.get_by_text("Đã trả", exact=True)).to_have_count(2)
    page.get_by_role("button", name="Đăng xuất").click()
    expect(page.get_by_role("heading", name="Chào mừng đến F168")).to_be_visible()
    expect(page.get_by_role("link", name="Hồ sơ của tôi")).to_have_count(0)
    visit(page, loan_path)
    expect(page.get_by_role("heading", name="Đăng nhập")).to_be_visible()
    page.close()
    print("PASS Customer role, profile/null, REJECTED, Payment/retry/reload/history/server balance", flush=True)


def pay_otp_cooldown(page):
    # Hai kỳ cùng user chia sẻ cửa sổ resend 60s. Test chờ thật, không sửa quota/DB.
    for _ in range(2):
        page.wait_for_timeout(30_500)


def admin(browser):
    context = browser.new_context(viewport={"width": 390, "height": 844}, permissions=["clipboard-read", "clipboard-write"])
    page = context.new_page()
    visit(page, "/dang-nhap")
    page.get_by_label("Email", exact=True).fill(os.environ["ADMIN_EMAIL"])
    page.get_by_label("Mật khẩu", exact=True).fill(os.environ["ADMIN_PASSWORD"])
    password_toggle(page)
    page.get_by_role("button", name="Đăng nhập", exact=True).click()
    expect(page.get_by_role("heading", name="Quản trị khoản vay")).to_be_visible()
    width_ok(page)
    expect(page.get_by_role("link", name="Hồ sơ của tôi")).to_have_count(0)
    visit(page, "/ho-so")
    expect(page.get_by_role("heading", name="Quản trị khoản vay")).to_be_visible()
    page.get_by_role("navigation", name="Điều hướng chính").get_by_role("link", name="Gói vay").click()
    expect(page.get_by_role("heading", name="Các gói vay đang mở")).to_be_visible()
    illustrated(page, "products")
    page.get_by_role("link", name="Xem gói Vay Tiêu Dùng Nhanh").click()
    page.get_by_role("button", name="Xem lịch dự kiến").click()
    expect(page.get_by_role("heading", name="Lịch trả góp dự kiến")).to_be_visible()
    expect(page.get_by_role("button", name="Nộp đơn vay")).to_have_count(0)
    visit(page, "/quan-tri")
    page.get_by_role("button", name="Tạo gói vay").click()
    title = "Gói thử nghiệm UI"
    page.get_by_label("Tên gói").fill(title)
    minimum, maximum = page.get_by_label("Tối thiểu"), page.get_by_label("Tối đa")
    minimum.fill("5000000")
    paste(page, maximum, "8.000.000")
    expect(minimum).to_have_value("5.000.000")
    expect(maximum).to_have_value("8.000.000")
    three = page.get_by_role("checkbox", name="3 tháng")
    six = page.get_by_role("checkbox", name="6 tháng")
    twelve = page.get_by_role("checkbox", name="12 tháng")
    expect(three).to_be_checked()
    expect(six).to_be_checked()
    expect(twelve).not_to_be_checked()
    expect(page.get_by_role("checkbox", name="Kích hoạt gói vay")).to_be_checked()
    three.uncheck()
    six.uncheck()
    page.get_by_role("button", name="Lưu gói vay").click()
    expect(page.get_by_role("alert")).to_contain_text("Chọn ít nhất một kỳ hạn")
    three.check()
    twelve.check()
    page.get_by_label("Lãi suất năm (%)").fill("12,34567")
    page.get_by_role("button", name="Lưu gói vay").click()
    expect(page.get_by_role("alert")).to_contain_text("tối đa 4 chữ số")
    page.get_by_label("Lãi suất năm (%)").fill("12")
    width_ok(page)
    with page.expect_response(lambda r: r.url.endswith("/admin/loan-products") and r.request.method == "POST") as response:
        page.get_by_role("button", name="Lưu gói vay").click()
    body = response.value.request.post_data_json
    assert response.value.status == 201 and body["annual_interest_rate"] == "0.12"
    assert (body["min_amount"], body["max_amount"], body["allowed_terms_months"], body["is_active"]) == (5_000_000, 8_000_000, [3, 12], True)
    row = page.get_by_role("row").filter(has_text=title)
    row.get_by_role("button", name="Tắt", exact=True).click()
    expect(row).to_contain_text("Đã tắt")
    for first, new, wire in [("12", "8", "0.08"), ("8", "0", "0"), ("0", "12,3456", "0.123456"), ("12,3456", "12,3456", "0.123456")]:
        row.get_by_role("button", name="Sửa", exact=True).click()
        expect(page.get_by_role("checkbox", name="3 tháng")).to_be_checked()
        expect(page.get_by_role("checkbox", name="12 tháng")).to_be_checked()
        expect(page.get_by_role("checkbox", name="Kích hoạt gói vay")).to_have_count(0)
        rate = page.get_by_label("Lãi suất năm (%)")
        expect(rate).to_have_value(first)
        rate.fill(new)
        page.get_by_label("Tên gói").fill(title + " đã sửa")
        with page.expect_response(lambda r: "/admin/loan-products/" in r.url and r.request.method == "PATCH") as response:
            page.get_by_role("button", name="Lưu gói vay").click()
        body = response.value.request.post_data_json
        assert response.value.status == 200 and body["annual_interest_rate"] == wire and "is_active" not in body
        assert response.value.json()["is_active"] is False
        expect(row).to_contain_text("Đã tắt")
    detail = request_api(page, "/admin/loan-products")
    assert any(p["name"] == title + " đã sửa" and not p["is_active"] for p in detail["items"])
    public = request_api(page, "/loan-products")
    assert not any(p["name"].startswith(title) for p in public["items"])
    row.get_by_role("button", name="Bật", exact=True).click()
    expect(row).to_contain_text("Đang hoạt động")
    legacy = page.get_by_role("row").filter(has_text="Gói legacy kiểm UI")
    legacy.get_by_role("button", name="Sửa", exact=True).click()
    expect(page.get_by_text("Kỳ hạn đã lưu: 3, 5.", exact=False)).to_be_visible()
    expect(page.get_by_role("checkbox", name="3 tháng")).not_to_be_checked()
    page.get_by_role("checkbox", name="6 tháng").check()
    page.get_by_role("button", name="Lưu gói vay").click()
    expect(legacy).to_contain_text("6 tháng")
    assert any(p["name"] == "Gói legacy kiểm UI" and p["allowed_terms_months"] == [6]
               for p in request_api(page, "/admin/loan-products")["items"])
    tabs = page.get_by_role("navigation", name="Mục quản trị")
    transactions = request_api(page, "/admin/payment-transactions")["items"]
    demo_tx = next(row for row in transactions if row["amount"] == 1_120_000)
    uuid = demo_tx["user_id"]
    code = "KH-" + uuid[:8].upper()
    tabs.get_by_role("link", name="Đơn đã gửi").click()
    rows = page.get_by_role("row").filter(has_text=code)
    expect(rows).to_have_count(4)
    found = set()
    for summary in rows.locator("summary").all():
        summary.focus()
        page.keyboard.press("Enter")
        id_field = summary.locator("..").get_by_role("textbox", name="UUID khách hàng", exact=True)
        full_uuid = id_field.input_value()
        found.add(full_uuid)
        if full_uuid == uuid:
            summary.locator("..").get_by_role("button", name="Sao chép UUID").click()
            expect(summary.locator("..").get_by_role("status")).to_have_text("Đã sao chép UUID.")
            assert page.evaluate("navigator.clipboard.readText()") == uuid
            page.evaluate("""() => { window.originalCopy = navigator.clipboard.writeText;
                navigator.clipboard.writeText = () => Promise.reject(new Error('Test clipboard permission')); }""")
            summary.locator("..").get_by_role("button", name="Sao chép UUID").click()
            expect(summary.locator("..").get_by_role("status")).to_contain_text("UUID đã được chọn")
            expect(id_field).to_be_focused()
            assert id_field.evaluate("(field) => field.selectionEnd - field.selectionStart") == len(uuid)
            page.evaluate("() => { navigator.clipboard.writeText = window.originalCopy; }")
        summary.click()
    assert uuid in found and len(found) == 2
    page.get_by_role("link", name="Xem đơn").first.click()
    expect(page.get_by_role("heading", name="Chi tiết đơn vay")).to_be_visible()
    visit(page, "/quan-tri?tab=khoan-vay")
    page.get_by_role("row").filter(has_text=code).get_by_role("link", name="Xem khoản vay").click()
    expect(page.get_by_role("heading", name="Lịch trả góp")).to_be_visible()
    expect(page.get_by_role("link", name="Thanh toán", exact=False)).to_have_count(0)
    visit(page, "/quan-tri?tab=giao-dich")
    expected = datetime.fromisoformat(demo_tx["created_at"]).astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).strftime("%d/%m/%Y %H:%M:%S")
    tx_row = page.get_by_role("row").filter(has_text="1.120.000 ₫")
    expect(tx_row).to_contain_text(code)
    expect(tx_row).to_contain_text(expected)
    tx_row.get_by_role("link", name="Xem giao dịch").click()
    expect(page.get_by_role("heading", name="Chi tiết giao dịch")).to_be_visible()
    expect(page.get_by_text(expected, exact=True).first).to_be_visible()
    visit(page, "/giao-dich")
    expect(page.get_by_role("heading", name="Quản trị khoản vay")).to_be_visible()
    page.evaluate("""() => {
        const token = sessionStorage.getItem('f168.access').split('.');
        token[2] = 'AAAA';
        sessionStorage.setItem('f168.access', token.join('.'));
    }""")
    visit(page, "/quan-tri")
    expect(page.get_by_role("heading", name="Đăng nhập")).to_be_visible()
    assert page.evaluate("sessionStorage.getItem('f168.access') === null && localStorage.length === 0")
    page.close()
    print("PASS 390px Admin create/edit/disable/enable, applications, loans/installments, payments and role gate", flush=True)


def main():
    screenshots = Path(os.environ["F168_UI_SCREENSHOTS"])
    screenshots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as api:
        browser = api.chromium.launch(executable_path=os.environ["F168_CHROME"],
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        visual_examples(browser, screenshots)
        guest(browser, screenshots)
        register_and_apply(browser)
        customer(browser, screenshots)
        admin(browser)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        visit(page, "/he-thong")
        expect(page.get_by_text("Sẵn sàng", exact=True)).to_have_count(3)
        for service in ("User", "Loan", "Payment"):
            page.get_by_role("link", name=f"Mở Swagger {service} Service").click()
            expect(page.get_by_role("heading", name=f"F168 {service} Service", exact=False)).to_be_visible()
            visit(page, "/he-thong")
        print("PASS health and Swagger links from browser", flush=True)
        browser.close()


if __name__ == "__main__":
    main()

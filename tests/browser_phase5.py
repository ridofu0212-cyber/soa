"""Gate Chromium native tùy chọn. Dùng fixture SMTP test-only, không thêm dependency runtime.

Chạy với Playwright có sẵn và Gateway, User/Loan/Payment đã seed trên môi trường cô lập.
Test đọc OTP từ file capture cục bộ. Mọi HTTP fetch của UI vẫn đi qua Gateway thật.
"""
import hashlib
import json
import os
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


def request_api(page, path):
    result = page.evaluate("""async path => {
        const r = await fetch(path, { headers: { Authorization: 'Bearer ' + sessionStorage.getItem('f168.access') } })
        return { status: r.status, body: await r.json() }
    }""", API + path)
    assert result["status"] == 200
    return result["body"]


def preview_and_apply(page, expected):
    page.get_by_role("link", name="Xem gói Vay Tiêu Dùng Nhanh").click()
    page.get_by_label("Số tiền muốn vay").fill("12000000")
    page.get_by_label("Kỳ hạn").select_option("12")
    with page.expect_response(lambda r: r.url.endswith("/preview")) as preview:
        page.get_by_role("button", name="Xem lịch dự kiến").click()
    data = preview.value.json()
    assert preview.value.status == 200 and data["total_interest"] == 780_000 and data["total_payable"] == 12_780_000
    expect(page.get_by_text("12.780.000 ₫", exact=True)).to_be_visible()
    expect(page.get_by_role("row")).to_have_count(13)
    with page.expect_response(lambda r: r.url.endswith("/loan-applications") and r.request.method == "POST") as app:
        page.get_by_role("button", name="Nộp đơn vay").click()
    assert app.value.status == 201 and app.value.json()["status"] == expected
    expect(page.get_by_text("Đã duyệt" if expected == "APPROVED" else "Từ chối", exact=True)).to_be_visible()
    page.get_by_role("link", name="Xem chi tiết đơn").click()
    expect(page.get_by_role("heading", name="Chi tiết đơn vay")).to_be_visible()


def register_and_apply(browser):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    address = "f168-browser-" + uuid4().hex[:10] + "@example.com"
    password = uuid4().hex
    visit(page, "/dang-ky")
    page.get_by_label("Họ và tên").fill("Khách thử giao diện")
    page.get_by_label("Email", exact=True).fill(address)
    page.get_by_label("Mật khẩu", exact=True).fill(password)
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


def customer(browser, screenshots):
    email, password = os.environ["DEMO_CUSTOMER_EMAIL"], os.environ["DEMO_CUSTOMER_PASSWORD"]
    page = browser.new_page(viewport={"width": 1390, "height": 950})
    visit(page, "/")
    expect(page.get_by_role("link", name="Xem gói Vay Tiêu Dùng Nhanh")).to_be_visible()
    page.screenshot(path=str(screenshots / "F168_Phase5_Goi_vay.png"))
    login(page, email, password, "/khoan-vay")
    expect(page.get_by_role("heading", name="Khoản vay của tôi")).to_be_visible()
    width_ok(page)
    visit(page, "/quan-tri")
    expect(page.get_by_role("heading", name="Khoản vay của tôi")).to_be_visible()
    page.get_by_text("Tài khoản", exact=False).first.click()
    page.get_by_role("link", name="Hồ sơ của tôi").click()
    page.get_by_label("Số điện thoại").fill("0900000001")
    page.get_by_role("button", name="Lưu hồ sơ").click()
    expect(page.get_by_text("Đã lưu hồ sơ.")).to_be_visible()
    assert request_api(page, "/users/me")["phone"] == "0900000001"
    page.get_by_label("Số điện thoại").fill("")
    page.get_by_role("button", name="Lưu hồ sơ").click()
    expect(page.get_by_text("Đã lưu hồ sơ.")).to_be_visible()
    assert request_api(page, "/users/me")["phone"] is None
    visit(page, "/")
    preview_and_apply(page, "REJECTED")
    expect(page.get_by_text("Tài khoản đã có một khoản vay đang hoạt động.")).to_be_visible()
    visit(page, "/khoan-vay")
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
    page.screenshot(path=str(screenshots / "F168_Phase5_Khoan_vay.png"))
    page.close()
    print("PASS Customer role, profile/null, REJECTED, Payment/retry/reload/history/server balance", flush=True)


def pay_otp_cooldown(page):
    # Hai kỳ cùng user chia sẻ cửa sổ resend 60s. Test chờ thật, không sửa quota/DB.
    for _ in range(2):
        page.wait_for_timeout(30_500)


def admin(browser):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    login(page, os.environ["ADMIN_EMAIL"], os.environ["ADMIN_PASSWORD"])
    expect(page.get_by_role("heading", name="Quản trị khoản vay")).to_be_visible()
    width_ok(page)
    page.get_by_role("button", name="Tạo gói vay").click()
    title = "Gói thử nghiệm UI"
    page.get_by_label("Tên gói").fill(title)
    page.get_by_label("Tối thiểu").fill("5000000")
    page.get_by_label("Tối đa").fill("8000000")
    with page.expect_response(lambda r: r.url.endswith("/admin/loan-products") and r.request.method == "POST") as response:
        page.get_by_role("button", name="Lưu gói vay").click()
    assert response.value.status == 201 and response.value.request.post_data_json["annual_interest_rate"] == "0.12"
    row = page.get_by_role("row").filter(has_text=title)
    row.get_by_role("button", name="Sửa", exact=True).click()
    page.get_by_label("Tên gói").fill(title + " đã sửa")
    page.get_by_role("button", name="Lưu gói vay").click()
    expect(row).to_contain_text("đã sửa")
    row.get_by_role("button", name="Tắt", exact=True).click()
    expect(row).to_contain_text("Đã tắt")
    detail = request_api(page, "/admin/loan-products")
    assert any(p["name"] == title + " đã sửa" and not p["is_active"] for p in detail["items"])
    public = request_api(page, "/loan-products")
    assert not any(p["name"].startswith(title) for p in public["items"])
    row.get_by_role("button", name="Bật", exact=True).click()
    expect(row).to_contain_text("Đang hoạt động")
    tabs = page.get_by_role("navigation", name="Mục quản trị")
    tabs.get_by_role("link", name="Đơn đã gửi").click()
    page.get_by_role("link", name="Xem đơn").first.click()
    expect(page.get_by_role("heading", name="Chi tiết đơn vay")).to_be_visible()
    visit(page, "/quan-tri?tab=khoan-vay")
    page.get_by_role("link", name="Xem khoản vay").first.click()
    expect(page.get_by_role("heading", name="Lịch trả góp")).to_be_visible()
    expect(page.get_by_role("link", name="Thanh toán", exact=False)).to_have_count(0)
    visit(page, "/quan-tri?tab=giao-dich")
    page.get_by_role("link", name="Xem giao dịch").first.click()
    expect(page.get_by_role("heading", name="Chi tiết giao dịch")).to_be_visible()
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

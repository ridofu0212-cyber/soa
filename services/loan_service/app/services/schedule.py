from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from ..schemas import MAX_VND, ScheduleRow

VIETNAM = ZoneInfo("Asia/Ho_Chi_Minh")


def business_date(at: datetime | None = None) -> date:
    """Lấy ngày nghiệp vụ Việt Nam từ cùng một mốc giờ UTC."""
    if at is None:
        at = datetime.now(timezone.utc)
    return at.astimezone(VIETNAM).date()


def due_date_for(start: date, months: int) -> date:
    """Luôn neo ngày gốc, kể cả sau tháng ngắn hơn."""
    month_index = (start.year - 1) * 12 + start.month - 1 + months
    year_index, month_index = divmod(month_index, 12)
    year = year_index + 1
    month = month_index + 1
    if year < 1 or year > 9999:
        raise ValueError("Ngày đến hạn vượt phạm vi hỗ trợ.")
    day = min(start.day, monthrange(year, month)[1])
    return date(year, month, day)


def calculate_installment_schedule(
    principal: int, term_months: int, annual_rate: Decimal, start: date,
) -> list[ScheduleRow]:
    """Chia gốc theo kỳ, tính lãi trên dư nợ đầu kỳ, kỳ cuối trả toàn bộ gốc còn lại."""
    if not 0 < principal <= MAX_VND or term_months < 1 or annual_rate < 0:
        raise ValueError("Điều khoản tính lịch không hợp lệ.")
    due_date_for(start, term_months)
    regular_principal = int((Decimal(principal) / term_months).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if regular_principal * (term_months - 1) > principal:
        raise ValueError("Làm tròn gốc tạo kỳ cuối âm.")

    outstanding = principal
    schedule = []
    for number in range(1, term_months + 1):
        principal_due = outstanding if number == term_months else regular_principal
        interest = Decimal(outstanding) * annual_rate / 12
        interest_due = int(interest.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        total_due = principal_due + interest_due
        if total_due > MAX_VND:
            raise ValueError("Số tiền đến hạn vượt phạm vi BIGINT.")
        row = ScheduleRow(
            installment_number=number, due_date=due_date_for(start, number), opening_principal=outstanding,
            principal_due=principal_due, interest_due=interest_due, total_due=total_due,
        )
        schedule.append(row)
        outstanding -= principal_due
    return schedule

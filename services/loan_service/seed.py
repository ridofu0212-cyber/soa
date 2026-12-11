from decimal import Decimal
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import SessionLocal, initialize_database
from app.models import LoanProduct

STANDARD_PRODUCT_ID = UUID("f1680000-0000-4000-8000-000000000001")
ZERO_INTEREST_PRODUCT_ID = UUID("f1680000-0000-4000-8000-000000000002")


def seed_products(db: Session) -> int:
    """Hai ID cố định giúp seed chạy lặp và giữ các thay đổi của Admin."""
    products = [
        dict(id=STANDARD_PRODUCT_ID, name="Vay Tiêu Dùng Nhanh", min_amount=5_000_000, max_amount=30_000_000,
             annual_interest_rate=Decimal("0.12"), allowed_terms_months=[3, 6, 12], is_active=True),
        dict(id=ZERO_INTEREST_PRODUCT_ID, name="Hỗ Trợ Lãi Suất 0%", min_amount=2_000_000, max_amount=10_000_000,
             annual_interest_rate=Decimal("0.00"), allowed_terms_months=[3, 6], is_active=True),
    ]
    statement = insert(LoanProduct).values(products).on_conflict_do_nothing(index_elements=[LoanProduct.id])
    created = db.execute(statement.returning(LoanProduct.id)).scalars().all()
    db.commit()
    return len(created)


def main() -> None:
    try:
        initialize_database()
        with SessionLocal() as db:
            created = seed_products(db)
    except SQLAlchemyError:
        raise SystemExit("Không thể seed gói vay. Kiểm tra kết nối và schema Loan DB.") from None
    print(f"Loan seed: created={created}")


if __name__ == "__main__":
    main()

import argparse
from uuid import UUID, uuid4

from sqlalchemy import select

from app.database import SessionLocal
from app.models import PaymentTransaction
from app.services.payment_service import process_payment


def main() -> None:
    """Chạy thủ công. Lấy ID trước, mở session riêng khi phục hồi từng giao dịch."""
    parser = argparse.ArgumentParser(description="Đối soát giao dịch Payment còn chưa rõ kết quả.")
    parser.add_argument("transaction_id", nargs="?", type=UUID)
    args = parser.parse_args()
    if args.transaction_id:
        ids = [args.transaction_id]
    else:
        with SessionLocal() as db:
            ids = db.scalars(select(PaymentTransaction.id).where(
                PaymentTransaction.status.in_(("PENDING", "REQUIRES_RECONCILIATION")))
                .order_by(PaymentTransaction.created_at)).all()
    for tx_id in ids:
        with SessionLocal() as db:
            result = process_payment(db, tx_id, str(uuid4()))
            print(result.id, result.status)


if __name__ == "__main__":
    main()

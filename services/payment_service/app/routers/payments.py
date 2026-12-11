from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response
from sqlalchemy.orm import Session

from ..dependencies import Actor, Limit, Offset, get_current_user, get_db, require_customer
from ..errors import ApiError
from ..models import PaymentTransaction
from ..schemas import Authorization, Challenge, ErrorResponse, History, OtpRequest, Transaction, TransactionRequest, VerifyRequest
from ..services import otp_service, payment_service, user_client

router = APIRouter(prefix="/api/v1", tags=["Payment"],
                   responses={code: {"model": ErrorResponse} for code in (400, 401, 403, 404, 409, 422, 429, 500, 503)})


@router.post("/payment-otp-requests", status_code=201, response_model=Challenge)
def send(payload: OtpRequest, request: Request, actor: Actor = Depends(require_customer), db: Session = Depends(get_db)):
    """Gửi OTP đến email đã xác minh của chủ kỳ."""
    return otp_service.request_otp(db, actor.user_id, payload.installment_id, request.state.request_id)


@router.post("/payment-otp-verifications", response_model=Authorization)
def verify(payload: VerifyRequest, request: Request, response: Response, actor: Actor = Depends(require_customer),
           db: Session = Depends(get_db)):
    """Đổi OTP thành vé dùng một lần trong 5 phút."""
    user_client.verified_email(actor.user_id, request.state.request_id)
    response.headers["Cache-Control"] = "no-store"
    return otp_service.verify(db, actor.user_id, payload)


@router.post("/payment-transactions", status_code=201, response_model=Transaction, responses={200: {"model": Transaction}})
def create(payload: TransactionRequest, request: Request, response: Response,
           key: Annotated[UUID, Header(alias="Idempotency-Key")], actor: Actor = Depends(require_customer),
           db: Session = Depends(get_db)):
    """Gửi lại cùng key và payload để đọc hoặc tiếp tục giao dịch cũ."""
    tx_id, created = payment_service.reserve(db, actor.user_id, key, payload, request.state.request_id)
    response.status_code = 201 if created else 200
    return payment_service.process_payment(db, tx_id, request.state.request_id)


@router.get("/payment-transactions", response_model=History)
def history(limit: Limit = 20, offset: Offset = 0, actor: Actor = Depends(require_customer), db: Session = Depends(get_db)):
    return payment_service.history(db, actor.user_id, limit, offset)


@router.get("/payment-transactions/{transaction_id}", response_model=Transaction)
def detail(transaction_id: UUID, actor: Actor = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(PaymentTransaction, transaction_id)
    if row is None or (actor.role != "ADMIN" and row.user_id != actor.user_id):
        raise ApiError(404, "TRANSACTION_NOT_FOUND", "Không tìm thấy giao dịch.")
    return row

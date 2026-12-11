from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from ..dependencies import get_db, require_internal_token
from ..schemas import ErrorResponse, InternalInstallmentResponse, SettlementRequest, SettlementResponse
from ..services import settlement_service

router = APIRouter(
    prefix="/api/v1/internal/installments", tags=["Internal"],
    dependencies=[Depends(require_internal_token)],
    responses={code: {"model": ErrorResponse} for code in (400, 403, 404, 409, 422, 500, 503)},
)


@router.get("/{installment_id}", response_model=InternalInstallmentResponse)
def validate_installment(installment_id: UUID, db: Session = Depends(get_db)):
    """Đọc owner, số tiền chuẩn và is_payable của kỳ."""
    return settlement_service.read_internal_installment(db, installment_id)


@router.post(
    "/{installment_id}/settlements", status_code=201, response_model=SettlementResponse,
    responses={200: {"model": SettlementResponse, "description": "Replay snapshot"}},
)
def settle(installment_id: UUID, payload: SettlementRequest, request: Request,
           response: Response, db: Session = Depends(get_db)):
    """Quyết toán một kỳ, an toàn khi replay cùng operation_id."""
    result, replayed = settlement_service.settle(db, installment_id, payload, request.state.request_id)
    if replayed:
        response.status_code = 200
    return result

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..dependencies import Limit, Offset, get_db
from ..schemas import ErrorResponse, Page, PreviewRequest, PreviewResponse, ProductResponse
from ..services import loan_service

router = APIRouter(
    prefix="/api/v1/loan-products", tags=["Public products"],
    responses={code: {"model": ErrorResponse} for code in (400, 404, 422, 500, 503)},
)


@router.get("", response_model=Page[ProductResponse])
def products(db: Session = Depends(get_db), limit: Limit = 20, offset: Offset = 0):
    """Liệt kê gói ACTIVE."""
    return loan_service.list_products(db, limit, offset, active_only=True)


@router.get("/{product_id}", response_model=ProductResponse)
def detail(product_id: UUID, db: Session = Depends(get_db)):
    """Lấy thông tin một gói ACTIVE."""
    return loan_service.product_by_id(db, product_id, active_only=True)


@router.post("/{product_id}/preview", response_model=PreviewResponse)
def preview(product_id: UUID, payload: PreviewRequest, db: Session = Depends(get_db)):
    """Tính lịch Equal Principal dự kiến, không ghi dữ liệu."""
    return loan_service.preview(db, product_id, payload)

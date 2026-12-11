from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..dependencies import Limit, Offset, get_db, require_admin
from ..schemas import ApplicationSummary, ErrorResponse, LoanResponse, Page
from ..schemas import ProductCreate, ProductPatch, ProductResponse
from ..services import loan_service

router = APIRouter(
    prefix="/api/v1/admin", tags=["Admin"], dependencies=[Depends(require_admin)],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 422, 500, 503)},
)


@router.get("/loan-products", response_model=Page[ProductResponse])
def products(db: Session = Depends(get_db), limit: Limit = 20, offset: Offset = 0):
    """Liệt kê gói ACTIVE và inactive."""
    return loan_service.list_products(db, limit, offset, active_only=False)


@router.post("/loan-products", status_code=201, response_model=ProductResponse)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    """Tạo gói vay từ điều khoản đã kiểm tra."""
    return loan_service.save_product(db, payload)


@router.patch("/loan-products/{product_id}", response_model=ProductResponse)
def patch_product(product_id: UUID, payload: ProductPatch, db: Session = Depends(get_db)):
    """Sửa điều khoản cho đơn mới hoặc bật/tắt gói."""
    return loan_service.save_product(db, payload, product_id)


@router.get("/loan-applications", response_model=Page[ApplicationSummary])
def applications(db: Session = Depends(get_db), limit: Limit = 20, offset: Offset = 0):
    """Theo dõi tất cả đơn vay."""
    return loan_service.list_applications(db, limit, offset)


@router.get("/loans", response_model=Page[LoanResponse])
def loans(db: Session = Depends(get_db), limit: Limit = 20, offset: Offset = 0):
    """Theo dõi tất cả khoản vay."""
    return loan_service.list_loans(db, limit, offset)

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..dependencies import Limit, Offset, get_db, require_admin
from ..schemas import ErrorResponse, History
from ..services.payment_service import history

router = APIRouter(prefix="/api/v1/admin", tags=["Admin"], dependencies=[Depends(require_admin)],
                   responses={code: {"model": ErrorResponse} for code in (401, 403, 422, 500, 503)})


@router.get("/payment-transactions", response_model=History)
def monitor(limit: Limit = 20, offset: Offset = 0, db: Session = Depends(get_db)):
    """Theo dõi giao dịch mọi Customer, có phân trang."""
    return history(db, None, limit, offset)

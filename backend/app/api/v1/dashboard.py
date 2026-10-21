from fastapi import APIRouter, Depends

from app.api.deps import get_current_admin
from app.core.config import Settings, get_settings
from app.models.admin_user import AdminUser
from app.schemas.auth import AdminUserOut, DashboardModulePlaceholder, DashboardSummaryResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    admin: AdminUser = Depends(get_current_admin),
    settings: Settings = Depends(get_settings),
) -> DashboardSummaryResponse:
    """Protected initial dashboard endpoint verifying backend admin authorization."""
    return DashboardSummaryResponse(
        admin=AdminUserOut.model_validate(admin),
        environment=settings.environment,
        message="Welcome to the BakeBridge Admin Portal. Authentication and role verification are active.",
        modules=[
            DashboardModulePlaceholder(
                key="orders",
                title="Order Management",
                description="Review custom cake requests, approvals, and fulfillment schedules.",
                status="coming_soon",
            ),
            DashboardModulePlaceholder(
                key="bakers",
                title="Baker Directory",
                description="Manage verified artisan bakers, storefronts, and capacity.",
                status="coming_soon",
            ),
            DashboardModulePlaceholder(
                key="catalog",
                title="Cake Catalog",
                description="Curate seasonal collections, flavors, and pricing tiers.",
                status="coming_soon",
            ),
            DashboardModulePlaceholder(
                key="analytics",
                title="Operations Insights",
                description="Track conversion metrics, delivery timeliness, and store health.",
                status="coming_soon",
            ),
        ],
    )

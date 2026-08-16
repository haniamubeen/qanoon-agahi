"""
admin.py – Admin API routes for Qanoon Agahi.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, func, desc, asc, or_
from sqlalchemy.ext.asyncio import AsyncSession

from database import User, ChatSession, ChatMessage, AdminAuditLog, get_db
from api.middleware import get_current_user, require_admin

# ── Logging ──────────────────────────────────────────────────────────────────
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin", tags=["Admin"])

# ── Pydantic Models ──────────────────────────────────────────────────────────

class SignupUserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class CityStat(BaseModel):
    city: str
    count: int
    color: str

class MonthStat(BaseModel):
    month: str
    count: int


class StatsResponse(BaseModel):
    total_users: int
    active_users: int
    inactive_users: int
    total_queries: int
    total_sessions: int
    recent_signups: List[SignupUserResponse]
    city_distribution: List[CityStat]
    monthly_signups: List[MonthStat]


class UserDetailResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    is_verified: bool
    created_at: datetime
    last_login: Optional[datetime] = None
    query_count: int


class PaginatedUsersResponse(BaseModel):
    users: List[UserDetailResponse]
    total: int
    page: int
    per_page: int
    total_pages: int


class StatusUpdateRequest(BaseModel):
    is_active: bool


class DeleteUserResponse(BaseModel):
    success: bool
    message: str


# ── Routes ───────────────────────────────────────────────────────────────────

@router.get("/stats", response_model=StatsResponse)
async def get_dashboard_stats(
    current_admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Get dashboard statistics for the admin panel."""
    total_users = await db.scalar(select(func.count(User.id)))
    active_users = await db.scalar(select(func.count(User.id)).where(User.is_active == True))
    inactive_users = await db.scalar(select(func.count(User.id)).where(User.is_active == False))
    total_queries = await db.scalar(select(func.count(ChatMessage.id)).where(ChatMessage.role == "user"))
    total_sessions = await db.scalar(select(func.count(ChatSession.id)))
    
    recent = await db.scalars(select(User).order_by(desc(User.created_at)).limit(5))
    recent_signups = recent.all()

    # Calculate city distribution and monthly signups in Python
    all_users = (await db.scalars(select(User))).all()
    
    city_counts = {}
    month_counts = {}
    
    for u in all_users:
        # City Distribution
        city = (u.profile_data or {}).get("city", "Unknown")
        if not city:
            city = "Unknown"
        city_counts[city] = city_counts.get(city, 0) + 1
        
        # Monthly Signups
        month_label = u.created_at.strftime("%b %Y")
        month_counts[month_label] = month_counts.get(month_label, 0) + 1

    # Format city distribution with colors
    colors = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4', '#64748b']
    city_distribution = []
    for i, (city, count) in enumerate(sorted(city_counts.items(), key=lambda x: x[1], reverse=True)):
        city_distribution.append(CityStat(city=city, count=count, color=colors[i % len(colors)]))
        
    # Format monthly signups (chronological order based on last 6 months)
    # We'll just sort by the date string parsing it back to keep it simple, or just use what we have.
    # To keep it simple and correct, we parse it back.
    sorted_months = sorted(month_counts.items(), key=lambda x: datetime.strptime(x[0], "%b %Y"))
    monthly_signups = [MonthStat(month=m, count=c) for m, c in sorted_months][-6:] # Last 6 months max

    return StatsResponse(
        total_users=total_users or 0,
        active_users=active_users or 0,
        inactive_users=inactive_users or 0,
        total_queries=total_queries or 0,
        total_sessions=total_sessions or 0,
        recent_signups=[SignupUserResponse.model_validate(u) for u in recent_signups],
        city_distribution=city_distribution,
        monthly_signups=monthly_signups
    )


@router.get("/users", response_model=PaginatedUsersResponse)
async def get_users(
    search: Optional[str] = None,
    user_status: Literal["all", "active", "inactive"] = Query("all", alias="status"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at"),
    sort_dir: Literal["asc", "desc"] = Query("desc"),
    current_admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Get a paginated list of users with filtering and sorting."""
    base_query = select(User)
    count_query = select(func.count(User.id))
    
    filters = []
    if search:
        filters.append(or_(
            User.email.ilike(f"%{search}%"),
            User.full_name.ilike(f"%{search}%")
        ))
        
    if user_status == "active":
        filters.append(User.is_active == True)
    elif user_status == "inactive":
        filters.append(User.is_active == False)
        
    for f in filters:
        base_query = base_query.where(f)
        count_query = count_query.where(f)
        
    total = await db.scalar(count_query) or 0
    
    # Sorting
    sort_column = getattr(User, sort_by, User.created_at)
    if sort_dir == "desc":
        base_query = base_query.order_by(desc(sort_column))
    else:
        base_query = base_query.order_by(asc(sort_column))
        
    base_query = base_query.offset((page - 1) * per_page).limit(per_page)
    users = (await db.scalars(base_query)).all()
    
    # Fetch query counts for returned users
    user_ids = [u.id for u in users]
    query_counts = {}
    if user_ids:
        counts = await db.execute(
            select(ChatSession.user_id, func.count(ChatMessage.id))
            .join(ChatMessage, ChatMessage.session_id == ChatSession.id)
            .where(ChatSession.user_id.in_(user_ids), ChatMessage.role == "user")
            .group_by(ChatSession.user_id)
        )
        query_counts = {row[0]: row[1] for row in counts.all()}
        
    user_details = []
    for u in users:
        u_dict = {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "is_active": u.is_active,
            "is_verified": u.is_verified,
            "created_at": u.created_at,
            "last_login": u.last_login,
            "query_count": query_counts.get(u.id, 0)
        }
        user_details.append(UserDetailResponse(**u_dict))
        
    total_pages = (total + per_page - 1) // per_page if total > 0 else 1
    
    return PaginatedUsersResponse(
        users=user_details,
        total=total,
        page=page,
        per_page=per_page,
        total_pages=total_pages
    )


@router.put("/users/{user_id}/status", response_model=UserDetailResponse)
async def update_user_status(
    user_id: str,
    request: StatusUpdateRequest,
    current_admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Toggle the active status of a user."""
    user = await db.scalar(select(User).where(User.id == user_id))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
    user.is_active = request.is_active
    
    # Audit log
    audit_log = AdminAuditLog(
        id=str(uuid.uuid4()),
        admin_id=current_admin.id,
        action="update_user_status",
        target_user_id=user_id,
        details=f"Status changed to {'active' if request.is_active else 'inactive'}",
        created_at=datetime.now(timezone.utc)
    )
    db.add(audit_log)
    await db.commit()
    await db.refresh(user)
    
    # Fetch query count for the response
    qc = await db.scalar(
        select(func.count(ChatMessage.id))
        .join(ChatSession, ChatMessage.session_id == ChatSession.id)
        .where(ChatSession.user_id == user_id, ChatMessage.role == "user")
    )
    
    u_dict = {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "is_verified": user.is_verified,
        "created_at": user.created_at,
        "last_login": user.last_login,
        "query_count": qc or 0
    }
    logger.info("Admin %s updated user %s status to %s", current_admin.id, user_id, request.is_active)
    
    return UserDetailResponse(**u_dict)


@router.delete("/users/{user_id}", response_model=DeleteUserResponse)
async def delete_user(
    user_id: str,
    current_admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db)
):
    """Delete a user account."""
    if user_id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Cannot delete yourself"
        )
        
    user = await db.scalar(select(User).where(User.id == user_id))
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
    user_email = user.email
    await db.delete(user)
    
    # Audit log
    audit_log = AdminAuditLog(
        id=str(uuid.uuid4()),
        admin_id=current_admin.id,
        action="delete_user",
        target_user_id=user_id,
        details=f"Deleted user {user_email}",
        created_at=datetime.now(timezone.utc)
    )
    db.add(audit_log)
    await db.commit()
    
    logger.info("Admin %s deleted user %s (%s)", current_admin.id, user_id, user_email)
    
    return DeleteUserResponse(
        success=True, 
        message=f"User {user_email} deleted successfully"
    )

from __future__ import annotations

from typing import Any

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.config import get_settings
from app.core.persistence import SupabasePersistence

router = APIRouter(prefix="/billing", tags=["billing"])
store = SupabasePersistence()


class CheckoutRequest(BaseModel):
    plan: str = Field(default="pro", pattern="^(pro|enterprise)$")
    success_url: str | None = None
    cancel_url: str | None = None


def _get_price_id(plan: str) -> str:
    settings = get_settings()
    if plan == "pro":
        return settings.stripe_price_pro
    return settings.stripe_price_enterprise


@router.post("/checkout-session")
def create_checkout_session(
    payload: CheckoutRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, object]:
    settings = get_settings()
    if not settings.stripe_secret_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stripe is not configured yet.",
        )

    price_id = _get_price_id(payload.plan)
    if not price_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No Stripe price configured for the {payload.plan} plan.",
        )

    stripe.api_key = settings.stripe_secret_key
    profile = store.ensure_profile(current_user)
    session_payload: dict[str, Any] = {
        "mode": "subscription",
        "payment_method_types": ["card"],
        "customer_email": current_user.email,
        "line_items": [{"price": price_id, "quantity": 1}],
        "success_url": payload.success_url or f"{settings.frontend_url}?checkout=success",
        "cancel_url": payload.cancel_url or f"{settings.frontend_url}?checkout=cancelled",
        "metadata": {
            "user_id": current_user.id,
            "plan_tier": payload.plan,
        },
        "subscription_data": {
            "metadata": {
                "user_id": current_user.id,
                "plan_tier": payload.plan,
            }
        },
        "allow_promotion_codes": True,
    }
    if profile.get("stripe_customer_id"):
        session_payload["customer"] = profile["stripe_customer_id"]

    session = stripe.checkout.Session.create(**session_payload)

    return {"success": True, "data": {"checkout_url": session.url}}


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request) -> dict[str, object]:
    settings = get_settings()
    if not settings.stripe_secret_key or not settings.stripe_webhook_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stripe webhook configuration is missing.",
        )

    stripe.api_key = settings.stripe_secret_key
    payload = await request.body()
    signature = request.headers.get("stripe-signature", "")

    try:
        event = stripe.Webhook.construct_event(
            payload=payload,
            sig_header=signature,
            secret=settings.stripe_webhook_secret,
        )
    except stripe.error.SignatureVerificationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    event_type = event["type"]
    data_object: dict[str, Any] = event["data"]["object"]

    if event_type == "checkout.session.completed":
        user_id = data_object.get("metadata", {}).get("user_id")
        plan_tier = data_object.get("metadata", {}).get("plan_tier", "pro")
        if user_id:
            store.update_plan(
                user_id=user_id,
                plan_tier=plan_tier,
                stripe_customer_id=data_object.get("customer"),
                subscription_status="active",
            )
    elif event_type in {"customer.subscription.updated", "customer.subscription.deleted"}:
        metadata = data_object.get("metadata", {})
        user_id = metadata.get("user_id")
        if user_id:
            store.update_plan(
                user_id=user_id,
                plan_tier=metadata.get("plan_tier", "starter"),
                stripe_customer_id=data_object.get("customer"),
                subscription_status=data_object.get("status", "inactive"),
            )

    return {"success": True, "data": {"received": True}}

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import httpx

app = FastAPI(title="checkout-api")

# The URL where billing-service lives.
# This is the CROSS-REPO EDGE -- checkout-api depends on billing-service.
BILLING_SERVICE_URL = "http://localhost:8001"


# ---------- Request/Response models ----------
class CheckoutRequest(BaseModel):
    """What the frontend sends when a customer clicks 'Checkout'."""
    order_id: int
    amount_in_cents: int   # e.g., 5000 means $50.00


class CheckoutResponse(BaseModel):
    """What we return to the frontend (and eventually display to the user)."""
    transaction_id: int
    status: str
    amount_displayed: str  # e.g., "$50.00"


# ---------- The checkout function ----------
def process_checkout(order_id: int, amount_in_cents: int) -> dict:
    """
    Call billing-service to record the charge, then format it for display.

    CONTRACT WITH BILLING-SERVICE:
      We send amount_in_cents, and we EXPECT billing to return the amount
      in CENTS too. We then divide by 100 to display dollars.
      If billing ever changes to return DOLLARS, our display will be wrong.
    """
    # --- Cross-repo HTTP call to billing-service ---
    response = httpx.post(
        f"{BILLING_SERVICE_URL}/charge",
        json={"order_id": order_id, "amount": amount_in_cents},
        timeout=5.0,
    )

    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"billing-service error: {response.text}",
        )

    billing_result = response.json()

    # --- CONSUME billing's response (this is where the bug bites) ---
    # We EXPECT amount in CENTS here. Divide by 100 to get dollars for display.
    returned_amount = billing_result["amount"]
    amount_displayed = f"${returned_amount / 100:.2f}"

    return {
        "transaction_id": billing_result["transaction_id"],
        "status": billing_result["status"],
        "amount_displayed": amount_displayed,
    }


# ---------- The endpoint ----------
@app.post("/checkout")
def checkout_endpoint(request: CheckoutRequest):
    """POST /checkout -- called by the frontend over HTTP."""
    result = process_checkout(
        order_id=request.order_id,
        amount_in_cents=request.amount_in_cents,
    )
    return CheckoutResponse(**result)


@app.get("/health")
def health():
    return {"service": "checkout-api", "status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
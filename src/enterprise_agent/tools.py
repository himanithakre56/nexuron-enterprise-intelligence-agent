from typing import Any


class ExpenseCalculator:
    """Deterministic arithmetic. Does not decide policy or approve expenses."""
    def calculate(self, ledger_record: dict[str, Any]) -> dict[str, Any]:
        nights = int(ledger_record["nights"])
        rate = int(ledger_record["nightly_rate_INR"])
        other = int(ledger_record["other_expenses_INR"])
        return {
            "trip_id": ledger_record["trip_id"],
            "hotel_claim_INR": nights * rate,
            "other_expenses_INR": other,
            "total_claimed_INR": nights * rate + other,
            "nights": nights,
            "nightly_rate_INR": rate,
            "approval_recorded": bool(ledger_record.get("approval", False)),
        }

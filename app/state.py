from typing import TypedDict, Optional
from pydantic import BaseModel, Field

class ExtractedDetails(BaseModel):

    preferred_slot: Optional[str] = Field(
        None,
        description="Preferred slot, exactly one of: 9-11 AM, 11 AM-1 PM, 2-4 PM, 4-6 PM. Null if vague or not mentioned."
    )

    issue: Optional[str] = Field(
        None,
        description="Appliance problem in short English"
    )

    landmark: Optional[str] = Field(
        None,
        description="Address landmark near customer's home, such as near metro station"
    )  
    

    sentiment: str = Field(
        "neutral",
        description="neutral, urgent, or frustrated"
    )

    needs_human: bool = Field(
        False,
        description="True if reply is vague, unclear or requires human help"
    )

    reason: Optional[str] = Field(
        None,
        description="Why human assistance is needed"
    )


class VisitState(TypedDict, total=False):
    customer_name: str
    key_pressed: Optional[str]
    transcript: str

    status: str
    reason: str

    details: dict
    decision: str
    final_schedule: list

    needs_human: bool

"""Structured formats shared by the agents."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

Slot = Literal["09-11", "11-13", "14-16", "16-18"]


class CustomerDetails(BaseModel):
    """What the detail agent extracts from the customer's free-text replies."""
    appliance_problem: Optional[str] = Field(None, description="Problem in the customer's words")
    landmark: Optional[str] = Field(None, description="Address landmark")
    preferred_slot: Optional[Slot] = Field(None, description="Set only if the customer clearly chose one slot")
    time_certainty: Literal["exact", "vague", "none"] = "none"
    time_hint: Optional[str] = Field(None, description="The customer's own words about time")
    will_be_home: Optional[bool] = Field(None, description="False if they say they will not be home")
    wants_cancel: bool = False
    urgent: bool = Field(False, description="Burning smell, smoke, sparks, shock or gas leak")
    do_not_call: bool = False


class FaqAnswer(BaseModel):
    answerable: bool = Field(description="True only if the context directly answers the question")
    answer: str = ""


class Decision(BaseModel):
    action: Literal["keep", "move", "release", "skip"]   # what happens to the slot
    reason: str                                          # one line, always filled
    needs_human: bool = False
    urgent: bool = False
    target_slot: Optional[Slot] = None

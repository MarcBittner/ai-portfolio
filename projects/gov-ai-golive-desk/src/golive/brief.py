"""Turns what a government team said about a problem into a technical design."""

from typing import Literal

from pydantic import BaseModel, Field


class Facts(BaseModel):
    data_rule: Literal["in_country", "cloud_ok"]
    connectivity: Literal["good", "intermittent"]
    decision: Literal["entitlement", "advice"]
    languages: int = Field(ge=1, le=20)


class Choice(BaseModel):
    area: str
    choice: str
    because: str


class Brief(BaseModel):
    choices: list[Choice]
    shared_components: list[str]
    first_two_weeks: list[str]


def design(facts: Facts) -> Brief:
    local = facts.data_rule == "in_country"
    offline = facts.connectivity == "intermittent"
    decides = facts.decision == "entitlement"
    choices = [
        Choice(area="Model hosting", choice="Open-weight model on servers inside the country" if local
               else "Hosted model API behind our gateway",
               because="The government requires the data to stay in the country." if local
               else "No residency rule, and a hosted model is cheaper to run and hand over."),
        Choice(area="Delivery", choice="Offline-first web app that queues and syncs" if offline
               else "Server-rendered web app",
               because="Users lose signal for hours at a time." if offline
               else "Connections are reliable, so there is less to maintain."),
        Choice(area="The person in charge", choice="Tool drafts, a named officer decides and signs" if decides
               else "Tool advises, the user can see the source and ignore it",
               because="The output affects what a person is entitled to." if decides
               else "The output does not change anyone's rights."),
        Choice(area="Knowledge", choice="Retrieval over approved guidance only, with the source shown",
               because="Answers must be traceable to a document the ministry owns."),
        Choice(area="Languages", choice=f"Test set in each of the {facts.languages} languages before release",
               because="A pass in English says nothing about the others." if facts.languages > 1
               else "One language, one test set."),
    ]
    shared = ["retrieval service", "evaluation gate", "audit log", "model gateway"]
    if offline:
        shared.append("offline sync queue")
    plan = [
        "Sit with five users and write down the questions they really get",
        "Agree the approved documents and who keeps them current",
        "Write the test questions with the ministry, including ones the tool must refuse",
        "Put a thin version in front of one district",
    ]
    if local:
        plan.insert(2, "Confirm the in-country servers and who patches them")
    return Brief(choices=choices, shared_components=shared, first_two_weeks=plan)

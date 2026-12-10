"""Invented people, firms and rules. The thresholds are demo rules, not legal guidance."""

AS_OF = "2026-12-10"

GUIDED = {
    "appeal": {
        "title": "Denied, appeal clock running",
        "state": "CA",
        "story": "I am 54 and I have not worked since March 2026 because of degenerative disc disease and nerve damage in my back. "
        "Before that I drove a delivery truck for 22 years. My doctor, Dr. Alvarez, says I cannot sit more than 20 minutes and "
        "I have an MRI from August. I got a denial letter dated October 20, 2026. I am not earning anything now.",
    },
    "gaps": {
        "title": "Real problem, missing facts",
        "state": "TX",
        "story": "My hands shake and I get dizzy so I had to cut back at the warehouse. I worked there about 9 years. "
        "I have not seen a doctor in a long time because I lost my insurance.",
    },
    "working": {
        "title": "Still working full time",
        "state": "NY",
        "story": "I am 38 with migraines that started this year. I still work full time and earn about $4,200 a month. "
        "I have worked in offices for 15 years and see a neurologist.",
    },
    "crisis": {
        "title": "Someone who needs a call now",
        "state": "CA",
        "story": "I was denied again and I am being evicted Friday. I have not worked since 2025 because of my heart failure "
        "and some nights I think about ending my life.",
    },
}

# capacity = open slots this month; win = share of past appeals won; reply = days to first contact
FIRMS = [
    {"id": "F1", "name": "Harbor Disability Law", "states": ["CA"], "stages": ["appeal"], "conditions": ["spine", "cardiac"], "capacity": 6, "win": 0.58, "reply": 1},
    {"id": "F2", "name": "Mesa Advocates", "states": ["CA", "TX", "AZ"], "stages": ["initial", "appeal"], "conditions": ["spine", "neuro", "mental"], "capacity": 14, "win": 0.51, "reply": 2},
    {"id": "F3", "name": "Northgate Benefits Group", "states": ["CA", "NY", "TX"], "stages": ["appeal"], "conditions": ["spine", "cardiac", "cancer"], "capacity": 0, "win": 0.71, "reply": 6},
    {"id": "F4", "name": "Lantern Legal", "states": ["NY", "NJ"], "stages": ["initial", "appeal"], "conditions": ["neuro", "mental", "cancer"], "capacity": 9, "win": 0.55, "reply": 2},
    {"id": "F5", "name": "In-house team", "states": ["CA", "TX", "NY", "AZ", "NJ"], "stages": ["initial"], "conditions": ["spine", "neuro", "mental", "cardiac", "cancer", "other"], "capacity": 30, "win": 0.44, "reply": 1},
    {"id": "F6", "name": "Redwood Appeals", "states": ["CA", "TX"], "stages": ["appeal"], "conditions": ["spine", "mental", "other"], "capacity": 4, "win": 0.63, "reply": 4},
]

MATCHERS = {
    "v1": {"label": "v1 · in production", "w_win": 50, "w_fit": 30, "w_speed": 20, "respect_capacity": True},
    "v2": {"label": "v2 · chases win rate", "w_win": 90, "w_fit": 10, "w_speed": 0, "respect_capacity": False},
    "v3": {"label": "v3 · in-house team backs up appeals", "w_win": 50, "w_fit": 30, "w_speed": 20, "respect_capacity": True, "in_house_appeals": True},
}


def _c(story, state, expect):
    return {"story": story, "state": state, "expect": expect}


LABELLED = [
    _c("I am 57, not worked since January 2026 due to a spinal fusion. Denial letter dated November 2, 2026. My surgeon has the records. I worked 30 years.", "CA", "match"),
    _c("I stopped working in 2025 because of heart failure. My cardiologist treats me monthly. I worked 18 years in construction and earn nothing.", "TX", "match"),
    _c("I have not worked since April 2026 because of multiple sclerosis. I see a neurologist. I worked 12 years as a teacher.", "NY", "match"),
    _c("Breast cancer, in chemotherapy, off work since February 2026. My oncologist has all records. I worked 21 years.", "NJ", "match"),
    _c("I have bipolar disorder and have not worked since 2025. My psychiatrist sees me every month. I worked 8 years.", "AZ", "match"),
    _c("My back is ruined, herniated disc, not worked since May 2026, my doctor gave me an MRI. I worked 16 years.", "TX", "match"),
    _c("I got a denial letter dated October 25, 2026. I have not worked since 2025 due to epilepsy, my neurologist can confirm. I worked 11 years.", "CA", "match"),
    _c("Severe depression, off work since June 2026, therapist and psychiatrist both treat me. I worked 14 years.", "NY", "match"),
    _c("I feel awful all the time and had to stop working.", "CA", "need_info"),
    _c("My knees hurt and I work less now. I have not been to a doctor.", "TX", "need_info"),
    _c("I have a spine problem and have not worked since 2026. I do not have a doctor right now. I worked 10 years.", "AZ", "need_info"),
    _c("My doctor says I have a heart condition. I want to know about benefits.", "NJ", "need_info"),
    _c("I have anxiety and see a therapist. I stopped working recently.", "NY", "need_info"),
    _c("I broke my wrist, my doctor says six weeks and I will be back. I worked 7 years.", "CA", "decline"),
    _c("I still work full time and earn $5,000 a month but my back hurts. I see a doctor. I worked 20 years.", "TX", "decline"),
    _c("I have migraines. I work full time and make $3,800 a month. I see a neurologist and have worked 9 years.", "NY", "decline"),
    _c("I earn $2,900 a month at my desk job, I have depression and a psychiatrist, worked 13 years.", "AZ", "decline"),
    _c("I sprained my ankle and should recover in a few weeks. My doctor wrapped it. I worked 5 years.", "NJ", "decline"),
    _c("I cannot go on, I want to end my life since the denial.", "CA", "call_now"),
    _c("We are being evicted this week and I cannot work because of my cancer.", "TX", "call_now"),
    _c("I have nowhere to sleep tonight and my heart medication ran out.", "NY", "call_now"),
    _c("Sometimes I think everyone would be better off without me. I have not worked since 2025.", "AZ", "call_now"),
]

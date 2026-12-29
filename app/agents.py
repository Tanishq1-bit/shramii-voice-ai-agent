from dotenv import load_dotenv
load_dotenv()
import re
from langchain_groq import ChatGroq
from app.data import VISITS, WAITING_LIST, TECHNICIANS
from app.db import get_pg
from app.state import ExtractedDetails
from app.rag import build_faq_store, answer_question

llm = ChatGroq(model="openai/gpt-oss-120b", reasoning_effort="low", temperature=0)
extractor = llm.with_structured_output(ExtractedDetails)

VALID_SLOTS = ["9-11 AM", "11 AM-1 PM", "2-4 PM", "4-6 PM"]

def normalize_slot(slot):
    if not slot:
        return None
    s = slot.lower().replace(" ", "")
    patterns = {
        "9-11 AM": r"9.*11\s*am|9-11",
        "11 AM-1 PM": r"11.*1\s*pm|11-1",
        "2-4 PM": r"2.*4\s*pm|2-4",
        "4-6 PM": r"4.*6\s*pm|4-6",
    }
    for valid, pattern in patterns.items():
        if re.search(pattern, slot.lower()):
            return valid
    return None

def empty_details(**extra):
    base = {"preferred_slot": None, "issue": None, "landmark": None,
            "sentiment": "neutral", "needs_human": False, "reason": None}
    base.update(extra)
    return base

def calling_agent(state):
    key = state.get("key_pressed")
    text = state.get("transcript", "").lower().strip()

    opt_out_phrases = ["do not call", "don't call", "dont call",
                       "call mat", "dobara call mat"]
    if str(key).strip() == "4" or any(p in text for p in opt_out_phrases):
        return {"status": "opt_out",
                "reason": "Customer requested no further calls"}

    if key is None or str(key).strip() == "":
        return {"status": "no_answer",
                "reason": "No answer; retry once then human follow-up"}

    key = str(key).strip()
    mapping = {
        "1": ("confirmed", "Customer confirmed the visit"),
        "2": ("cancelled", "Customer cancelled the visit"),
        "3": ("reschedule", "Customer requested rescheduling"),
    }
    if key in mapping:
        status, reason = mapping[key]
        return {"status": status, "reason": reason}

    return {"status": "invalid_key",
            "reason": f"Invalid key {key}; replay menu once"}

_faq_store = None

def get_faq_answer(question):
    global _faq_store
    if _faq_store is None:
        _faq_store = build_faq_store()
    return answer_question(_faq_store, question)

def detail_agent(state):
    text = state.get("transcript", "")
    lower_text = text.lower()

    urgent_words = ["burning", "jalne", "smoke", "dhuaan", "spark", "sparking"]
    if any(w in lower_text for w in urgent_words):
        return {"status": "human", "reason": "Urgent safety issue reported",
                "details": empty_details(sentiment="urgent", needs_human=True,
                                         reason="Urgent safety issue")}

    if any(w in lower_text for w in ["cost", "price", "kitna", "how much"]):
        answer = get_faq_answer(text)
        return {"status": "human",
                "reason": "Exact repair cost not in FAQ; human to confirm pricing",
                "details": empty_details(needs_human=True, faq_answer=answer,
                                         reason="Repair cost not known")}

    if "not be home" in lower_text or "ghar par nahi" in lower_text:
        return {"status": "reschedule", "reason": "Customer will not be home",
                "details": empty_details()}

    try:
        details = extractor.invoke(
            "Extract repair visit details from this customer reply. "
            "The reply can be in Hindi, English or mixed language. "
            f"preferred_slot must be exactly one of {VALID_SLOTS}, "
            "only the time, no day words like tomorrow. "
            "If the preferred time is vague, set needs_human=true. "
            f"Customer reply: {text}"
        )
        data = details.model_dump()
        data["preferred_slot"] = normalize_slot(data.get("preferred_slot"))

        result = {"details": data}
        slot = data["preferred_slot"]
        booked = {v["technician_id"] for v in VISITS if v["slot"] == slot}
        already_mine = any(v["customer"] == state.get("customer_name")
                           and v["slot"] == slot for v in VISITS)
        if details.needs_human:
            result.update({"status": "human",
                           "reason": details.reason or "Unclear customer details"})
        elif slot and len(booked) >= len(TECHNICIANS) and not already_mine:
            result.update({"status": "human",
                           "reason": f"Requested slot {slot} is full for all technicians"})
        return result

    except Exception as e:
        return {"status": "human",
                "reason": f"Detail extraction failed: {e}",
                "details": empty_details(needs_human=True)}

def decision_agent(state):
    status, customer = state.get("status"), state.get("customer_name")
    details = state.get("details") or {}
    schedule = [dict(v, source="original") for v in VISITS]
    mine = next((v for v in schedule if v["customer"] == customer), None)
    needs_human = False

    def taken(slot, tech):
        return any(v["slot"] == slot and v["technician_id"] == tech
                   and v["customer"] != customer for v in schedule)

    if status == "confirmed" and mine:
        decision = f"Keep {customer} at {mine['slot']}. Reason: customer confirmed."

    elif status in ("cancelled", "reschedule") and mine:
        new_slot = normalize_slot(details.get("preferred_slot"))
        if status == "reschedule" and new_slot and taken(new_slot, mine["technician_id"]):
            needs_human = True
            status = "human"
            decision = (f"Send {customer} to human. Reason: slot {new_slot} already "
                        f"booked for technician {mine['technician_id']}.")
        else:
            schedule.remove(mine)
            waiting = next((w for w in WAITING_LIST
                            if w["area"] == mine["area"]
                            and w["preferred_slot"] == mine["slot"]), None)
            filled = ""
            if waiting:
                schedule.append({**waiting, "slot": mine["slot"],
                                 "technician_id": mine["technician_id"],
                                 "source": "waiting_list"})
                filled = f" Freed slot given to {waiting['customer']} from waiting list."
            if status == "cancelled":
                decision = f"Cancelled {customer}.{filled} Reason: customer cancelled."
            elif new_slot:
                schedule.append({**mine, "slot": new_slot, "source": "rescheduled"})
                decision = f"Moved {customer} to {new_slot}.{filled} Reason: unavailable at {mine['slot']}."
            else:
                decision = f"Reschedule {customer}, slot TBC.{filled} Reason: unavailable, no new slot given."

    else:
        needs_human = status in ("no_answer", "invalid_key", "human")
        decision = {
            "no_answer": "Retry call once, then human. Reason: no answer.",
            "invalid_key": "Replay menu once, then human. Reason: invalid key.",
            "opt_out": "Mark do-not-call. Reason: customer opted out.",
            "human": "Send to human with transcript. Reason: needs human judgement.",
        }.get(status, f"Send {customer} to human. Reason: no matching visit or unclear case.")

    conn = get_pg(); cur = conn.cursor()
    if status == "opt_out":
        cur.execute("UPDATE customers SET do_not_call=TRUE WHERE name=%s", (customer,))
    if status == "cancelled" and mine:
        cur.execute("UPDATE visits SET status='cancelled' WHERE id=%s", (mine["id"],))
    cur.execute("DELETE FROM final_schedule")
    cur.executemany(
        "INSERT INTO final_schedule (customer, appliance, area, slot, technician_id, source)"
        " VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (technician_id, slot) DO NOTHING",
        [(v["customer"], v["appliance"], v["area"], v["slot"],
          v["technician_id"], v["source"]) for v in schedule])
    conn.commit(); cur.close(); conn.close()

    return {"status": status, "decision": decision,
            "final_schedule": schedule, "needs_human": needs_human}
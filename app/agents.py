from dotenv import load_dotenv
load_dotenv() 
from langchain_groq import ChatGroq
from app.data import VISITS, WAITING_LIST
from app.db import get_pg
from app.state import ExtractedDetails
from app.rag import build_faq_store, answer_question


llm = ChatGroq(model="openai/gpt-oss-120b", reasoning_effort="low", temperature=0)
extractor = llm.with_structured_output(ExtractedDetails)

FULL_SLOTS = {"9-11 AM"}  


def calling_agent(state):

    key = state.get("key_pressed")
    text = state.get("transcript", "").lower().strip()

    # Customer requested no further calls
    opt_out_phrases = [
        "do not call",
        "don't call",
        "dont call",
        "call mat",
        "dobara call mat"
    ]

    if any(phrase in text for phrase in opt_out_phrases):
        return {
            "status": "opt_out",
            "reason": "Customer requested no further calls"
        }

    # No answer
    if key is None or str(key).strip() == "":
        return {
            "status": "no_answer",
            "reason": "No answer; retry once then human follow-up"
        }

    key = str(key).strip()

    if key == "1":
        return {
            "status": "confirmed",
            "reason": "Customer confirmed the visit"
        }

    elif key == "2":
        return {
            "status": "cancelled",
            "reason": "Customer cancelled the visit"
        }

    elif key == "3":
        return {
            "status": "reschedule",
            "reason": "Customer requested rescheduling"
        }

    else:
        return {
            "status": "invalid_key",
            "reason": f"Invalid key {key}; replay menu once"
        }

_faq_store = None

def get_faq_answer(question):
    global _faq_store
    if _faq_store is None:
        _faq_store = build_faq_store()
    return answer_question(_faq_store, question)

def detail_agent(state):

    text = state.get("transcript", "")
    lower_text = text.lower()

    # Urgent safety issue
    urgent_words = [
        "burning",
        "jalne",
        "smoke",
        "dhuaan",
        "spark",
        "sparking"
    ]
        
    if any(w in lower_text for w in ["cost", "price", "kitna", "how much"]):
        answer = get_faq_answer(text)
        return {
            "status": "human",
            "reason": "Exact repair cost not in FAQ; human to confirm pricing",
            "details": {
                "needs_human": True,
                "faq_answer": answer
            }
        }

    if any(word in lower_text for word in urgent_words):
        return {
            "status": "human",
            "reason": "Urgent safety issue reported",
            "details": {
                "sentiment": "urgent",
                "needs_human": True
            }
        }

    # Customer unavailable
    if (
        "not be home" in lower_text
        or "ghar par nahi" in lower_text
    ):
        return {
            "status": "reschedule",
            "reason": "Customer will not be home"
        }

    
    try:

        details = extractor.invoke(
            "Extract repair visit details from this customer reply. "
            "The reply can be in Hindi, English or mixed language. "
            "If the preferred time is vague, set needs_human=true. "
            f"Customer reply: {text}"
        )

        result = {
            "details": details.model_dump()
        }

        if details.needs_human:

            result.update({
                "status": "human",
                "reason": details.reason or "Unclear customer details"
            })

        elif details.preferred_slot in FULL_SLOTS:

            result.update({
                "status": "human",
                "reason": "Requested slot is already full"
            })

        return result

    except Exception as e:

        return {
            "status": "human",
            "reason": f"Detail extraction failed: {str(e)}",
            "details": {
                "needs_human": True
            }
        }

def decision_agent(state):
    status = state.get("status")
    customer = state.get("customer_name")
    details = state.get("details") or {}

    # Start from tomorrow's original 10 visits
    schedule = [dict(v, source="original") for v in VISITS]
    mine = next((v for v in schedule if v["customer"] == customer), None)
    decision = "Send case to human agent"

    if status == "confirmed":
        decision = f"Keep {customer} in tomorrow schedule at {mine['slot']}"

    elif status in ("cancelled", "reschedule") and mine:
        schedule.remove(mine)
        freed_slot, tech, area = mine["slot"], mine["technician_id"], mine["area"]

        # Offer the freed slot to the first matching waiting customer
        waiting = next((w for w in WAITING_LIST
                        if w["area"] == area and w["preferred_slot"] == freed_slot), None)
        filled = ""
        if waiting:
            schedule.append({**waiting, "customer": waiting["customer"],
                             "slot": freed_slot, "technician_id": tech,
                             "source": "waiting_list"})
            filled = f" Freed {freed_slot} slot given to {waiting['customer']} from waiting list."

        if status == "cancelled":
            decision = f"Cancelled {customer}." + filled
        else:
            new_slot = details.get("preferred_slot") or "new slot"
            schedule.append({**mine, "slot": new_slot, "source": "rescheduled"})
            decision = f"Moved {customer} to {new_slot}." + filled

    elif status == "no_answer":
        decision = "Retry call once, then human follow-up"
    elif status == "invalid_key":
        decision = "Replay menu once, then human follow-up"
    elif status == "opt_out":
        decision = "Mark do-not-call and remove from calling list"
    elif status == "human":
        decision = "Send case to human agent with transcript"

    
    conn = get_pg()
    cur = conn.cursor()
    cur.execute("DELETE FROM final_schedule")
    for v in schedule:
        cur.execute(
            """INSERT INTO final_schedule
               (customer, appliance, area, slot, technician_id, source)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            (v["customer"], v["appliance"], v["area"],
             v["slot"], v["technician_id"], v["source"]))
    conn.commit()
    cur.close()
    conn.close()

    return {"decision": decision, "final_schedule": schedule}
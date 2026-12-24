"""Plain words for the names the database uses, and two small helpers for showing things safely.

Complaint and reply text is written by strangers. It is shown only with st.text, st.text_area or
st.dataframe, which never turn it into HTML, links or images.
"""
import streamlit as st

import client

STATUS = {"open": "Not approved yet", "no_draft": "No draft yet", "pending": "Waiting for a decision",
          "approved": "Approved", "rejected": "Rejected"}
URGENCY = {"high": "High", "medium": "Medium", "low": "Low"}
PROVIDER = {"baseline": "Template (free, instant)", "ollama": "Local AI (free, slow)", "claude": "Claude (paid)"}
FLAGS = {
    "possible_prompt_injection": "The complaint seems to give orders to the AI. It was not shown to the AI. "
                                 "Read it with care.",
    "no_matching_policy": "No policy fits this complaint, so the draft is only a general answer.",
    "ai_not_available_template_used": "The AI was not available, so the free template was used.",
    "ai_reply_refused_template_used": "The AI reply broke a safety rule, so the free template was used.",
}
PROBLEMS = {
    "promises_money": "It may promise money, a refund or a result.",
    "gives_an_amount": "It names an amount.",
    "admits_liability": "It may admit that the bank was at fault.",
    "claims_an_action": "It says that something was already done.",
    "asks_for_secrets": "It mentions passwords, PINs or card numbers.",
    "has_a_link": "It has a link.",
    "has_an_email": "It has an email address.",
    "has_a_phone_number": "It has a phone number.",
    "has_code_or_html": "It has code in it.",
    "talks_about_the_ai": "It talks about the AI or its instructions.",
    "cites_an_unknown_policy": "It names a policy that was not found.",
    "has_an_unknown_number": "It has a number that is not in any policy.",
    "has_the_wrong_shape": "The AI answer was not complete.",
    "is_too_long": "It is too long.",
}


def nice(name: str | None) -> str:
    """fraud_or_scam -> Fraud or scam"""
    return name.replace("_", " ").capitalize() if name else "No AI label yet"


def load(method: str, path: str, **options):
    """Ask the API. If that fails, show a clear message and stop drawing this page."""
    try:
        return client.call(method, path, **options)
    except client.ApiError as error:
        st.error(str(error), icon=":material/error:")
        if st.button("Try again"):
            st.rerun()
        st.stop()


def show_notice() -> None:
    """Show a message that was saved just before the page was drawn again."""
    if "notice" in st.session_state:
        st.success(st.session_state.pop("notice"), icon=":material/check_circle:")

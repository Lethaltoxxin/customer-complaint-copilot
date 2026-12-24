"""One complaint: read it, check the draft reply, then approve or reject it."""
import streamlit as st

import client
from words import FLAGS, PROBLEMS, PROVIDER, STATUS, URGENCY, load, nice

st.title("Complaint")
if "complaint_id" not in st.session_state:
    st.info("Open a complaint from the review queue first.", icon=":material/inbox:")
    if st.button("Go to the review queue"):
        st.switch_page("screens/queue.py")
    st.stop()

item = load("GET", f"/complaints/{st.session_state['complaint_id']}")
draft = item["drafts"][0] if item["drafts"] else None


def act(message: str, method: str, path: str, **options):
    """Do one thing through the API, then draw the page again. Returns the error if it failed."""
    try:
        client.call(method, path, **options)
    except client.ApiError as error:
        return error
    st.session_state.pop("open_draft", None)
    st.session_state["notice"] = message
    st.rerun()


def warn_if_someone_was_faster():
    """The page is loaded again on every click, so tell the person if the draft was decided meanwhile."""
    before = st.session_state.pop("open_draft", None)
    if any(old["draft_id"] == before and old["status"] != "pending" for old in item["drafts"]):
        st.error("Someone has already decided on this draft while you had it open. Your changes were not saved.")


def show_complaint():
    st.subheader("What the customer wrote")
    st.text(f"Complaint {item['complaint_id']} · {item['received']} · {item['state']}\n"
            f"{item['company']}\n{item['product']} · {item['issue']}")
    if item["topic"]:
        st.text(f"AI label: {nice(item['topic'])} · urgency: {URGENCY[item['urgency']].lower()} · "
                f"{item['confidence']:.0%} sure")
        if item["reason"]:
            st.text(f"Reason: {item['reason']}")
    else:
        st.caption("This complaint has no AI label yet.")
    with st.container(border=True, height=420):
        st.text(item["narrative"])
    st.caption("XXXX marks a private detail that was removed before the data was published.")


def show_new_draft():
    st.write("Make a draft reply. It is based on the made-up policies in this project.")
    provider = st.selectbox("Written by", list(PROVIDER), format_func=PROVIDER.get)
    if st.button("Make a draft", type="primary", icon=":material/edit_note:"):
        with st.spinner("Writing a draft..."):
            error = act("The draft is ready. Please check it.", "POST", f"/complaints/{item['complaint_id']}/drafts",
                        json={"provider": provider}, timeout=60 if provider == "baseline" else 1000)
        st.error(str(error))


def show_flags():
    reasons = [PROBLEMS[flag] for flag in draft["safety_flags"] if flag in PROBLEMS]
    for flag in draft["safety_flags"]:
        if flag in FLAGS:
            extra = f" {' '.join(reasons)}" if flag == "ai_reply_refused_template_used" else ""
            st.warning(FLAGS[flag] + extra, icon=":material/warning:")


def show_policies():
    for policy in draft["policies"]:
        with st.expander(f"Policy used: {policy['policy_id']} {policy['title']}"):
            st.text(policy["text"])


def show_decision():
    draft_id = draft["draft_id"]
    text = st.text_area("Draft reply (you can edit it)", draft["draft_text"], height=420, max_chars=5000,
                        key=f"text-{draft_id}")
    warned = st.session_state.get(f"warnings-{draft_id}", [])
    sure = False
    if warned:
        st.warning("Please check your edit:\n" + "\n".join(f"- {PROBLEMS[name]}" for name in warned))
        sure = st.checkbox("I have checked this and I am allowed to write it")
    if st.button("Approve and save", type="primary", icon=":material/check:", width="stretch"):
        changed = None if text == draft["draft_text"] else text
        error = act("Approved and saved. Nothing was sent.", "POST", f"/drafts/{draft_id}/approve",
                    json={"text": changed, "accept_warnings": sure})
        if error.warnings:
            st.session_state[f"warnings-{draft_id}"] = error.warnings
            st.rerun()
        st.error(str(error))
    with st.form("reject", border=True):
        note = st.text_area("Why is this draft not good enough?", max_chars=500, height=80)
        if st.form_submit_button("Reject", icon=":material/close:"):
            if note.strip():
                st.error(str(act("Rejected. You can now make a new draft.", "POST", f"/drafts/{draft_id}/reject",
                                 json={"note": note})))
            else:
                st.error("Please write a short reason first.")


def show_result(old: dict):
    st.text(f"{STATUS[old['status']]} by {old['reviewed_by']} on {old['reviewed_at'].replace('T', ' ')}")
    if old["review_note"]:
        st.text(f"Reason: {old['review_note']}")
    with st.container(border=True):
        st.text(old["final_text"] or old["draft_text"])


left, right = st.columns(2, gap="large")
with left:
    show_complaint()
with right:
    st.subheader("Reply")
    st.info("Every draft needs a person. Approving only saves the text: nothing is sent.",
            icon=":material/verified_user:")
    warn_if_someone_was_faster()
    if draft is None:
        show_new_draft()
    else:
        show_flags()
        if draft["status"] == "pending":
            st.session_state["open_draft"] = draft["draft_id"]
            show_decision()
        else:
            show_result(draft)
        show_policies()
        if draft["status"] == "rejected":
            show_new_draft()
        for old in item["drafts"][1:]:
            with st.expander(f"Earlier draft {old['draft_id']}"):
                show_result(old)

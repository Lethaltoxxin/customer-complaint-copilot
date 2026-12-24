"""Label the shared list of 200 complaints by hand. These answers are used to measure how often the AI is right."""
import streamlit as st

import client
from words import URGENCY, load, nice

# The same rules as in copilot/ai/label_sheet.py, so that labels from both places mean the same.
URGENCY_HELP = {
    "high": "May soon lose home, car, wages or access to money, has a medical need, or fraud is still going on",
    "medium": "Real harm that is not immediate: past fraud, a lawsuit, harassment, money hardship",
    "low": "Everything else",
}

st.title("Label by hand")
st.write("Read the complaint, then choose the main topic and how urgent it is. "
         "The AI's own label is hidden, so that it cannot change your mind.")
lists = client.choices() if "choices" in st.session_state else load("GET", "/choices")
st.session_state["choices"] = lists

number = st.session_state.get("label_number")  # None = the first one without a label
item = load("GET", "/labeling", params={"number": number} if number else {})
st.progress(item["done"] / item["total"], text=f"{item['done']} of {item['total']} done")
if item["done"] == item["total"]:
    st.success("All done. Thank you! You can still go back and change a label.", icon=":material/check_circle:")


def go(to: int | None):
    st.session_state["label_number"] = to


reading, choosing = st.columns([1.6, 1], gap="large")
with reading:
    st.subheader(f"Complaint {item['number']} of {item['total']}")
    with st.container(border=True, height=520):
        st.text(item["narrative"])
    back, _, forward = st.columns([1, 1, 1])
    back.button("Previous", on_click=go, args=(item["number"] - 1,), disabled=item["number"] == 1, width="stretch")
    forward.button("Skip", on_click=go, args=(item["number"] + 1,), disabled=item["number"] == item["total"],
                   width="stretch")

with choosing, st.form(f"label-{item['complaint_id']}", border=False):
    mine = item["my_label"] or {}
    topics, urgencies = list(lists["topics"]), lists["urgencies"]
    topic = st.radio("Main topic", topics, format_func=nice, captions=list(lists["topics"].values()),
                     index=topics.index(mine["topic"]) if mine else None)
    urgency = st.radio("Urgency", urgencies, format_func=URGENCY.get,
                       captions=[URGENCY_HELP[name] for name in urgencies],
                       index=urgencies.index(mine["urgency"]) if mine else None)
    if st.form_submit_button("Save and go on", type="primary", width="stretch"):
        if not topic or not urgency:
            st.error("Please choose a topic and an urgency.")
        else:
            load("PUT", f"/labels/{item['complaint_id']}", json={"topic": topic, "urgency": urgency})
            go(None)
            st.rerun()

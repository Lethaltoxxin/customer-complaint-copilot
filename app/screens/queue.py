"""The list of complaints, most urgent first."""
import streamlit as st

import client
from words import STATUS, URGENCY, load, nice

PAGE_SIZE = 10

st.title("Review queue")
lists = client.choices() if "choices" in st.session_state else load("GET", "/choices")
st.session_state["choices"] = lists


def first_page():
    st.session_state["queue_page"] = 1


columns = st.columns([1.3, 1.5, 1, 1.5, 1.3])
status = columns[0].selectbox("Status", list(STATUS), format_func=STATUS.get, on_change=first_page, key="queue_status")
topic = columns[1].selectbox("Topic", list(lists["topics"]), index=None, format_func=nice,
                             placeholder="All topics", on_change=first_page, key="queue_topic")
urgency = columns[2].selectbox("Urgency", lists["urgencies"], index=None, format_func=URGENCY.get,
                               placeholder="All", on_change=first_page, key="queue_urgency")
product = columns[3].selectbox("Product", lists["products"], index=None, placeholder="All products",
                               on_change=first_page, key="queue_product")
text = columns[4].text_input("Words in the complaint", max_chars=100, on_change=first_page, key="queue_text")

page = st.session_state.setdefault("queue_page", 1)
wanted = {"status": status, "topic": topic, "urgency": urgency, "product": product, "text": text.strip(),
          "page": page, "page_size": PAGE_SIZE}
found = load("GET", "/complaints", params={key: value for key, value in wanted.items() if value})

if not found["total"]:
    st.info("No complaints match these filters. Try removing one.", icon=":material/search_off:")
    st.stop()

last_page = -(-found["total"] // PAGE_SIZE)
st.caption(f"{found['total']:,} complaints, most urgent first. Page {page:,} of {last_page:,}.")

for item in found["items"]:
    with st.container(border=True):
        facts, words, action = st.columns([1.5, 4, 0.8], vertical_alignment="center")
        urgent = URGENCY.get(item["urgency"], "Not known")
        facts.text(f"{nice(item['topic'])}\nUrgency: {urgent}\n{STATUS[item['status']]}")
        words.text(f"{item['company']} · {item['product']} · {item['received']}\n"
                   f"{' '.join(item['start_of_text'].split())}…")
        if action.button("Open", key=f"open-{item['complaint_id']}", width="stretch",
                         help=f"Open complaint {item['complaint_id']}"):
            st.session_state["complaint_id"] = item["complaint_id"]
            st.switch_page("screens/complaint.py")


def move(step: int):
    st.session_state["queue_page"] += step


back, _, forward = st.columns([1, 4, 1])
back.button("Previous page", on_click=move, args=(-1,), disabled=page <= 1, width="stretch")
forward.button("Next page", on_click=move, args=(1,), disabled=page >= last_page, width="stretch")

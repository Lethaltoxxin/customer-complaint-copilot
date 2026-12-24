"""The app people use. Run:  streamlit run app/Home.py

The other pages are in "screens", not in "pages": Streamlit opens files in a folder called "pages"
by itself, and that would skip the login check in this file.
"""
import streamlit as st

import client
from words import show_notice

st.set_page_config(page_title="Complaint Copilot", page_icon=":material/forum:", layout="wide")


def login_page():
    _, middle, _ = st.columns([1, 1.4, 1])
    with middle:
        st.title("Complaint Copilot")
        st.write("Log in to read complaints, check draft replies and decide.")
        if "notice" in st.session_state:
            st.info(st.session_state.pop("notice"))
        with st.form("login"):
            username = st.text_input("Username", max_chars=50, autocomplete="username")
            password = st.text_input("Password", type="password", max_chars=200, autocomplete="current-password")
            pressed = st.form_submit_button("Log in", type="primary", width="stretch")
        if pressed:
            try:
                client.log_in(username.strip(), password)
            except client.ApiError as error:
                st.error(str(error) if error.status != 422 else "Please fill in your username and password.")
            else:
                st.rerun()
        st.caption("A demo with public complaints and a made-up bank. Nothing is ever sent to a customer.")


pages = [
    st.Page("screens/queue.py", title="Review queue", icon=":material/inbox:", default=True),
    st.Page("screens/complaint.py", title="Complaint", icon=":material/description:"),
    st.Page("screens/labeling.py", title="Label by hand", icon=":material/label:"),
]
manager_page = st.Page("screens/manager.py", title="Manager", icon=":material/monitoring:")

if "token" not in st.session_state:
    # The pages are named here, so that a link to one of them is known, but only the login is shown.
    st.navigation([*pages, manager_page], position="hidden")
    login_page()
    st.stop()

if st.session_state["role"] == "manager":  # only hides the link: the API checks the role as well
    pages.append(manager_page)
page = st.navigation(pages)

# Streamlit forgets a filter when its page is closed. Setting it to itself makes it stay.
for key in ("queue_status", "queue_topic", "queue_urgency", "queue_product", "queue_text"):
    if key in st.session_state:
        st.session_state[key] = st.session_state[key]

with st.sidebar:
    st.text(f"Logged in as {st.session_state['username']} ({st.session_state['role']})")
    if st.button("Log out", icon=":material/logout:", width="stretch"):
        client.log_out()
        st.rerun()
    st.caption("Nothing is ever sent to a customer. Approving a reply only saves it.")

show_notice()
page.run()

"""Numbers for managers: how much comes in, how good the drafts are, and is anything wrong."""
import altair as alt
import pandas as pd
import streamlit as st

from words import load, nice

BLUE, INK, GRID = "#257de0", "#666666", "#e7e7e7"

st.title("Manager")
numbers = load("GET", "/metrics")
spikes = load("GET", "/spikes")
replies, system = numbers["replies"], numbers["system"]


def tidy(chart):
    return (chart.configure_view(strokeWidth=0)
            .configure_axis(labelColor=INK, titleColor=INK, gridColor=GRID, domainColor="#c2c2c2",
                            ticks=False, labelPadding=6, labelLimit=240))


st.subheader("Draft replies")
tiles = st.columns(5)
rate = replies["approval_rate"]
tiles[0].metric("Approval rate", "None yet" if rate is None else f"{rate:.0%}",
                help="Approved drafts out of all drafts that were approved or rejected")
tiles[1].metric("Waiting", f"{replies['pending']:,.0f}")
tiles[2].metric("Approved", f"{replies['approved']:,.0f}",
                help=f"{replies['approved_after_edit']:,.0f} of them were edited first")
tiles[3].metric("Rejected", f"{replies['rejected']:,.0f}")
tiles[4].metric("With a safety note", f"{replies['flagged']:,.0f}")

st.caption(f"The rate is based on {replies['approved'] + replies['rejected']:,.0f} decisions so far. "
           "With only a few, it says little.")

st.subheader("Complaints received each week")
weekly = pd.DataFrame(numbers["weekly"])
if weekly.empty:
    st.info("There are no complaints yet.")
else:
    # The dates become plain words, so that every bar has its own label right below it.
    weekly["week"] = pd.to_datetime(weekly["week_start"]).dt.strftime("%d %b")
    full = weekly[weekly["is_full_week"] == 1]
    st.altair_chart(tidy(alt.Chart(full).mark_bar(color=BLUE, size=22, cornerRadiusEnd=4).encode(
        x=alt.X("week:N", sort=None, title="Week starting (Monday)", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("complaints:Q", title="Complaints"),
        tooltip=[alt.Tooltip("week:N", title="Week starting"),
                 alt.Tooltip("complaints:Q", title="Complaints", format=",")],
    ).properties(height=260)), width="stretch")
    st.caption(f"{numbers['complaints']:,} complaints in total. Only full weeks are drawn, "
               "because a part of a week would look like a drop. The newest weeks can still grow, "
               "because the public data arrives with a delay.")
    with st.expander("Show as a table"):
        st.dataframe(weekly[["week_start", "complaints"]].rename(columns=nice), hide_index=True)

st.subheader("What people complain about")
topics = pd.DataFrame(numbers["topics"])
if topics.empty:
    st.info("No complaint has an AI label yet.", icon=":material/label_off:")
else:
    topics["topic"] = topics["topic"].map(nice)
    base = alt.Chart(topics).encode(
        y=alt.Y("topic:N", sort="-x", title=None),
        x=alt.X("complaints:Q", title=None, axis=None),
        tooltip=[alt.Tooltip("topic:N", title="Topic"), alt.Tooltip("complaints:Q", title="Complaints", format=",")])
    st.altair_chart(tidy((base.mark_bar(color=BLUE, size=16, cornerRadiusEnd=4)
                          + base.mark_text(align="left", dx=6, color=INK).encode(
                              text=alt.Text("complaints:Q", format=","))).properties(height=30 * len(topics))),
                    width="stretch")
    st.caption("Counted by AI label, so some are wrong. "
               f"People have labeled {numbers['human_labels']:,} complaints by hand to check it.")

st.subheader("Sudden rises")
if not spikes:
    st.info("No sudden rise was found.", icon=":material/trending_flat:")
else:
    st.dataframe(pd.DataFrame([{
        "Day": spike["alert_date"], "Topic": nice(spike["topic"]), "Complaints": spike["observed"],
        "Normal": spike["expected"], "Copied letters": spike["copied_share"] * 100,
    } for spike in spikes]), hide_index=True, width="stretch", column_config={
        "Normal": st.column_config.NumberColumn(format="%.1f", help="What we would expect on a normal day"),
        "Copied letters": st.column_config.NumberColumn(
            format="%.0f%%", help="A high share can mean one letter sent by many people, not a new problem")})

st.subheader("AI cost and system health")
if system is None:
    st.warning("These numbers could not be loaded.", icon=":material/warning:")
    st.stop()
ai, slow = system["ai_total"], system["ai_p95_latency_ms"]
tiles = st.columns(4)
tiles[0].metric("AI cost so far", f"₹{ai['cost_inr']:,.2f}")
tiles[1].metric("AI calls", f"{ai['calls']:,}")
tiles[2].metric("Failed AI calls", f"{ai['errors']:,}")
tiles[3].metric("AI speed", "No calls yet" if slow is None else f"{slow / 1000:,.1f} s",
                help="95 of every 100 calls were at least this fast")

for title, name, empty in (("Recent errors", "recent_errors", "No errors. All good."),
                           ("Last pipeline runs", "last_runs", "The pipeline has not run yet."),
                           ("Failed data checks", "failed_checks", "No data check has failed.")):
    with st.expander(f"{title} ({len(system[name])})"):
        if system[name]:
            st.dataframe(pd.DataFrame(system[name]).rename(columns=nice), hide_index=True, width="stretch")
        else:
            st.write(empty)

"""Player-only Streamlit entry point for the local Same Firm demo."""

import sqlite3

import streamlit as st

from same_firm.catalog import DECISIONS, PAIRS, REASONS, TUTORIAL, TUTORIAL_EXPLANATION
from same_firm.store import Store


def show_evidence(pair):
    for column, record in zip(st.columns(2), (pair.left, pair.right)):
        with column, st.container(border=True):
            st.subheader(record.name)
            st.text(f"Legal form: {record.kind}")
            st.text(f"Registry: {record.registry}")
            st.text(f"Domain: {record.domain}")
    st.markdown("**Evidence available**")
    for clue in pair.clues:
        st.write(clue)


def welcome(store):
    st.subheader("Compare & Decide")
    st.write(
        "Do two records describe the same legal entity? Try one practice card, "
        "then compare five pairs using the evidence on each card."
    )
    st.write(
        "Related organizations can still be separate legal entities. Choose “Not enough evidence” "
        "when the clues do not support a decision. Take the time you need."
    )
    if st.button("Start with practice", key="start_new", type="primary"):
        st.session_state["participant_id"] = store.create_participant()
        st.session_state.pop("practice_checked", None)
        st.rerun()
    with st.form("resume_form"):
        code = st.text_input("Already started? Enter your participant code", key="resume_code")
        resume = st.form_submit_button("Resume saved game", key="resume")
    if resume:
        participant_id = code.strip().lower()
        if store.exists(participant_id):
            st.session_state["participant_id"] = participant_id
            st.session_state.pop("practice_checked", None)
            st.rerun()
        st.error("That participant code was not found. Check the code and try again.")
    st.caption("Local demo codes help you resume. They are not verified identities. No personal details are needed.")


def practice(store, participant_id):
    st.subheader("Practice · unscored")
    show_evidence(TUTORIAL)
    with st.form("practice_form"):
        decision = st.radio("Your decision", list(DECISIONS.values()), index=None, key="practice_decision")
        checked = st.form_submit_button("Check practice answer", key="check_practice", type="primary")
    if checked:
        if decision is None:
            st.warning("Choose a decision first. “Not enough evidence” is always available.")
        else:
            st.session_state["practice_checked"] = True
    if st.session_state.get("practice_checked"):
        st.info(TUTORIAL_EXPLANATION)
        st.write("During your round, decisions are saved without revealing answers or scores.")
        if st.button("Begin round", key="begin_round", type="primary"):
            store.complete_tutorial(participant_id)
            st.session_state.pop("practice_checked", None)
            st.rerun()


def play(store, participant_id):
    current = store.current_round(participant_id)
    assignments = store.assignments(participant_id)
    rows = [row for row in assignments if row["position"] >= current["start_position"]]
    saved = sum(row["decision"] is not None for row in rows)
    total = current["card_count"]
    st.caption(f"Round {current['round_number']} · {saved} of {total} decisions saved")
    st.progress(saved / total)
    if saved == total:
        st.subheader("Round complete")
        st.write("Thank you. Your decisions are saved. Unresolved cases go to a steward for review. The game never merges records.")
        if store.has_more_cards(participant_id):
            if st.button("Start another five-card round", key="next_round"):
                store.start_next_round(participant_id, current["round_number"])
                st.rerun()
        else:
            st.info("You have completed the available demo cards. Your saved decisions are preserved.")
        return
    active = next(row for row in rows if row["decision"] is None)
    st.subheader(f"Compare & Decide · card {saved + 1} of {total}")
    show_evidence(PAIRS[active["pair_id"]])
    try:
        store.mark_shown(participant_id, active["pair_id"])
    except ValueError:
        st.info("This game changed in another tab. Reload to see your saved progress.")
        if st.button("Reload saved progress", key="reload_progress"):
            st.rerun()
        return
    decision_area = st.empty()
    with decision_area.container():
        with st.form(f"decision_form_{active['position']}"):
            decision = st.radio(
                "Your decision", list(DECISIONS.values()), index=None, key=f"decision_{active['position']}"
            )
            reason = st.selectbox(
                "Evidence reason (optional)", ["No reason supplied", *REASONS], key=f"reason_{active['position']}"
            )
            submitted = st.form_submit_button("Save and continue", key="save_vote", type="primary")
    st.caption("Saved decisions cannot be changed. There are no timers, scores or rankings.")
    if submitted:
        if decision is None:
            st.warning("Choose a decision first. “Not enough evidence” is always available.")
            return
        outcome = next(outcome for outcome, label in DECISIONS.items() if label == decision)
        try:
            store.submit(participant_id, active["pair_id"], outcome, None if reason == "No reason supplied" else reason)
        except ValueError as error:
            st.warning(str(error))
            return
        decision_area.empty()
        st.rerun()


def main():
    st.set_page_config(page_title="Same Firm?", page_icon="🔎", layout="centered")
    st.title("Same Firm?")
    st.caption("Fictional organizations and evidence · local demo")
    try:
        store = Store()
        participant_id = st.session_state.get("participant_id")
        if participant_id is None:
            welcome(store)
            return
        if not store.exists(participant_id):
            st.session_state.pop("participant_id", None)
            st.rerun()
        st.caption("Keep your participant code to resume after a refresh or restart:")
        st.code(participant_id, language=None)
        if st.button("Pause / change participant", key="pause"):
            st.session_state.pop("participant_id", None)
            st.session_state.pop("practice_checked", None)
            st.rerun()
        if not store.tutorial_done(participant_id):
            practice(store, participant_id)
        else:
            play(store, participant_id)
    except (sqlite3.Error, OSError):
        st.error("The local game storage is unavailable. Your saved decisions have not been reset. Ask the demo host to check it, then retry.")
    except ValueError:
        st.error("The local game could not load this round. Your saved decisions have not been reset. Ask the demo host to check the game files.")


if __name__ == "__main__":
    main()

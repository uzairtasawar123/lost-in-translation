"""Spec 10: chat demo. Ask the shop database a question in Roman Urdu or English and see the SQL and its rows."""

import hmac
import os
from datetime import date
from html import escape

import pandas as pd
import streamlit as st

from text2sql import agent
from text2sql.config import DEMO_DIR, MAX_LESSONS, MODES
from text2sql.db import RAN, run_query, schema_text
from text2sql.shop import SHOP, build_shop, shop_questions
from text2sql.spider import database_path

MODE_NAMES = {"single": "Single attempt", "correction": "Self-correction", "reflexion": "Self-correction with memory"}
MODE_HELP = {"single": "One SQL statement, no retry.", "correction": "Retries after an SQL error or an empty result, up to 3 statements.", "reflexion": "Self-correction, plus one lesson per failed question kept for this session."}
CAUTION = "The statement ran. That does not prove the answer is right, so read the SQL before you trust the rows."
QUESTION_CHARS = 300
REPO = "https://github.com/uzairtasawar123/lost-in-translation"

# One stylesheet for the whole page. Streamlit names its parts with data-testid, and a container with a key gets the class st-key-<key>
STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');
html, body, [class*="css"], .stMarkdown, button, input, textarea {font-family: 'Plus Jakarta Sans', system-ui, sans-serif;}
code, pre, .stCode {font-family: 'JetBrains Mono', ui-monospace, Consolas, monospace !important;}
[data-testid="stHeader"] {background: transparent;}
.block-container {padding-top: 2.2rem; padding-bottom: 7rem; max-width: 1100px;}

.st-key-hero {background: radial-gradient(120% 140% at 100% 0%, #18a874 0%, #0b6b4a 45%, #063d2c 100%); border-radius: 22px; padding: 30px 34px 26px; color: #fff; box-shadow: 0 18px 40px -22px rgba(6, 61, 44, .55); position: relative; overflow: hidden;}
.st-key-hero::after {content: ""; position: absolute; right: -60px; top: -60px; width: 260px; height: 260px; border-radius: 50%; border: 36px solid rgba(255, 255, 255, .06);}
.st-key-hero h1 {color: #fff; font-size: 2.6rem; font-weight: 800; letter-spacing: -.03em; line-height: 1.05; padding: 0; margin: 2px 0 8px;}
.st-key-hero h1 a {display: none;}
.hero-kicker {display: inline-flex; gap: 8px; align-items: center; background: rgba(255, 255, 255, .14); border: 1px solid rgba(255, 255, 255, .22); color: #e9fff6; font-size: .8rem; font-weight: 600; padding: 4px 12px; border-radius: 999px; margin-bottom: 4px;}
.hero-text {color: #d9f5ea; font-size: 1.06rem; line-height: 1.55; max-width: 640px; margin: 4px 0 16px;}
.hero-stats {display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px;}
.hero-stats div {background: rgba(255, 255, 255, .1); border: 1px solid rgba(255, 255, 255, .16); border-radius: 14px; padding: 10px 14px;}
.hero-stats b {display: block; font-size: 1.25rem; font-weight: 800; color: #fff; white-space: nowrap;}
.hero-stats span {font-size: .8rem; color: #c4ecdc;}
@media (max-width: 760px) {.hero-stats {grid-template-columns: repeat(2, minmax(0, 1fr));} .st-key-hero h1 {font-size: 2rem;}}

.section-title {font-size: 1.05rem; font-weight: 700; color: #0f1f19; margin: 26px 0 8px;}
.steps {display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: 4px;}
.steps div {background: #fff; border: 1px solid #e3ebe7; border-radius: 16px; padding: 16px 18px;}
.steps em {font-style: normal; display: inline-grid; place-items: center; width: 28px; height: 28px; border-radius: 9px; background: #e3f6ee; color: #0b6b4a; font-weight: 800; font-size: .9rem; margin-bottom: 8px;}
.steps b {display: block; font-size: .98rem; margin-bottom: 2px;}
.steps span {font-size: .88rem; color: #4d5f58;}
@media (max-width: 760px) {.steps {grid-template-columns: minmax(0, 1fr);}}

.st-key-examples .stButton button {width: 100%; min-height: 64px; justify-content: flex-start; text-align: left; background: #fff; border: 1px solid #e3ebe7; border-radius: 14px; padding: 12px 16px; color: #0f1f19; font-weight: 600; box-shadow: 0 1px 2px rgba(15, 31, 25, .04); transition: border-color .15s, box-shadow .15s, transform .15s;}
.st-key-examples .stButton button:hover {border-color: #0f8a5f; box-shadow: 0 8px 20px -12px rgba(15, 138, 95, .5); transform: translateY(-1px); color: #0b6b4a;}

[data-testid="stChatMessage"] {background: #fff; border: 1px solid #e3ebe7; border-radius: 18px; padding: 16px 18px; margin-bottom: 10px; box-shadow: 0 1px 3px rgba(15, 31, 25, .04);}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {background: #eef8f3; border-color: #d3ece0;}
[data-testid="stChatMessageAvatarUser"] {background: #0f8a5f;}
[data-testid="stChatMessageAvatarAssistant"] {background: #063d2c;}
.chips {display: flex; flex-wrap: wrap; gap: 6px; margin: 0 0 10px;}
.chip {font-size: .78rem; font-weight: 600; padding: 3px 10px; border-radius: 999px; background: #f1f4f3; color: #33443d; border: 1px solid #e3ebe7; white-space: nowrap;}
.chip.ok {background: #e3f6ee; color: #0b6b4a; border-color: #bfe6d4;}
.chip.warn {background: #fff4dc; color: #8a5a00; border-color: #f3dca3;}
.chip.bad {background: #fde7e9; color: #9b1c2c; border-color: #f5c2c8;}
.label {font-size: .78rem; font-weight: 700; color: #6b7c75; margin: 12px 0 4px;}
.lesson {background: #f6f1ff; border: 1px solid #e2d6fb; color: #3d2a73; border-radius: 12px; padding: 10px 14px; font-size: .9rem; margin-top: 10px;}
[data-testid="stChatInput"] {border-radius: 16px; box-shadow: 0 10px 30px -16px rgba(6, 61, 44, .45);}

[data-testid="stSidebar"] {background: #ffffff; border-right: 1px solid #e3ebe7;}
.brand {display: flex; gap: 12px; align-items: center; margin-bottom: 6px;}
.brand-mark {width: 40px; height: 40px; border-radius: 12px; background: linear-gradient(135deg, #18a874, #063d2c); display: grid; place-items: center; color: #fff; font-weight: 800; font-size: 1.05rem;}
.brand b {display: block; font-size: 1.02rem; line-height: 1.2;}
.brand span {font-size: .78rem; color: #6b7c75;}
[data-testid="stSidebar"] [data-testid="stMetric"] {background: #f5f7f6; border: 1px solid #e3ebe7; border-radius: 14px; padding: 10px 14px;}
.st-key-side_examples .stButton button {width: 100%; justify-content: flex-start; text-align: left; font-size: .85rem; border-radius: 10px; border: 1px solid #e3ebe7; background: #fff;}
.st-key-side_examples .stButton button:hover {border-color: #0f8a5f; color: #0b6b4a;}
.st-key-examples .stButton button div, .st-key-side_examples .stButton button div {justify-content: flex-start; text-align: left;}
.side-foot {font-size: .78rem; color: #6b7c75; border-top: 1px solid #e3ebe7; padding-top: 12px; margin-top: 14px; line-height: 1.5;}
.side-foot a {color: #0b6b4a; font-weight: 600; text-decoration: none;}
.notice {font-size: .82rem; color: #6b7c75; margin-top: 6px;}
</style>
"""


def ask_shop(question, mode, db_path, state):
    """Answer one question with the agent of spec 04 and return what the page shows for it."""
    lessons = state["lessons"][-MAX_LESSONS:] if mode == "reflexion" else []
    outcome = agent.answer(state["client"], question, db_path, mode, lessons)
    # The final statement runs once more through the guarded tool to get the rows for the table
    result = run_query(db_path, outcome["sql"]) if outcome["status"] in RAN else None
    lesson = outcome["lesson"]["text"] if outcome["lesson"] else ""
    if lesson and lesson not in state["lessons"]:
        state["lessons"].append(lesson)
    state["spent"] += agent.run_cost(outcome)
    return {
        "question": question,
        "mode": mode,
        "sql": outcome["sql"],
        "status": outcome["status"],
        "attempts": [{name: attempt[name] for name in ("sql", "status", "error", "rows")} for attempt in outcome["attempts"]],
        # Two columns may share a name, a table on the page needs each name once
        "table": pd.DataFrame(result["rows"], columns=[f"{name} ({place})" if result["columns"].count(name) > 1 else name for place, name in enumerate(result["columns"], start=1)]) if result else None,
        "lesson": lesson,
        "cents": 100 * agent.run_cost(outcome),
        "seconds": sum(attempt["llm_seconds"] + attempt["sql_seconds"] for attempt in outcome["attempts"]),
    }


def html(text):
    """Draw a piece of the page's own HTML. Values from a question or the model are escaped before they get here."""
    st.markdown(text, unsafe_allow_html=True)


def show(turn):
    """Draw one finished question: the rows, the SQL, and every attempt when there was more than one."""
    st.chat_message("user", avatar=":material/person:").write(turn["question"])
    with st.chat_message("assistant", avatar=":material/database:"):
        table = turn["table"]
        # SUM or AVG over no matching rows returns one row of NULL: it ran, but nothing in the shop matched
        blank = turn["status"] == "ok" and table is not None and len(table) > 0 and bool(table.isna().all().all())
        badge = ("warn", "Nothing matched") if blank else {"ok": ("ok", "Answered"), "empty": ("warn", "No rows")}.get(turn["status"], ("bad", "No statement ran"))
        count = len(table) if table is not None else 0
        statements = len(turn["attempts"])
        tries = "1 statement, no retry" if statements == 1 else f"{statements} statements, {statements - 1} {'retry' if statements == 2 else 'retries'}"
        chips = [f'<span class="chip {badge[0]}">{badge[1]}</span>', f'<span class="chip">{MODE_NAMES[turn["mode"]]}</span>', f'<span class="chip">{count} row{"s" * (count != 1)}</span>',
                 f'<span class="chip">{tries}</span>', f'<span class="chip">{turn["seconds"]:.1f} s</span>', f'<span class="chip">{turn["cents"]:.2f} cents</span>']
        html(f'<div class="chips">{"".join(chips)}</div>')
        if blank:
            st.info("The statement ran, but every value it returned is empty (NULL). This usually means nothing in the shop matched, for example a product the shop does not sell. Self-correction does not retry here, because a row came back.")
        if turn["status"] == "ok":
            st.dataframe(table, hide_index=True, width="stretch")
            st.caption(CAUTION)
        elif turn["status"] == "empty":
            st.info("The statement ran and returned no rows.")
        else:
            st.warning(f"No statement ran: {turn['attempts'][-1]['error']}")
        if turn["sql"]:
            html('<div class="label">SQL written by the agent</div>')
            st.code(turn["sql"], language="sql")
        if statements > 1:
            with st.expander(f"How it got there: {statements} statements"):
                for number, attempt in enumerate(turn["attempts"], start=1):
                    st.markdown(f"**Statement {number}:** {attempt['status']}, {attempt['rows']} rows. {attempt['error']}")
                    st.code(attempt["sql"] or "", language="sql")
        if turn["lesson"]:
            html(f'<div class="lesson"><b>Lesson written to memory:</b> {escape(turn["lesson"])}</div>')


@st.cache_resource
def usage():
    """Questions asked today by all visitors together. Kept in memory, so a restart of the page sets it back."""
    return {"day": "", "asked": 0}


st.set_page_config(page_title="Dukaan Chat", page_icon=":material/storefront:", layout="wide", initial_sidebar_state="auto")
html(STYLE)
# On the hosted page the key, the password and the limits come from the secrets of the app, which Streamlit copies into the environment
st.secrets.load_if_toml_exists()
# Every question costs money, so the page answers only so many per visit and per day
per_visit, per_day = int(os.environ.get("QUESTIONS_PER_VISIT", 10)), int(os.environ.get("QUESTIONS_PER_DAY", 50))
db_path = database_path(SHOP, DEMO_DIR)
if not db_path.exists():
    build_shop(db_path)
state = st.session_state
for name, start in (("turns", []), ("lessons", []), ("spent", 0.0), ("asked", 0)):
    state.setdefault(name, start)

with st.container(key="hero"):
    html('<span class="hero-kicker">Text-to-SQL agent &middot; Roman Urdu and English</span>')
    st.title("Dukaan Chat")
    html("""<p class="hero-text">Ask a shop's database a question the way you would type it to a friend, in Roman Urdu or in English.
    Claude writes the SQL, runs it read-only and shows you the rows and the exact query it used.</p>
    <div class="hero-stats">
      <div><b>2 languages</b><span>Roman Urdu and English</span></div>
      <div><b>Read-only</b><span>only SELECT can run</span></div>
      <div><b>48 / 48</b><span>validation answers right</span></div>
      <div><b>~0.3 cents</b><span>per question</span></div>
    </div>""")

# With APP_PASSWORD set, only a visitor who knows it gets to the chat
password = os.environ.get("APP_PASSWORD", "")
if password and not state.get("unlocked"):
    html('<div class="section-title">This demo is protected</div>')
    typed = st.text_input("Password", type="password")
    if hmac.compare_digest(typed.encode(), password.encode()):
        state["unlocked"] = True
        st.rerun()
    if typed:
        st.error("Wrong password.")
    st.stop()

examples = shop_questions().head(6)
with st.sidebar:
    html('<div class="brand"><div class="brand-mark">D</div><div><b>Dukaan Chat</b><span>Lost in Translation demo</span></div></div>')
    mode = st.radio("Agent mode", list(MODES), index=1, format_func=MODE_NAMES.get, captions=[MODE_HELP[name] for name in MODES])
    st.metric("Cost of this session", f"{100 * state['spent']:.2f} cents")
    left = max(per_visit - state["asked"], 0)
    st.progress(left / per_visit if per_visit else 0.0, text=f"Questions left in this visit: {left} of {per_visit}")
    st.subheader("Try one")
    with st.container(key="side_examples"):
        picked = next((text for number, text in enumerate(examples["question_ur"]) if st.button(text, key=f"side_{number}", width="stretch")), None)
    with st.expander("Tables of the shop"):
        st.code(schema_text(db_path), language="sql")
    if state["lessons"]:
        with st.expander(f"Lessons in memory: {len(state['lessons'])}"):
            for lesson in state["lessons"]:
                st.write(lesson)
    html(f'<div class="side-foot">Part of the research project <b>Lost in Translation</b>: does self-correction close the Roman Urdu gap in Text-to-SQL? '
         f'Model: Claude Sonnet 5.5.<br><a href="{REPO}" target="_blank">View the project on GitHub</a></div>')

if not state["turns"]:
    html("""<div class="section-title">How it works</div>
    <div class="steps">
      <div><em>1</em><b>Ask</b><span>Type a question in Roman Urdu or English, or pick one below.</span></div>
      <div><em>2</em><b>Claude writes SQL</b><span>The agent reads the shop's tables and writes one SELECT statement.</span></div>
      <div><em>3</em><b>Run and check</b><span>It runs read-only. On an error or no rows, self-correction tries again.</span></div>
    </div>
    <div class="section-title">Try a question</div>""")
    with st.container(key="examples"):
        columns = st.columns(2)
        for number, row in enumerate(examples.itertuples()):
            if columns[number % 2].button(row.question_ur, key=f"main_{number}", help=row.question_en, width="stretch"):
                picked = row.question_ur
    html('<p class="notice">The shop and its data are made up. Questions are sent to the Claude API, so do not type personal data.</p>')

for turn in state["turns"]:
    show(turn)
question = st.chat_input("Sawal likhein, for example: March 2026 mein kitni sales hui?", max_chars=QUESTION_CHARS) or picked
today, shared = date.today().isoformat(), usage()
if shared["day"] != today:
    shared.update(day=today, asked=0)
if question and (state["asked"] >= per_visit or shared["asked"] >= per_day):
    st.warning(f"Every question costs money, so this demo answers {per_visit} questions per visit and {per_day} per day. That limit is reached. Please come back tomorrow.")
elif question:
    state["asked"] += 1
    shared["asked"] += 1
    try:
        # The key is read from the environment or the .env file and never shown on the page
        if "client" not in state:
            state["client"] = agent.make_client()
        with st.spinner("Claude is writing and running the SQL..."):
            turn = ask_shop(question, mode, db_path, state)
    except Exception as error:
        st.chat_message("user", avatar=":material/person:").write(question)
        st.error(f"The request failed, {type(error).__name__}. Check that ANTHROPIC_API_KEY is set, in the .env file or in the secrets of the hosted page, and that the network works.")
    else:
        # Draw the page again, so the new answer and the new cost both show
        state["turns"].append(turn)
        st.rerun()

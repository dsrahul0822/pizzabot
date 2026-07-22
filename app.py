"""Slice Genie — Streamlit chatbot for Napoli Nights Pizzeria, powered by LangGraph."""

import os
import uuid
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph

load_dotenv()

APP_DIR = Path(__file__).parent
SYSTEM_PROMPT_FILE = APP_DIR / "pizza_bot_system_prompt.md"
MODEL_NAME = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")


@st.cache_resource
def load_system_prompt() -> str:
    text = SYSTEM_PROMPT_FILE.read_text(encoding="utf-8")
    # The .md file has an instructional preamble before a "---" divider;
    # only the content after it is the actual system prompt.
    if "\n---\n" in text:
        text = text.split("\n---\n", 1)[1]
    return text.strip()


@st.cache_resource
def build_graph():
    llm = ChatOpenAI(model=MODEL_NAME, temperature=0.4)
    system_prompt = load_system_prompt()

    def call_model(state: MessagesState):
        messages = [SystemMessage(content=system_prompt), *state["messages"]]
        response = llm.invoke(messages)
        return {"messages": [response]}

    graph = StateGraph(MessagesState)
    graph.add_node("chat", call_model)
    graph.add_edge(START, "chat")
    graph.add_edge("chat", END)

    return graph.compile(checkpointer=MemorySaver())


st.set_page_config(page_title="Slice Genie 🍕", page_icon="🍕")
st.title("🍕 Slice Genie — Napoli Nights Pizzeria")

if not os.environ.get("OPENAI_API_KEY"):
    st.error("OPENAI_API_KEY is not set. Add it to your .env file and restart.")
    st.stop()

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

if "display_messages" not in st.session_state:
    st.session_state.display_messages = []

graph = build_graph()

for msg in st.session_state.display_messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("What would you like to order?"):
    st.session_state.display_messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    config = {"configurable": {"thread_id": st.session_state.thread_id}}
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            result = graph.invoke({"messages": [HumanMessage(content=prompt)]}, config)
            reply = result["messages"][-1].content
        st.markdown(reply)

    st.session_state.display_messages.append({"role": "assistant", "content": reply})

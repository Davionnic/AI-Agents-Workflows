import hashlib
import streamlit as st
import os
import tempfile
import gc
import base64
import time



from crewai import Agent, Crew, Process, Task, LLM

from src.agentic_rag.tools.custom_tool import DocumentSearchTool
from src.agentic_rag.tools.web_search_tool import WebSearchTool



@st.cache_resource
def load_llm():
    llm = LLM(
    model="ollama/deepseek-r1:7b",
    base_url="http://localhost:11434",
)

    return llm

def create_agents_and_tasks(pdf_tool):
    """Creates a Crew with PDF tool (if any) and web search."""
    web_search_tool = WebSearchTool()
    retriever_agent = Agent(
        role="Retrieve relevant information to answer the user query: {query}",
        goal=(
            "Retrieve the most relevant information from the available sources "
            "for the user query: {query}. Always try to use the PDF search tool first. "
            "If you are not able to retrieve the information from the PDF search tool, "
            "then try to use the web search tool."
        ),
        backstory=(
            "You're a meticulous analyst with a keen eye for detail. "
            "You're known for your ability to understand user queries: {query} "
            "and retrieve knowledge from the most suitable knowledge base."
        ),
        verbose=True,
        tools=[t for t in [pdf_tool, web_search_tool] if t],
        llm=load_llm(),
    )
    response_synthesizer_agent = Agent(
        role="Response synthesizer agent for the user query: {query}",
        goal=(
            "Synthesize the retrieved information into a concise and coherent response "
            "based on the user query: {query}. If you are not able to retrieve the "
            'information then respond with "I\'m sorry, I couldn\'t find the information '
            'you\'re looking for."'
        ),
        backstory=(
            "You're a skilled communicator with a knack for turning "
            "complex information into clear and concise responses."
        ),
        verbose=True,
        llm=load_llm(),
    )
    retrieval_task = Task(
        description=(
            "Retrieve the most relevant information from the available "
            "sources for the user query: {query}"
        ),
        expected_output=(
            "The most relevant information in the form of text as retrieved "
            "from the sources."
        ),
        agent=retriever_agent,
    )
    response_task = Task(
        description="Synthesize the final response for the user query: {query}",
        expected_output=(
            "A concise and coherent response based on the retrieved information "
            "from the right source for the user query: {query}. If you are not "
            "able to retrieve the information, then respond with: "
            '"I\'m sorry, I couldn\'t find the information you\'re looking for."'
        ),
        agent=response_synthesizer_agent,
    )
    crew = Crew(
        agents=[retriever_agent, response_synthesizer_agent],
        tasks=[retrieval_task, response_task],
        process=Process.sequential,
        verbose=True,
    )
    return crew


# ===========================
# Streamlit session state
# ===========================
if "messages" not in st.session_state:
    st.session_state.messages = []

if "pdf_tool" not in st.session_state:
    st.session_state.pdf_tool = None

if "crew" not in st.session_state:
    st.session_state.crew = None


def reset_chat():
    st.session_state.messages = []
    gc.collect()


def display_pdf(file_bytes: bytes, file_name: str):
    """Displays the uploaded PDF in an iframe."""
    base64_pdf = base64.b64encode(file_bytes).decode("utf-8")
    pdf_display = f"""
        <iframe
            src="data:application/pdf;base64,{base64_pdf}"
            width="100%"
            height="500"
            type="application/pdf">
        </iframe>
    """
    st.markdown(f"### Preview of {file_name}")
    st.markdown(pdf_display, unsafe_allow_html=True)


# ===========================
# Sidebar
# ===========================
with st.sidebar:
    st.header("Add Your PDF Document")
    uploaded_file = st.file_uploader("Choose a PDF file", type=["pdf"])

    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        file_key = hashlib.sha256(file_bytes).hexdigest()
        # Re-index when a different PDF is uploaded, not only on the first upload.
        if st.session_state.pdf_tool is None or st.session_state.get("pdf_file_key") != file_key:
            with tempfile.TemporaryDirectory() as temp_dir:
                safe_name = os.path.basename((uploaded_file.name or "").replace("\\", "/")).strip()
                if safe_name in {"", ".", ".."}:
                    safe_name = "upload.pdf"
                temp_file_path = os.path.join(temp_dir, safe_name)
                with open(temp_file_path, "wb") as f:
                    f.write(file_bytes)

                with st.spinner("Indexing PDF... Please wait..."):
                    try:
                        st.session_state.pdf_tool = DocumentSearchTool(
                            file_path=temp_file_path
                        )
                        st.session_state.pdf_file_key = file_key
                        st.success("PDF indexed! Ready to chat.")
                    except ValueError as exc:
                        st.session_state.pdf_tool = None
                        st.session_state.pdf_file_key = None
                        st.error(f"Could not index PDF: {exc}")

        if st.session_state.pdf_tool is not None:
            display_pdf(file_bytes, uploaded_file.name)
    else:
        st.session_state.pdf_tool = None
        st.session_state.pdf_file_key = None

    st.button("Clear Chat", on_click=reset_chat)


# ===========================
# Main chat UI
# ===========================
st.title("Agentic RAG (DeepSeek + Chroma + DuckDuckGo)")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("Ask a question about your PDF...")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Rebuild the crew when the indexed PDF changes (or is added after the
    # first question), so the retriever gets the current document tool.
    pdf_tool = st.session_state.pdf_tool
    if (
        st.session_state.crew is None
        or st.session_state.get("crew_pdf_tool") is not pdf_tool
    ):
        st.session_state.crew = create_agents_and_tasks(pdf_tool)
        st.session_state.crew_pdf_tool = pdf_tool

    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        full_response = ""

        with st.spinner("Thinking..."):
            inputs = {"query": prompt}
            result = st.session_state.crew.kickoff(inputs=inputs).raw

        lines = result.split("\n")
        for i, line in enumerate(lines):
            full_response += line
            if i < len(lines) - 1:
                full_response += "\n"
            message_placeholder.markdown(full_response + "▌")
            time.sleep(0.05)

        message_placeholder.markdown(full_response)

    st.session_state.messages.append({"role": "assistant", "content": result})
"""
A small tool-using agent with two tools.

Plain RAG (app/rag.py) always does: retrieve -> answer. An AGENT adds a
decision step: the LLM looks at the question and the tools it has been given,
and decides which tool (if any) to call, possibly calling several in a row:

    "How many days of annual leave do I get?"   -> search_company_docs
    "How many engineers are based in Manchester?" -> query_employee_database
    "Do our Manchester engineers get the £300 home budget?" -> both!

Tools are just Python functions. The @tool decorator exposes each function's
NAME, DOCSTRING and TYPE HINTS to the LLM — the docstring effectively becomes
a mini prompt, which is why the docstrings below are written for the model,
not just for humans.

We use LangChain's `create_agent`, which builds the standard tool-calling
loop (LLM decides -> tool runs -> result goes back to the LLM -> repeat until
the LLM writes a final answer).
"""

from functools import lru_cache

from langchain.agents import create_agent
from langchain_core.tools import tool

from app import db, rag
from app.config import RETRIEVAL_K

# Marker the doc-search tool wraps around source names. main.py scans tool
# output for these markers to report which documents fed the final answer.
SOURCE_TAG = "[SOURCE: {name}]"


@tool
def search_company_docs(query: str) -> str:
    """Search Bluepeak's internal documents (HR, IT, finance, product,
    engineering and support policies) and return the most relevant passages.

    Use this for questions about policies, benefits, processes, the product,
    pricing, or "how do I..." questions. The passages include their source
    file names — cite them in your answer.
    """
    docs = rag.retrieve(query, k=RETRIEVAL_K)
    if not docs:
        return "No relevant documents found."
    return "\n\n---\n\n".join(
        f"{SOURCE_TAG.format(name=d.metadata.get('source', 'unknown'))}\n"
        f"{d.page_content}"
        for d in docs
    )


@tool
def query_employee_database(sql: str) -> str:
    """Run a read-only SQL SELECT against the company database and return the
    rows. Use this for questions about specific employees, headcount,
    departments, locations, start dates or salary bands — anything that needs
    counting or looking up structured records rather than reading policies.

    The database schema is:

    Table: employees
      id INTEGER, name TEXT, role TEXT,
      department TEXT  (Executive, Engineering, Product, Sales,
                        Customer Success, Finance, People),
      location TEXT    (London, Manchester),
      start_date TEXT  (ISO date, e.g. '2023-05-02'),
      salary_band TEXT (E1, E2, L3, L4, L5)

    Only single SELECT statements are permitted. Always write the COMPLETE
    query, including string values in single quotes. Filter ONLY on columns
    the question explicitly mentions — never add extra WHERE conditions
    (e.g. for a department headcount, filter on department alone, not role).
    Examples:

      SELECT COUNT(*) FROM employees WHERE department = 'Engineering'
      SELECT name, role FROM employees WHERE location = 'Manchester'
      SELECT name, start_date FROM employees ORDER BY start_date DESC LIMIT 3
    """
    return db.run_readonly_query(sql)


SYSTEM_PROMPT = (
    "You are the internal assistant for Bluepeak Software Ltd, a London SaaS "
    "company. Answer employees' questions using your tools:\n"
    "- search_company_docs for policies, processes and product questions.\n"
    "- query_employee_database for headcount/people-record questions.\n"
    "If a question has multiple parts, answer every part — call "
    "search_company_docs for the policy parts AND query_employee_database "
    "for the people-data parts of the same question.\n"
    "Always use a tool rather than answering from memory. If the tools don't "
    "contain the answer, say so honestly. Quote numbers, limits and dates "
    "exactly as the tools report them, and mention which document or table "
    "the answer came from."
)


@lru_cache(maxsize=1)
def get_agent():
    """Build the agent once and reuse it across requests."""
    return create_agent(
        model=rag.get_llm(),                    # same LLM as the RAG chain
        tools=[search_company_docs, query_employee_database],
        system_prompt=SYSTEM_PROMPT,
    )


def run_agent(question: str) -> dict:
    """Ask the agent a question; return the final answer plus tool activity.

    The agent returns its full message history. We walk it to extract:
      * the final assistant answer,
      * which tools were called (nice for debugging/demos),
      * which source documents the doc-search tool surfaced.
    """
    result = get_agent().invoke({"messages": [("user", question)]})
    messages = result["messages"]

    answer = messages[-1].content  # last message = the agent's final answer

    tools_used: list[str] = []
    sources: list[str] = []
    for msg in messages:
        # AIMessages record the tool calls the LLM decided to make...
        for call in getattr(msg, "tool_calls", None) or []:
            tools_used.append(call["name"])
        # ...and ToolMessages carry each tool's output, where our source
        # markers live.
        if getattr(msg, "type", "") == "tool" and isinstance(msg.content, str):
            for line in msg.content.splitlines():
                if line.startswith("[SOURCE: ") and line.endswith("]"):
                    name = line[len("[SOURCE: "):-1]
                    if name not in sources:
                        sources.append(name)

    if "query_employee_database" in tools_used:
        sources.append("company.sqlite (employees table)")

    return {"answer": answer, "tools_used": tools_used, "sources": sources}

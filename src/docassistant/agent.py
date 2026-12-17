"""Graphe LangGraph : router -> appeler l'outil MCP -> répondre avec citations."""
import asyncio, json, os, re, sys
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from .config import VERSIONS, DEFAULT_VERSION
from .models import llm

class State(TypedDict, total=False):
    question: str
    version: str
    tool: str
    args: dict
    passages: list
    answer: str

def route(state):
    q = state["question"]
    found = [v for v in VERSIONS if v in q]
    version = found[0] if found else state.get("version", DEFAULT_VERSION)
    if len(found) > 1 or re.search(r"compar|différence|difference|chang", q, re.I):
        return {"version": version, "tool": "compare_versions", "args": {"query": q}}
    if re.search(r"\w+(Error|Exception)\b|traceback|erreur", q):
        return {"version": version, "tool": "find_troubleshooting_steps",
                "args": {"error": q, "version": version}}
    return {"version": version, "tool": "search_documentation",
            "args": {"query": q, "version": version}}

async def call_tool(state):
    params = StdioServerParameters(command=sys.executable,
                                   args=["-m", "docassistant.mcp_server"], env=dict(os.environ))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(state["tool"], state["args"])
    if result.isError:
        raise RuntimeError(result.content[0].text)
    return {"passages": (result.structuredContent or {}).get("result", [])}

def context(passages):
    return "\n\n".join(f'[{i}] Python {p["version"]} - {p["module"]} - {p["title"]}\n{p["text"][:1200]}'
                       for i, p in enumerate(passages, 1))

def generate(state):
    passages = state["passages"][:8]
    if not passages:
        return {"answer": "Je n'ai rien trouvé dans la documentation."}
    if not os.getenv("GROQ_API_KEY"):
        return {"answer": "Mode sans LLM, meilleur passage [1] :\n\n" + passages[0]["text"][:800]}
    system = ("Answer in the same language as the question. "
              "Réponds uniquement à partir des sources. "
              "Cite chaque affirmation avec [n] et précise la version. "
              "Si les sources ne suffisent pas, dis-le.")
    msg = llm().invoke([("system", system),
                      ("human", f'Question : {state["question"]}\n\nSources :\n{context(passages)}')])
    return {"answer": str(msg.content), "passages": passages}

def build():
    g = StateGraph(State)
    for name, fn in (("route", route), ("tool", call_tool), ("generate", generate)):
        g.add_node(name, fn)
    g.add_edge(START, "route"); g.add_edge("route", "tool")
    g.add_edge("tool", "generate"); g.add_edge("generate", END)
    return g.compile()

def ask(question, version=DEFAULT_VERSION):
    return asyncio.run(build().ainvoke({"question": question, "version": version}))

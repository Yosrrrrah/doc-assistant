"""Serveur MCP (stdio) exposant les 3 outils."""
from mcp.server.fastmcp import FastMCP
from .retrieval import search

mcp = FastMCP("python-docs")

@mcp.tool()
def search_documentation(query: str, version: str = "3.13") -> list[dict]:
    """Cherche les sections pertinentes dans la doc d'une version."""
    return search(query, version)

@mcp.tool()
def compare_versions(query: str, old: str = "3.12", new: str = "3.13") -> list[dict]:
    """Passages des deux versions, avec les changements balisés pour la nouvelle."""
    notes = [c for c in search(f"whatsnew {query}", new, k=30) if "/whatsnew/" in c["url"]][:2]
    found = search(query, new, k=10)
    tagged = [p for p in found if any(c["version"] == new for c in p.get("changes", []))][:3]
    result = search(query, old, k=3) + found[:3] + tagged + notes
    return list({p["id"]: p for p in result}.values())

@mcp.tool()
def find_troubleshooting_steps(error: str, version: str = "3.13") -> list[dict]:
    """Cherche les passages liés à une erreur ou une exception."""
    return search(f"{error} error exception raised", version)

if __name__ == "__main__":
    mcp.run()

"""Télécharge la doc CPython (RST), la découpe par section et ajoute les métadonnées."""
import io, json, re, tarfile, urllib.request
from .config import DATA, VERSIONS, USE_DENSE, COLLECTION
from .models import embed

URL = "https://codeload.github.com/python/cpython/tar.gz/refs/heads/{v}"
FOLDERS = ("library", "tutorial", "howto", "whatsnew")
UNDERLINE = re.compile(r"^([=\-~^\"'*#+])\1{2,}\s*$")
MAX_CHARS = 2500
CHANGE = re.compile(r"\.\. (versionadded|versionchanged|versionremoved|deprecated-removed|deprecated)::"
                    r" *(\S+)(.*(?:\n[ \t]+\S.*)*)")

def changes(text):
    """Balises de version : [{"kind", "version", "note"}]."""
    return [{"kind": k, "version": v, "note": " ".join(n.split())} for k, v, n in CHANGE.findall(text)]

def split_sections(text):
    """Un titre RST est une ligne suivie d'une ligne de soulignement."""
    lines, title, body = text.splitlines(), "Introduction", []
    i = 0
    while i < len(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if lines[i].strip() and not UNDERLINE.match(lines[i]) and UNDERLINE.match(nxt):
            if "".join(body).strip():
                yield title, "\n".join(body).strip()
            title, body, i = lines[i].strip(), [], i + 2
            continue
        if not UNDERLINE.match(lines[i]):
            body.append(lines[i])
        i += 1
    if "".join(body).strip():
        yield title, "\n".join(body).strip()

def chunks_for(version):
    raw = urllib.request.urlopen(URL.format(v=version), timeout=120).read()
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        for m in tar.getmembers():
            parts = m.name.split("/")[1:]
            if len(parts) < 3 or parts[0] != "Doc" or parts[1] not in FOLDERS or not m.name.endswith(".rst"):
                continue
            page = "/".join(parts[1:])[:-4]
            text = tar.extractfile(m).read().decode("utf-8")
            for n, (title, body) in enumerate(split_sections(text)):
                title = re.sub(r":[\w:]+:`~?!?([^`]+)`", r"\1", title).replace("`", "")
                for k in range(0, len(body), MAX_CHARS):
                    yield {"id": f"{version}:{page}:{n}:{k}", "version": version,
                           "module": parts[-1][:-4], "title": title,
                           "url": f"https://docs.python.org/{version}/{page}.html",
                           "text": body[k:k + MAX_CHARS],
                           "changes": changes(body[k:k + MAX_CHARS])}

def main():
    DATA.mkdir(exist_ok=True)
    chunks = [c for v in VERSIONS for c in chunks_for(v)]
    (DATA / "chunks.jsonl").write_text("\n".join(map(json.dumps, chunks)), encoding="utf-8")
    print(len(chunks), "passages")
    if USE_DENSE:
        import chromadb
        col = chromadb.PersistentClient(str(DATA / "chroma")).get_or_create_collection(
            COLLECTION, embedding_function=None)
        for i in range(0, len(chunks), 200):
            b = chunks[i:i + 200]
            texts = [f'{c["module"]} - {c["title"]}\n{c["text"]}' for c in b]
            col.upsert(ids=[c["id"] for c in b], documents=texts, embeddings=embed(texts),
                       metadatas=[{"version": c["version"]} for c in b])
            print(f"embeddings {i + len(b)}/{len(chunks)}", end="\r")

if __name__ == "__main__":
    main()

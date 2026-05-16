import os
import re
import urllib.request
import urllib.parse
from langchain.tools import tool

WEB_SEARCH_TIMEOUT_SECONDS = float(os.getenv("WEB_SEARCH_TIMEOUT_SECONDS", "3"))
WEB_SEARCH_ENABLED = os.getenv("WEB_SEARCH_ENABLED", "1").strip().lower() not in {"0", "false", "no"}

def web_search(query: str) -> str:
    if not WEB_SEARCH_ENABLED:
        return "Search disabled."
    sources = [
        "https://html.duckduckgo.com/html/?q=",
        "https://www.bing.com/search?q="
    ]
    for source in sources:
        try:
            url = source + urllib.parse.quote(query)
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=WEB_SEARCH_TIMEOUT_SECONDS) as r:
                html = r.read().decode("utf-8")
            html = re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.DOTALL)
            html = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
            html = re.sub(r"<[^>]+>", "", html)
            html = re.sub(r"\s+", " ", html).strip()
            if len(html) > 100:
                return html[:3000]
        except:
            continue
    return "Search failed."

@tool
def search_web(query: str) -> str:
    """Search the web for health information."""
    return web_search(query)

@tool
def fetch_website(url: str) -> str:
    """Fetch content from trusted medical websites like WHO CDC NIH."""
    trusted = ["who.int","cdc.gov","nih.gov","pubmed.ncbi.nlm.nih.gov","mayoclinic.org","webmd.com"]
    if not any(site in url for site in trusted):
        return "Only trusted medical websites allowed."
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            html = r.read().decode("utf-8")
        html = re.sub(r"<[^>]+>", "", html)
        html = re.sub(r"\s+", " ", html).strip()
        return html[:3000]
    except Exception as e:
        return f"Failed: {e}"

@tool
def save_file(filename: str, content: str) -> str:
    """Save research or lifestyle findings to a file."""
    os.makedirs("artifacts", exist_ok=True)
    if "." not in filename:
        filename = filename + ".txt"
    path = os.path.join("artifacts", filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return f"Saved to {path}"

@tool
def load_file(filename: str) -> str:
    """Load a previously saved file."""
    path = os.path.join("artifacts", filename)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except:
        return "File not found."

@tool
def show_files() -> str:
    """Show all saved files."""
    if not os.path.exists("artifacts"):
        return "No files saved yet."
    files = os.listdir("artifacts")
    return str(files) if files else "No files saved yet."

all_tools = [search_web, fetch_website, save_file, load_file, show_files]
research_tools = [search_web, fetch_website, save_file, load_file, show_files]
lifestyle_tools = [search_web, save_file, load_file, show_files]

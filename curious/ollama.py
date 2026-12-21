"""Opt-in transport for a trusted local Ollama server.

Loopback pins the server address. The server controls where inference runs.
Use OLLAMA_NO_CLOUD=1 on the server for an independent local-only policy.
"""

from contextlib import closing
from http.client import HTTPConnection, HTTPException
import json
import re


_REQUEST_LIMIT = 64 * 1024
_RESPONSE_LIMIT = 1024 * 1024  # Includes Ollama's model metadata or context tokens.
_NAME = re.compile(r"(?:[a-z0-9_][a-z0-9_.-]*/)?[a-z0-9_][a-z0-9_.-]*(?::[a-z0-9_][a-z0-9_.-]*)?", re.I | re.ASCII)


def _post(path: str, body: bytes) -> dict:
    # Direct HTTPConnection ignores proxy settings and never follows redirects.
    try:
        with closing(HTTPConnection("127.0.0.1", 11434, timeout=90)) as conn:
            conn.request("POST", path, body, {"Content-Type": "application/json"})
            with conn.getresponse() as reply:
                if reply.status == 404:
                    raise ValueError("Local model not found. Choose an installed model from ollama list.")
                if reply.status != 200:
                    raise ValueError(f"Ollama returned HTTP {reply.status}. Check the local server and model.")
                raw = reply.read(_RESPONSE_LIMIT + 1)
    except TimeoutError:
        raise ValueError("Local Ollama timed out. Try a smaller model or shorter notes.") from None
    except (OSError, HTTPException):
        raise ValueError("Cannot reach local Ollama. Check that it is running on 127.0.0.1:11434.") from None

    if len(raw) > _RESPONSE_LIMIT:
        raise ValueError("Ollama response exceeds 1 MiB.")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        raise ValueError("Expected a JSON response from local Ollama.") from None
    if not isinstance(data, dict) or "error" in data:
        raise ValueError("Invalid Ollama response. Check the local server and model.")
    if data.get("remote_host") or data.get("remote_model"):
        raise ValueError("Choose an installed local Ollama model. Remote models are disabled.")
    return data


def propose(prompt: str, model: str) -> str:
    """Return untrusted generated text. The caller validates the proposal schema."""
    if not isinstance(model, str) or len(model) > 128 or not _NAME.fullmatch(model):
        raise ValueError("Specify an installed Ollama model by name, e.g. qwen3:4b.")
    if re.search(r"[:-]cloud(?:$|:)", model, re.I):
        raise ValueError("Choose a local Ollama model. Cloud models are disabled.")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Provide a nonempty prompt for Ollama.")
    if len(prompt) > _REQUEST_LIMIT:
        raise ValueError("Ollama request exceeds 64 KiB. Shorten the notes.")
    request = {
        "model": model, "prompt": prompt, "format": "json", "stream": False,
        "think": False, "truncate": False,
        "options": {"temperature": 0.2, "num_predict": 1024},
    }
    try:
        body = json.dumps(request, ensure_ascii=False).encode("utf-8")
    except UnicodeError:
        raise ValueError("Expected a valid UTF-8 prompt for Ollama.") from None
    if len(body) > _REQUEST_LIMIT:
        raise ValueError("Ollama request exceeds 64 KiB. Shorten the notes.")

    # Aliases can point to a hosted model. Check before sending any notes.
    info = _post("/api/show", json.dumps({"model": model}).encode())
    if not isinstance(info.get("details"), dict) or not info["details"]:
        raise ValueError("Cannot verify the local Ollama model. Check its installation.")
    data = _post("/api/generate", body)
    answer = data.get("response")
    if data.get("done") is not True or data.get("done_reason") == "length":
        raise ValueError("Ollama output was incomplete. Try shorter notes or a different model.")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Ollama returned no proposal. Try a model that supports JSON output.")
    return answer

#!/usr/bin/env python3
"""Ask a free, code-tuned LLM that is already hosted online. No key is needed.

Free hosts:
  horde   Code-tuned models on AI Horde, a network of volunteer workers.
  space   Qwen2.5-Coder-3B-Instruct (GGUF) on a public Hugging Face CPU Space.
  openai  Any OpenAI-compatible provider (for example a free API key from
          NVIDIA NIM, Cloudflare Workers AI or Nscale).

With --source auto (the default), the client picks the online code-tuned model
with the shortest queue on AI Horde. If no code model is online there, it uses
the Qwen2.5-Coder-3B-Instruct Space instead. The client uses only the Python
standard library.

Examples:
  python3 free_coder.py --list
  python3 free_coder.py "Write a Python function that reverses a list."
  python3 free_coder.py --source space "Write a Python function is_even(n)."
  python3 free_coder.py --source openai --base-url https://integrate.api.nvidia.com/v1 \
      --model qwen/qwen2.5-coder-7b-instruct --api-key-env NVIDIA_API_KEY "Say hi"
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

HORDE_STATUS_URL = "https://aihorde.net/api/v2/status/models?type=text"
HORDE_CHAT_URL = "https://oai.aihorde.net/v1/chat/completions"
SPACE_BASE = "https://frozena94-qwen2-5-coder-3b-gguf.hf.space"
SPACE_MODEL = "Qwen/Qwen2.5-Coder-3B-Instruct (GGUF Q4_K_M, HF Space)"
DEFAULT_SYSTEM = (
    "You are Qwen, a concise and accurate coding assistant. "
    "Answer with working code first, then a short explanation. "
    "Use fenced code blocks with the correct language tag."
)

# Model names of code-tuned LLMs (Qwen Coder, Codestral, CodeLlama, ...).
CODE_MODEL_PATTERN = re.compile(
    r"coder|codestral|codeqwen|codellama|code-llama|starcoder|granite.code|codegemma|deepseek.code|\bcode\b",
    re.IGNORECASE,
)


def _headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {"User-Agent": "free-coder-client/1.0"}
    if extra:
        headers.update(extra)
    return headers


def _get_json(url: str, timeout: float) -> object:
    req = urllib.request.Request(url, headers=_headers())
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def _post_json(
    url: str,
    payload: dict,
    timeout: float,
    headers: dict[str, str] | None = None,
) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=_headers({"Content-Type": "application/json", **(headers or {})}),
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


# -- AI Horde -------------------------------------------------------------


def list_horde_code_models(timeout: float = 25.0) -> list[dict]:
    """Return code-tuned AI Horde text models that have an online worker."""
    data = _get_json(HORDE_STATUS_URL, timeout)
    models: list[dict] = []
    for item in data:
        name = str(item.get("name", ""))
        if not CODE_MODEL_PATTERN.search(name):
            continue
        workers = int(item.get("count") or 0)
        if workers <= 0:
            continue
        models.append(
            {
                "id": name,
                "source": "horde",
                "workers": workers,
                "queued": float(item.get("queued") or 0.0),
                "eta": float(item.get("eta") or 0.0),
            }
        )
    models.sort(key=lambda model: (model["eta"], -model["workers"], model["id"]))
    return models


def ask_horde(
    prompt: str,
    model: str,
    system_prompt: str,
    max_tokens: int,
    temperature: float,
    timeout: float,
) -> tuple[str, str]:
    """Call a model on AI Horde through its OpenAI-compatible endpoint."""
    api_key = os.environ.get("AI_HORDE_API_KEY", "0000000000")
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": int(max_tokens),
        "temperature": float(temperature),
    }
    data = _post_json(
        HORDE_CHAT_URL,
        payload,
        timeout,
        headers={"Authorization": f"Bearer {api_key}"},
    )
    reply = data["choices"][0]["message"]["content"].strip()
    horde = data.get("x_horde") or {}
    queue = float(horde.get("queue_wait_seconds") or 0.0)
    info = (
        f"source=horde | model={data.get('model', model)} | "
        f"worker={horde.get('worker_name', '?')} | queue={queue:.2f}s"
    )
    return reply, info


# -- Hugging Face Space ---------------------------------------------------


def ask_space(
    prompt: str,
    system_prompt: str,
    max_tokens: int,
    temperature: float,
    timeout: float,
) -> tuple[str, str]:
    """Call Qwen2.5-Coder-3B-Instruct on the free CPU Space (Gradio API)."""
    # A sleeping Space wakes up when its page is loaded.
    try:
        req = urllib.request.Request(SPACE_BASE + "/", headers=_headers())
        with urllib.request.urlopen(req, timeout=min(timeout, 30)):
            pass
    except Exception:
        pass

    # The Space slider accepts 64 to 2048 tokens.
    space_tokens = max(64, min(2048, int(max_tokens)))
    payload = {
        "data": [prompt, [], system_prompt, space_tokens, float(temperature), 0.8, 1.05]
    }
    req = urllib.request.Request(
        SPACE_BASE + "/gradio_api/call/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers=_headers({"Content-Type": "application/json"}),
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=min(timeout, 60)) as resp:
        event_id = json.load(resp)["event_id"]

    req = urllib.request.Request(
        f"{SPACE_BASE}/gradio_api/call/chat/{event_id}", headers=_headers()
    )
    event = None
    complete = None
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data = line[5:].strip()
                if event == "error":
                    raise RuntimeError(f"Space error: {data}")
                if event == "complete":
                    complete = data
    if complete is None:
        raise RuntimeError("The Space closed without a complete answer.")

    result = json.loads(complete)
    conversation, status = result[0], result[1]
    reply = conversation[-1]["content"][0]["text"]
    return reply.strip(), f"source=space | model={SPACE_MODEL} | {status}"


# -- Any OpenAI-compatible provider --------------------------------------


def ask_openai(
    prompt: str,
    base_url: str,
    model: str,
    api_key_env: str,
    system_prompt: str,
    max_tokens: int,
    temperature: float,
    timeout: float,
) -> tuple[str, str]:
    """Call any OpenAI-compatible chat completions endpoint."""
    api_key = os.environ.get(api_key_env, "") if api_key_env else ""
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": int(max_tokens),
        "temperature": float(temperature),
    }
    url = base_url.rstrip("/") + "/chat/completions"
    data = _post_json(url, payload, timeout, headers=headers)
    reply = data["choices"][0]["message"]["content"].strip()
    return reply, f"source=openai | url={url} | model={data.get('model', model)}"


# -- CLI ------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ask a free, code-tuned LLM that is already hosted online. No key is needed.",
        epilog=(
            "Sources: auto (default) picks the online code-tuned model with the shortest "
            "AI Horde queue, or falls back to the Qwen2.5-Coder-3B-Instruct CPU Space. "
            "Use --list to see what is online now."
        ),
    )
    parser.add_argument("prompt", nargs="*", help="The question. If omitted, read it from standard input.")
    parser.add_argument("--list", action="store_true", help="List the free code-tuned models available now.")
    parser.add_argument(
        "--source",
        choices=("auto", "horde", "space", "openai"),
        default="auto",
        help="Where to send the request (default: auto).",
    )
    parser.add_argument("--model", default=None, help="Model id. Optional for auto and horde; required for openai.")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("FREE_CODER_BASE_URL"),
        help="OpenAI-compatible base URL for --source openai (or env FREE_CODER_BASE_URL).",
    )
    parser.add_argument(
        "--api-key-env",
        default="FREE_CODER_API_KEY",
        help="Environment variable that holds the API key for --source openai (default: FREE_CODER_API_KEY).",
    )
    parser.add_argument("--system", default=DEFAULT_SYSTEM, help="System prompt.")
    parser.add_argument("--max-tokens", type=int, default=256, help="Maximum reply length (default: 256).")
    parser.add_argument("--temperature", type=float, default=0.2, help="Sampling temperature (default: 0.2).")
    parser.add_argument("--timeout", type=float, default=300.0, help="Network timeout in seconds (default: 300).")
    return parser


def print_model_list() -> int:
    print("Free code-tuned models online now:\n")
    print("AI Horde (no key, volunteer workers):")
    try:
        models = list_horde_code_models()
    except Exception as exc:  # Network problems should not stop the listing.
        print(f"  (could not reach AI Horde: {exc})")
    else:
        if not models:
            print("  (no code-tuned model is online right now)")
        for item in models:
            print(
                f"  {item['id']:<44} workers={item['workers']}  queue={item['eta']:.0f}s"
            )
    print("\nHugging Face Space (no key):")
    print(f"  space  {SPACE_MODEL}")
    print("         CPU Space. Warm replies take a few seconds; the first reply after")
    print("         it wakes can take about 2 minutes.")
    print("\nOpenAI-compatible providers (need your own free key):")
    print("  Use --source openai --base-url URL --model MODEL --api-key-env ENV_VAR_NAME")
    return 0


def pick_model(source: str, model: str | None, timeout: float) -> tuple[str, str]:
    """Choose the source and model id for this request."""
    if source == "space":
        return "space", SPACE_MODEL
    if source == "openai":
        if not model:
            raise RuntimeError("--source openai needs --model (or set FREE_CODER_MODEL).")
        return "openai", model
    if source == "horde":
        if model:
            return "horde", model
        online = list_horde_code_models(timeout)
        if not online:
            raise RuntimeError(
                "No code-tuned model is online on AI Horde right now. "
                "Try --source space, or run --list to see what is online."
            )
        return "horde", online[0]["id"]

    # auto
    if model:
        if model.lower() in ("space", "qwen2.5-coder-3b", SPACE_MODEL.lower()):
            return "space", SPACE_MODEL
        return "horde", model
    try:
        online = list_horde_code_models(timeout)
    except Exception:
        online = []
    if online:
        return "horde", online[0]["id"]
    return "space", SPACE_MODEL


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list:
        return print_model_list()

    prompt = " ".join(args.prompt).strip()
    if not prompt:
        prompt = sys.stdin.read().strip()
    if not prompt:
        print("Error: give a prompt as an argument or on standard input.", file=sys.stderr)
        return 2

    model = args.model or os.environ.get("FREE_CODER_MODEL")
    try:
        if args.source == "openai" and not args.base_url:
            raise RuntimeError(
                "--source openai needs --base-url (or set FREE_CODER_BASE_URL)."
            )
        chosen_source, chosen_model = pick_model(args.source, model, min(args.timeout, 25.0))
        if chosen_source == "space":
            print(
                f"Using {chosen_model} on the free CPU Space. "
                "The first reply after it wakes can take about 2 minutes...",
                file=sys.stderr,
                flush=True,
            )
            reply, info = ask_space(
                prompt, args.system, args.max_tokens, args.temperature, args.timeout
            )
        elif chosen_source == "horde":
            print(f"Using {chosen_model} on AI Horde.", file=sys.stderr, flush=True)
            reply, info = ask_horde(
                prompt,
                chosen_model,
                args.system,
                args.max_tokens,
                args.temperature,
                args.timeout,
            )
        else:
            assert args.base_url is not None
            print(f"Using {chosen_model} at {args.base_url}.", file=sys.stderr, flush=True)
            reply, info = ask_openai(
                prompt,
                args.base_url,
                chosen_model,
                args.api_key_env,
                args.system,
                args.max_tokens,
                args.temperature,
                args.timeout,
            )
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:400]
        print(f"Error: HTTP {exc.code} from the host. {body}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError, RuntimeError, ValueError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(reply)
    print(f"\n[{info}]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

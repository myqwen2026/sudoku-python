# Free coder client

A small Python client that asks free, code-tuned LLMs that are already hosted online. It uses only the Python standard library. The default sources need no API key and no account.

## Usage

```bash
python3 free_coder.py --list
python3 free_coder.py "Write a Python function that reverses a list."
python3 free_coder.py --source space "Write a Python function is_even(n)."
python3 free_coder.py --model koboldcpp/Qwen3-Coder-Next "Explain Python generators."
echo "Fix this SQL query: SELECT name FORM users" | python3 free_coder.py
```

Options: `--max-tokens` (default 256), `--temperature` (default 0.2), `--system`, `--timeout` (default 300), `--model`, `--source`.

## Sources

| Source | What it calls | Speed | Account or key? |
| --- | --- | --- | --- |
| `auto` (default) | The online code-tuned model with the shortest AI Horde queue. If none is online, the Qwen 3B Space below. | Fast when AI Horde has a model | No |
| `horde` | Code-tuned models on AI Horde, a network of volunteer workers. The client asks the live list and keeps names such as Qwen Coder, Codestral, CodeLlama, StarCoder and Granite Code. | A few seconds when a worker is online | No (anonymous key `0000000000`) |
| `space` | Qwen2.5-Coder-3B-Instruct, GGUF Q4_K_M, on the public Hugging Face CPU Space `frozena94/qwen2.5-coder-3b-gguf` | Warm: a few seconds. First reply after it wakes: about 2 minutes. | No |
| `openai` | Any OpenAI-compatible `/chat/completions` endpoint. | Depends on the provider | Your own free key |

### AI Horde notes

- Availability changes as volunteers come and go. Run `--list` to see which code-tuned models are online right now.
- The exact `koboldcpp/Qwen2.5-Coder-3B-Instruct` model appears only when a volunteer serves it. Right now `koboldcpp/Qwen3-Coder-Next` is the online code model.
- For more priority, set `AI_HORDE_API_KEY` to a free key from https://aihorde.net/register.

### OpenAI-compatible providers

Some providers host free code models behind an OpenAI-compatible API and give free keys or trial credit. Pass the base URL, model id and the name of the environment variable that holds your key:

```bash
# NVIDIA NIM (free endpoint, rate limited; free NVIDIA account)
export NVIDIA_API_KEY="your-key"
python3 free_coder.py --source openai \
  --base-url https://integrate.api.nvidia.com/v1 \
  --model qwen/qwen2.5-coder-7b-instruct \
  --api-key-env NVIDIA_API_KEY "Write a binary search in Python."

# Nscale (hosts Qwen2.5-Coder-3B-Instruct; starter credit; free account)
export NSCALE_API_KEY="your-key"
python3 free_coder.py --source openai \
  --base-url https://inference.api.nscale.com/v1 \
  --model Qwen/Qwen2.5-Coder-3B-Instruct \
  --api-key-env NSCALE_API_KEY "Write a binary search in Python."
```

These providers need you to create an account and key. I did not call them from here, so check their current free limits and model names in their docs. You can also set `FREE_CODER_BASE_URL`, `FREE_CODER_MODEL` and `FREE_CODER_API_KEY` in the environment instead of the flags.

## Tested

- `--list` and the default `auto` path (AI Horde `koboldcpp/Qwen3-Coder-Next`): correct code, a few seconds per reply.
- `--source space` (Qwen2.5-Coder-3B-Instruct GGUF): correct code. First replies after the Space woke took about 121 seconds; a warm reply took 4.3 seconds at 11 tokens per second.
- `--source openai` pointed at AI Horde's OpenAI-compatible URL: works.
- `--source space` with `--max-tokens 48`: the client raises the request to the Space minimum of 64 tokens and the call works.
- `--source openai` without `--base-url`: prints a clear error and exits with code 1.

import http.client
import json
from queue import Empty, Queue
from threading import Thread

from .runtime import RunError, Turn

DEFAULT_MODEL = "qwen3:4b-instruct-2507-q4_K_M"
HOST = "127.0.0.1"
PORT = 11434
MODEL_DIGEST = "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
OPTIONS = {"num_ctx": 4096, "num_predict": 512, "temperature": 0, "seed": 42}
MAX_RESPONSE = 1024 * 1024
METRICS = (
    "load_duration", "prompt_eval_count", "prompt_eval_duration",
    "eval_count", "eval_duration", "total_duration",
)


def request(path: str, timeout: float, payload: dict | None = None) -> dict:
    result: Queue = Queue(maxsize=1)

    def exchange() -> None:
        connection = http.client.HTTPConnection(HOST, PORT, timeout=timeout)
        try:
            connection.request(
                "POST" if payload is not None else "GET", path,
                json.dumps(payload) if payload is not None else None,
                {"Content-Type": "application/json"},
            )
            response = connection.getresponse()
            if response.status != 200:
                raise RunError(f"ollama_http_{response.status}")
            body = response.read(MAX_RESPONSE + 1)
            if len(body) > MAX_RESPONSE:
                raise RunError("response_limit")
            data = json.loads(body)
            if not isinstance(data, dict):
                raise RunError("malformed_response")
            result.put(data)
        except RunError as error:
            result.put(error)
        except TimeoutError:
            result.put(RunError("model_timeout"))
        except (OSError, http.client.HTTPException):
            result.put(RunError("ollama_unavailable"))
        except (ValueError, RecursionError):
            result.put(RunError("malformed_response"))
        finally:
            connection.close()

    # A socket timeout limits inactivity. The queue also bounds the caller's total wait.
    Thread(target=exchange, daemon=True).start()
    try:
        value = result.get(timeout=timeout)
    except Empty:
        raise RunError("model_timeout") from None
    if isinstance(value, RunError):
        raise value
    return value


class OllamaModel:
    name = DEFAULT_MODEL

    def __init__(self, *, num_predict: int = OPTIONS["num_predict"]):
        if type(num_predict) is not int or num_predict < 1:
            raise ValueError("Generation cap must be a positive integer.")
        self.options = {**OPTIONS, "num_predict": num_predict}

    def verify_local_model(self, timeout: float) -> str:
        models = request("/api/tags", timeout).get("models")
        if not isinstance(models, list) or any(not isinstance(model, dict) for model in models):
            raise RunError("malformed_inventory")
        for model in models:
            if model.get("name") != self.name:
                continue
            digest = model.get("digest", "")
            if digest == MODEL_DIGEST:
                return digest
            raise RunError("unexpected_model_digest")
        raise RunError("approved_model_missing")

    def chat(
        self, messages: list[dict], tools: list[dict], timeout: float, *,
        response_schema: dict | None = None,
    ) -> Turn:
        response = request("/api/chat", timeout, {
            "model": self.name,
            "messages": messages,
            "tools": tools,
            "stream": False,
            "options": self.options,
            **({"format": response_schema} if response_schema is not None else {}),
        })
        message = response.get("message")
        if response.get("done") is not True or not isinstance(message, dict):
            raise RunError("malformed_response")
        content = message.get("content", "")
        calls = message.get("tool_calls", [])
        if not isinstance(content, str) or not isinstance(calls, list):
            raise RunError("malformed_response")
        if any(not isinstance(call, dict) for call in calls):
            raise RunError("malformed_response")
        if response.get("done_reason") == "length":
            raise RunError("generation_limit")
        metrics = {key: response[key] for key in METRICS if type(response.get(key)) is int}
        return Turn(content, calls, metrics)

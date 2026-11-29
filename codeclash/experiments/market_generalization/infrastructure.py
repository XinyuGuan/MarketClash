"""Transport and snapshot handling; no changes to the experimental protocol."""
import gzip
import shutil
import subprocess
import tempfile
from pathlib import Path


def response_error(response):
    """OpenRouter can return an error body with HTTP 200 after generation starts."""
    error = response.get("error")
    if error:
        return error
    choices = response.get("choices") or []
    for choice in choices:
        if choice.get("error"):
            return choice["error"]
    if not choices or not isinstance(choices[0].get("message"), dict):
        return {"code": "invalid_completion", "message": "Response has no completion message"}
    return None


def validate_response(response):
    from minisweagent.models.openrouter_model import OpenRouterAPIError, OpenRouterAuthenticationError
    error = response_error(response)
    if error:
        if not isinstance(error, dict):
            error = {"message": str(error)}
        exception = OpenRouterAuthenticationError if str(error.get("code")) == "401" else OpenRouterAPIError
        raise exception(f"OpenRouter response error {error.get('code')}: {error.get('message')}")
    # A real completion must still pass mini-SWE-agent's strict cost check.
    return response


def freeze_workspace(container, destination):
    """Pause agent processes, copy the full filesystem snapshot, then unpause.

    docker exec tar races background processes created by the agent. docker cp
    reads through the daemon and therefore works with the container paused.
    Publish only a complete archive; preserve stderr if copying fails.
    """
    destination = Path(destination)
    temporary = destination.with_name(destination.name + ".partial")
    subprocess.run(["docker", "pause", container], check=True, capture_output=True)
    try:
        with tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(
                ["docker", "cp", container + ":/workspace/.", "-"],
                stdout=subprocess.PIPE, stderr=errors,
            )
            try:
                with temporary.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", filename="") as archive:
                    shutil.copyfileobj(process.stdout, archive)
                returncode = process.wait()
            except BaseException:
                process.kill()
                process.wait()
                raise
            finally:
                process.stdout.close()
            errors.seek(0)
            error = errors.read()
            if returncode:
                destination.with_name(destination.name + ".stderr.txt").write_bytes(error)
                raise RuntimeError(f"Workspace snapshot failed ({returncode}): {error.decode(errors='replace')[-2000:]}")
        temporary.replace(destination)
    finally:
        # The caller also removes the container in its own finally block.
        try:
            subprocess.run(["docker", "unpause", container], check=True, capture_output=True)
        finally:
            temporary.unlink(missing_ok=True)

import json
import os
import shlex
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional

import httpx
import typer
from rich.console import Console
from rich.json import JSON
from rich.syntax import Syntax

app = typer.Typer(add_completion=False, rich_markup_mode="rich")
console = Console()

CONFIG_DIR = Path.home() / ".config" / "rq"
CONFIG_FILE = CONFIG_DIR / "config.json"
HISTORY_FILE = CONFIG_DIR / "history.json"
SAVED_FILE = CONFIG_DIR / "saved.json"

DEFAULT_CONFIG = {
    "profiles": {
        "default": {
            "base_url": "",
            "headers": {},
            "variables": {}
        }
    },
    "active_profile": "default",
    "github_token": "",
    "gist_id": ""
}


def ensure_config():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(json.dumps(DEFAULT_CONFIG, indent=2))
    if not HISTORY_FILE.exists():
        HISTORY_FILE.write_text(json.dumps([], indent=2))
    if not SAVED_FILE.exists():
        SAVED_FILE.write_text(json.dumps({}, indent=2))


def load_config() -> dict:
    ensure_config()
    return json.loads(CONFIG_FILE.read_text())


def save_config(config: dict):
    CONFIG_FILE.write_text(json.dumps(config, indent=2))


def load_history() -> list:
    ensure_config()
    return json.loads(HISTORY_FILE.read_text())


def save_history(history: list):
    HISTORY_FILE.write_text(json.dumps(history, indent=2))


def load_saved() -> dict:
    ensure_config()
    return json.loads(SAVED_FILE.read_text())


def save_saved(saved: dict):
    SAVED_FILE.write_text(json.dumps(saved, indent=2))


def parse_value(value: str) -> Any:
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    if value.lower() == "null":
        return None
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1]
    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value


def parse_items(items: List[str]) -> tuple[dict, dict, dict, dict]:
    body: dict = {}
    query: dict = {}
    headers: dict = {}
    raw_json: dict = {}

    for item in items:
        if ":=" in item:
            key, value = item.split(":=", 1)
            try:
                raw_json[key] = json.loads(value)
            except json.JSONDecodeError:
                raw_json[key] = value
        elif "==" in item:
            key, value = item.split("==", 1)
            query[key] = value
        elif "=" in item and not item.startswith(("http://", "https://")):
            key, value = item.split("=", 1)
            body[key] = parse_value(value)
        elif ":" in item and "=" not in item:
            key, value = item.split(":", 1)
            headers[key] = value

    return body, query, headers, raw_json


def resolve_url(url: str, base_url: str = "") -> str:
    if base_url and not url.startswith(("http://", "https://")):
        return f"{base_url.rstrip('/')}/{url.lstrip('/')}"
    return url


def apply_variables(text: str, variables: dict) -> str:
    for key, value in variables.items():
        text = text.replace(f"{{{{{key}}}}}", str(value))
    return text


def build_request(
    method: str,
    url: str,
    items: List[str],
    headers: dict,
    base_url: str = "",
    variables: dict = None
) -> tuple[str, str, dict, Optional[dict], dict]:
    if variables is None:
        variables = {}

    url = apply_variables(resolve_url(url, base_url), variables)
    body, query, item_headers, raw_json = parse_items(items)

    merged_headers = {**headers, **item_headers}
    for key, value in merged_headers.items():
        merged_headers[key] = apply_variables(value, variables)

    if body or raw_json:
        merged_body = {**body, **raw_json}
        if "content-type" not in [k.lower() for k in merged_headers.keys()]:
            merged_headers["Content-Type"] = "application/json"
        if "accept" not in [k.lower() for k in merged_headers.keys()]:
            merged_headers["Accept"] = "application/json"
    else:
        merged_body = None

    return method.upper(), url, merged_headers, merged_body, query


def format_latency_ms(latency: float) -> str:
    return f"{latency * 1000:.0f}"


def format_size(size: int) -> str:
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def render_response(
    response: httpx.Response,
    latency: float,
    verbose: bool = False,
    raw: bool = False
):
    status_color = "green" if 200 <= response.status_code < 300 else "red"
    console.print(
        f"[{status_color}]{response.status_code}[/{status_color}] {response.reason_phrase} | "
        f"{format_latency_ms(latency)} ms | {format_size(len(response.content))}"
    )

    if verbose:
        console.print("\n[bold]Request Headers:[/bold]")
        for key, value in response.request.headers.items():
            console.print(f"  {key}: {value}")
        console.print("\n[bold]Response Headers:[/bold]")
        for key, value in response.headers.items():
            console.print(f"  {key}: {value}")
        console.print()

    if raw:
        console.print(response.text)
    else:
        try:
            json_data = response.json()
            console.print(JSON(json.dumps(json_data, indent=2)))
        except (json.JSONDecodeError, ValueError):
            console.print(response.text)


def generate_curl_command(
    method: str,
    url: str,
    headers: dict,
    body: Optional[dict],
    query: dict
) -> str:
    parts = ["curl", "-X", method]

    for key, value in headers.items():
        parts.extend(["-H", shlex.quote(f"{key}: {value}")])

    if body:
        parts.extend(["-d", shlex.quote(json.dumps(body))])

    if query:
        query_str = "&".join(f"{k}={v}" for k, v in query.items())
        url = f"{url}?{query_str}"

    parts.append(shlex.quote(url))
    return " ".join(parts)


def add_to_history(entry: dict):
    history = load_history()
    history.insert(0, entry)
    history = history[:50]
    save_history(history)
    sync_history_to_gist()


def sync_history_to_gist():
    config = load_config()
    token = config.get("github_token", "")
    gist_id = config.get("gist_id", "")

    if not token:
        return

    history = load_history()
    content = json.dumps(history, indent=2)

    try:
        if gist_id:
            url = f"https://api.github.com/gists/{gist_id}"
            response = httpx.patch(
                url,
                headers={"Authorization": f"token {token}"},
                json={
                    "files": {
                        "rq_history.json": {
                            "content": content
                        }
                    }
                }
            )
        else:
            url = "https://api.github.com/gists"
            response = httpx.post(
                url,
                headers={"Authorization": f"token {token}"},
                json={
                    "description": "rq HTTP client history",
                    "public": False,
                    "files": {
                        "rq_history.json": {
                            "content": content
                        }
                    }
                }
            )
            if response.status_code == 201:
                gist_data = response.json()
                config["gist_id"] = gist_data["id"]
                save_config(config)
                console.print(f"[green]History synced to new Gist: {gist_data['html_url']}[/green]")
                return

        if response.status_code in [200, 201]:
            console.print("[green]History synced to GitHub Gist[/green]")
        elif response.status_code == 401:
            console.print("\n[bold red]╔════════════════════════════════════════╗[/bold red]")
            console.print("[bold red]║     Invalid access token               ║[/bold red]")
            console.print("[bold red]╚════════════════════════════════════════╝[/bold red]\n")
            console.print("Please run 'rq login' to update your token.")
        else:
            console.print(f"[yellow]Failed to sync history: {response.status_code}[/yellow]")
    except Exception as e:
        console.print(f"[yellow]Failed to sync history: {e}[/yellow]")


def load_history_from_gist():
    config = load_config()
    token = config.get("github_token", "")
    gist_id = config.get("gist_id", "")

    if not token or not gist_id:
        return None

    try:
        url = f"https://api.github.com/gists/{gist_id}"
        response = httpx.get(
            url,
            headers={"Authorization": f"token {token}"}
        )

        if response.status_code == 200:
            gist_data = response.json()
            if "rq_history.json" in gist_data["files"]:
                content = gist_data["files"]["rq_history.json"]["content"]
                return json.loads(content)
    except Exception as e:
        console.print(f"[yellow]Failed to load history from Gist: {e}[/yellow]")

    return None


def execute_request(
    method: str,
    url: str,
    items: List[str],
    bearer: Optional[str] = None,
    basic: Optional[str] = None,
    curl: bool = False,
    timeout: float = 15.0,
    verbose: bool = False,
    raw: bool = False,
    output: Optional[str] = None,
    env: Optional[str] = None
):
    config = load_config()
    profile_name = env or config.get("active_profile", "default")
    profile = config["profiles"].get(profile_name, config["profiles"]["default"])

    if not url:
        console.print("[red]Error: URL is required[/red]")
        raise typer.Exit(1)

    if method is None:
        method = "GET"

    headers = profile.get("headers", {}).copy()
    variables = profile.get("variables", {})

    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"

    if basic:
        import base64
        credentials = base64.b64encode(basic.encode()).decode()
        headers["Authorization"] = f"Basic {credentials}"

    items = items or []
    method, url, merged_headers, body, query = build_request(
        method, url, items, headers, profile.get("base_url", ""), variables
    )

    if curl:
        curl_cmd = generate_curl_command(method, url, merged_headers, body, query)
        console.print(curl_cmd)
        raise typer.Exit()

    start = datetime.now()
    try:
        response = httpx.request(
            method=method,
            url=url,
            headers=merged_headers,
            json=body,
            params=query,
            timeout=timeout,
            follow_redirects=True
        )
    except httpx.TimeoutException:
        console.print("[red]Error: Request timed out[/red]")
        raise typer.Exit(1)
    except httpx.RequestError as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)

    latency = (datetime.now() - start).total_seconds()

    if output:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_bytes(response.content)
        console.print(f"Response saved to [green]{output}[/green]")
    else:
        render_response(response, latency, verbose, raw)

    add_to_history({
        "timestamp": datetime.now().isoformat(),
        "method": method,
        "url": url,
        "status": response.status_code,
        "latency_ms": round(latency * 1000, 2)
    })


@app.command()
def request(
    method: Optional[str] = typer.Argument(None, help="HTTP method (GET, POST, PUT, DELETE, etc.)"),
    url: Optional[str] = typer.Argument(None, help="Request URL"),
    items: List[str] = typer.Argument(None, help="Request items (key=value, key==value, Header:Value, key:=json)"),
    bearer: Optional[str] = typer.Option(None, "--bearer", help="Bearer token for authentication"),
    basic: Optional[str] = typer.Option(None, "--basic", help="Basic auth (user:password)"),
    curl: bool = typer.Option(False, "--curl", help="Print equivalent curl command"),
    timeout: float = typer.Option(15.0, "--timeout", help="Request timeout in seconds"),
    verbose: bool = typer.Option(False, "-v", "--verbose", help="Show headers"),
    raw: bool = typer.Option(False, "--raw", help="Output raw response body"),
    output: Optional[str] = typer.Option(None, "-o", "--output", help="Save response to file"),
    env: Optional[str] = typer.Option(None, "-e", "--env", help="Environment profile to use")
):
    if method and not url and method.startswith(("http://", "https://")):
        url = method
        method = None

    execute_request(method, url, items, bearer, basic, curl, timeout, verbose, raw, output, env)


@app.command()
def save(
    name: str = typer.Argument(..., help="Name for the saved request"),
    method: Optional[str] = typer.Argument(None, help="HTTP method"),
    url: Optional[str] = typer.Argument(None, help="Request URL"),
    items: List[str] = typer.Argument(None, help="Request items")
):
    if not url:
        console.print("[red]Error: URL is required[/red]")
        raise typer.Exit(1)

    if method is None:
        method = "GET"

    saved = load_saved()
    saved[name] = {
        "method": method,
        "url": url,
        "items": items or []
    }
    save_saved(saved)
    console.print(f"Request '[green]{name}[/green]' saved")


@app.command()
def run(
    name: str = typer.Argument(..., help="Name of saved request"),
    items: List[str] = typer.Argument(None, help="Override items")
):
    saved = load_saved()
    if name not in saved:
        console.print(f"[red]Error: Saved request '{name}' not found[/red]")
        raise typer.Exit(1)

    req_data = saved[name]
    merged_items = req_data["items"] + (items or [])

    execute_request(req_data["method"], req_data["url"], merged_items)


@app.command()
def list():
    config = load_config()
    saved = load_saved()

    console.print("[bold]Active Profile:[/bold]")
    console.print(f"  {config.get('active_profile', 'default')}\n")

    console.print("[bold]Available Profiles:[/bold]")
    for name in config["profiles"].keys():
        console.print(f"  {name}")

    console.print("\n[bold]Saved Requests:[/bold]")
    if saved:
        for name, data in saved.items():
            console.print(f"  {name}: {data['method']} {data['url']}")
    else:
        console.print("  (none)")


@app.command()
def env(
    action: str = typer.Argument(..., help="Action: use, list, add, remove"),
    name: Optional[str] = typer.Argument(None, help="Profile name"),
    base_url: Optional[str] = typer.Option(None, "--base-url", help="Base URL for profile"),
    header: Optional[List[str]] = typer.Option(None, "--header", help="Header in format Key:Value"),
    variable: Optional[List[str]] = typer.Option(None, "--variable", help="Variable in format key=value")
):
    config = load_config()

    if action == "list":
        console.print("[bold]Available Profiles:[/bold]")
        for name, data in config["profiles"].items():
            active = " (active)" if name == config["active_profile"] else ""
            console.print(f"  {name}{active}")
            if data.get("base_url"):
                console.print(f"    base_url: {data['base_url']}")
            if data.get("headers"):
                console.print(f"    headers: {data['headers']}")
            if data.get("variables"):
                console.print(f"    variables: {data['variables']}")

    elif action == "use":
        if not name:
            console.print("[red]Error: Profile name required[/red]")
            raise typer.Exit(1)
        if name not in config["profiles"]:
            console.print(f"[red]Error: Profile '{name}' not found[/red]")
            raise typer.Exit(1)
        config["active_profile"] = name
        save_config(config)
        console.print(f"Now using profile '[green]{name}[/green]'")

    elif action == "add":
        if not name:
            console.print("[red]Error: Profile name required[/red]")
            raise typer.Exit(1)
        profile = {"base_url": base_url or "", "headers": {}, "variables": {}}
        if header:
            for h in header:
                if ":" in h:
                    key, value = h.split(":", 1)
                    profile["headers"][key] = value
        if variable:
            for v in variable:
                if "=" in v:
                    key, value = v.split("=", 1)
                    profile["variables"][key] = value
        config["profiles"][name] = profile
        save_config(config)
        console.print(f"Profile '[green]{name}[/green]' added")

    elif action == "remove":
        if not name:
            console.print("[red]Error: Profile name required[/red]")
            raise typer.Exit(1)
        if name not in config["profiles"]:
            console.print(f"[red]Error: Profile '{name}' not found[/red]")
            raise typer.Exit(1)
        if name == config["active_profile"]:
            config["active_profile"] = "default"
        del config["profiles"][name]
        save_config(config)
        console.print(f"Profile '[green]{name}[/green]' removed")

    else:
        console.print(f"[red]Error: Unknown action '{action}'[/red]")
        console.print("Valid actions: use, list, add, remove")
        raise typer.Exit(1)


@app.command()
def history():
    history = load_history()
    config = load_config()

    if not history:
        console.print("No history yet")
        return

    console.print("[bold]Recent Requests:[/bold]\n")

    for i, entry in enumerate(history[:20]):
        timestamp = entry["timestamp"][:19].replace("T", " ")
        console.print(f"[{i}] {timestamp} | {entry['method']} {entry['url']}")
        console.print(f"    Status: {entry['status']} | Latency: {entry['latency_ms']}ms\n")

    token = config.get("github_token", "")
    gist_id = config.get("gist_id", "")

    if token:
        if gist_id:
            console.print("[green]✓ History synced to GitHub Gist[/green]")
            console.print(f"  Gist: https://gist.github.com/{gist_id}")
        else:
            console.print("[yellow]⚠ Logged in to GitHub but no Gist created yet[/yellow]")
            console.print("  Will be created on next sync")
    else:
        console.print("[yellow]⚠ History not synced to GitHub[/yellow]")
        console.print("  Run 'rq login' to enable sync")


@app.command()
def login():
    console.print("[bold]GitHub Login for rq History Sync[/bold]\n")
    console.print("1. Go to https://github.com/settings/tokens")
    console.print("2. Click 'Generate new token (classic)'")
    console.print("3. Give it a name like 'rq-history'")
    console.print("4. Select the 'gist' scope")
    console.print("5. Generate and copy the token\n")

    token = typer.prompt("Enter your GitHub personal access token")

    console.print("\nVerifying token...")
    try:
        response = httpx.get(
            "https://api.github.com/user",
            headers={"Authorization": f"token {token}"}
        )

        if response.status_code == 401:
            console.print("\n[bold red]╔════════════════════════════════════════╗[/bold red]")
            console.print("[bold red]║     Invalid access token               ║[/bold red]")
            console.print("[bold red]╚════════════════════════════════════════╝[/bold red]\n")
            console.print("Please check your token and try again.")
            raise typer.Exit(1)

        if response.status_code != 200:
            console.print(f"\n[red]Error verifying token: {response.status_code}[/red]")
            raise typer.Exit(1)

    except httpx.RequestError as e:
        console.print(f"\n[red]Error connecting to GitHub: {e}[/red]")
        raise typer.Exit(1)

    config = load_config()
    config["github_token"] = token
    save_config(config)

    console.print("\n[green]Successfully logged in to GitHub![/green]")
    console.print("Your history will now be synced to a private GitHub Gist after each request.")
    sync_history_to_gist()


@app.command()
def logout():
    config = load_config()
    config["github_token"] = ""
    config["gist_id"] = ""
    save_config(config)

    console.print("[green]Successfully logged out. History sync disabled.[/green]")


@app.command()
def sync():
    console.print("Syncing history to GitHub Gist...")
    sync_history_to_gist()


@app.command()
def account():
    config = load_config()
    token = config.get("github_token", "")
    gist_id = config.get("gist_id", "")

    console.print("[bold]GitHub Account Status[/bold]\n")

    if token:
        console.print("[green]Status: Logged in[/green]")
        if gist_id:
            console.print(f"Gist ID: {gist_id}")
            console.print(f"Gist URL: https://gist.github.com/{gist_id}")
        else:
            console.print("No Gist created yet (will be created on first sync)")
    else:
        console.print("[yellow]Status: Not logged in[/yellow]")
        console.print("\nTo enable history sync, run:")
        console.print("  rq login")


@app.command()
def update():
    import subprocess

    console.print("[bold]Updating rq...[/bold]\n")

    try:
        result = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            capture_output=True,
            text=True,
            cwd=Path(__file__).parent
        )

        if result.returncode != 0:
            console.print("[red]Error: Not in a git repository[/red]")
            console.print("Please update manually by running:")
            console.print("  git pull")
            raise typer.Exit(1)

        console.print("Resetting to HEAD...")
        subprocess.run(
            ["git", "reset", "--hard", "HEAD"],
            check=True,
            cwd=Path(__file__).parent
        )

        console.print("Pulling latest changes...")
        subprocess.run(
            ["git", "pull"],
            check=True,
            cwd=Path(__file__).parent
        )

        console.print("\n[green]Successfully updated rq![/green]")
    except subprocess.CalledProcessError as e:
        console.print(f"[red]Error during update: {e}[/red]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def replay(index: int = typer.Argument(..., help="History index to replay")):
    history = load_history()
    if index < 0 or index >= len(history):
        console.print(f"[red]Error: Invalid history index {index}[/red]")
        raise typer.Exit(1)

    entry = history[index]
    execute_request(entry["method"], entry["url"], [])


def main():
    import sys
    if len(sys.argv) == 1:
        sys.argv.append("--help")
    elif len(sys.argv) >= 2 and sys.argv[1] not in ["request", "save", "run", "list", "env", "history", "replay", "login", "logout", "sync", "account", "update"]:
        sys.argv.insert(1, "request")
    app()

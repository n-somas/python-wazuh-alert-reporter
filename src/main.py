import os
from pathlib import Path
from datetime import datetime

import requests
import urllib3
from dotenv import load_dotenv


# Lädt Zugangsdaten und Einstellungen aus der lokalen .env-Datei
load_dotenv()


def get_env_value(name: str) -> str:
    """
    Liest einen Wert aus der .env-Datei.
    Wenn der Wert fehlt, wird eine verständliche Fehlermeldung ausgegeben.
    """
    value = os.getenv(name)

    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")

    return value


def get_verify_ssl() -> bool:
    """
    Prüft, ob SSL-Zertifikate verifiziert werden sollen.
    Im lokalen Wazuh-Lab ist VERIFY_SSL meistens false.
    """
    value = os.getenv("VERIFY_SSL", "false").lower()
    return value in ("true", "1", "yes")


def authenticate(wazuh_url: str, username: str, password: str, verify_ssl: bool) -> str:
    """
    Meldet sich an der Wazuh API an und gibt einen Token zurück.
    """
    auth_url = f"{wazuh_url}/security/user/authenticate?raw=true"

    response = requests.get(
        auth_url,
        auth=(username, password),
        verify=verify_ssl,
        timeout=10
    )

    response.raise_for_status()

    token = response.text.strip()

    if not token:
        raise RuntimeError("Authentication successful, but no token was returned.")

    return token


def api_get(wazuh_url: str, token: str, endpoint: str, verify_ssl: bool) -> dict:
    """
    Führt einen GET-Request gegen die Wazuh API aus.
    """
    url = f"{wazuh_url}{endpoint}"

    headers = {
        "Authorization": f"Bearer {token}"
    }

    response = requests.get(
        url,
        headers=headers,
        verify=verify_ssl,
        timeout=10
    )

    response.raise_for_status()

    return response.json()


def extract_agents(api_response: dict) -> list:
    """
    Holt die Agent-Liste aus der Wazuh-API-Antwort.
    """
    return api_response.get("data", {}).get("affected_items", [])


def print_agent_report(agents: list) -> None:
    """
    Gibt eine einfache Agent-Übersicht in der Konsole aus.
    """
    active_agents = [agent for agent in agents if agent.get("status") == "active"]
    disconnected_agents = [agent for agent in agents if agent.get("status") == "disconnected"]

    print()
    print("Wazuh Agent Report")
    print("==================")
    print(f"Total agents:        {len(agents)}")
    print(f"Active agents:       {len(active_agents)}")
    print(f"Disconnected agents: {len(disconnected_agents)}")
    print()

    print("Agents")
    print("------")

    for agent in agents:
        agent_id = agent.get("id", "unknown")
        name = agent.get("name", "unknown")
        ip = agent.get("ip", "unknown")
        status = agent.get("status", "unknown")
        os_name = agent.get("os", {}).get("name", "unknown")
        os_version = agent.get("os", {}).get("version", "")

        print(f"- ID: {agent_id} | Name: {name} | IP: {ip} | Status: {status} | OS: {os_name} {os_version}")


def create_markdown_report(agents: list) -> Path:
    """
    Erstellt einen einfachen Markdown-Report im Ordner reports.
    """
    reports_dir = Path("reports")
    reports_dir.mkdir(exist_ok=True)

    report_path = reports_dir / "wazuh-agent-report.md"

    active_agents = [agent for agent in agents if agent.get("status") == "active"]
    disconnected_agents = [agent for agent in agents if agent.get("status") == "disconnected"]

    lines = [
        "# Wazuh Agent Report",
        "",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## Summary",
        "",
        f"- Total agents: {len(agents)}",
        f"- Active agents: {len(active_agents)}",
        f"- Disconnected agents: {len(disconnected_agents)}",
        "",
        "## Agents",
        "",
        "| ID | Name | IP | Status | Operating System |",
        "|---|---|---|---|---|",
    ]

    for agent in agents:
        agent_id = agent.get("id", "unknown")
        name = agent.get("name", "unknown")
        ip = agent.get("ip", "unknown")
        status = agent.get("status", "unknown")
        os_name = agent.get("os", {}).get("name", "unknown")
        os_version = agent.get("os", {}).get("version", "")

        lines.append(f"| {agent_id} | {name} | {ip} | {status} | {os_name} {os_version} |")

    report_path.write_text("\n".join(lines), encoding="utf-8")

    return report_path


def main() -> None:
    """
    Einstiegspunkt des Programms.
    """
    wazuh_url = get_env_value("WAZUH_URL")
    username = get_env_value("WAZUH_USER")
    password = get_env_value("WAZUH_PASSWORD")
    verify_ssl = get_verify_ssl()

    if not verify_ssl:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    print("Connecting to Wazuh API...")

    token = authenticate(
        wazuh_url=wazuh_url,
        username=username,
        password=password,
        verify_ssl=verify_ssl
    )

    print("Authentication successful.")

    agents_response = api_get(
        wazuh_url=wazuh_url,
        token=token,
        endpoint="/agents",
        verify_ssl=verify_ssl
    )

    agents = extract_agents(agents_response)

    print_agent_report(agents)

    report_path = create_markdown_report(agents)

    print()
    print(f"Markdown report created: {report_path}")


if __name__ == "__main__":
    main()
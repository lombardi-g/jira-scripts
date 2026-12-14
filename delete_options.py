import os
import time
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv

load_dotenv()

JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")
JIRA_EMAIL = os.getenv("JIRA_EMAIL")
JIRA_BASE_URL = os.getenv("JIRA_BASE_URL", "").rstrip("/")
JIRA_FIELD_NUMBER = os.getenv("JIRA_FIELD_NUMBER")
JIRA_CONTEXT_ID = os.getenv("JIRA_CONTEXT_ID")

if not all([JIRA_API_TOKEN, JIRA_EMAIL, JIRA_BASE_URL, JIRA_FIELD_NUMBER, JIRA_CONTEXT_ID]):
    raise ValueError("Missing one or more required environment variables in .env")

FIELD_ID = (
    JIRA_FIELD_NUMBER
    if JIRA_FIELD_NUMBER.startswith("customfield_")
    else f"customfield_{JIRA_FIELD_NUMBER}"
)

AUTH = HTTPBasicAuth(JIRA_EMAIL, JIRA_API_TOKEN)
HEADERS = {"Accept": "application/json"}
BASE_OPTION_URL = f"{JIRA_BASE_URL}/rest/api/3/field/{FIELD_ID}/context/{JIRA_CONTEXT_ID}/option"


def get_all_options():
    options = []
    start_at = 0
    max_results = 100

    while True:
        params = {"startAt": start_at, "maxResults": max_results}
        response = requests.get(BASE_OPTION_URL, headers=HEADERS, auth=AUTH, params=params)
        response.raise_for_status()
        data = response.json()

        batch = data.get("values", [])
        options.extend(batch)

        if data.get("isLast", True) or not batch:
            break

        start_at += len(batch)

    return options


def delete_option(option_id, option_value):
    url = f"{BASE_OPTION_URL}/{option_id}"

    while True:
        response = requests.delete(url, headers=HEADERS, auth=AUTH)

        if response.status_code == 204:
            print(f"Deleted: {option_value} (ID: {option_id})")
            return True
        elif response.status_code == 404:
            # Happens if a cascading child option was already removed with its parent
            print(f"Skipped (already deleted): {option_value} (ID: {option_id})")
            return True
        elif response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", 5))
            print(f"Rate limited. Waiting {retry_after}s...")
            time.sleep(retry_after)
        else:
            print(f"Failed to delete {option_value} (ID: {option_id}): {response.status_code} - {response.text}")
            return False


def main():
    print(f"Fetching options for {FIELD_ID} (Context: {JIRA_CONTEXT_ID})...")
    options = get_all_options()

    if not options:
        print("No options found. Context is already clean.")
        return

    print(f"Found {len(options)} option(s).")
    confirm = input("Type 'yes' to permanently delete all of them: ").strip().lower()
    if confirm != "yes":
        print("Aborted.")
        return

    deleted_count = 0
    for opt in options:
        if delete_option(opt["id"], opt.get("value", "Unnamed")):
            deleted_count += 1

    print(f"\nDone. Processed {deleted_count}/{len(options)} options.")


if __name__ == "__main__":
    main()
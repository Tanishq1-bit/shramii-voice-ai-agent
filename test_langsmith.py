import os
from dotenv import load_dotenv

load_dotenv(override=True)

from langsmith import Client

print("Endpoint:", os.getenv("LANGSMITH_ENDPOINT"))
print("Project:", os.getenv("LANGSMITH_PROJECT"))
print("Key present:", bool(os.getenv("LANGSMITH_API_KEY")))

try:
    client = Client()
    projects = list(client.list_projects(limit=3))
    print("SUCCESS: LangSmith authentication works")
    for project in projects:
        print(project.name)
except Exception as e:
    print("FAILED:", repr(e))
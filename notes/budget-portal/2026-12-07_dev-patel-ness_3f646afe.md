---
id: "3f646afe-8a2f-4b78-b703-37f529cf98da"
title: "UI portal for team/budget management"
author: "dev-patel-ness"
project: "budget-portal"
branch: ""
session_start: "2026-12-02T08:49:26.062Z"
session_end: "2026-12-07T06:03:53.027Z"
exported_at: "2026-12-10T06:28:20+00:00"
summarizer: "offline"
prompts: 23
files: ["run.bat", "README.md", "app/main.py", "static/app.js", "app/importer.py", "app/__init__.py", "static/index.html", "tests/test_importer.py", "tests/test_api.py", "tests/__init__.py", ".env.example", "tests/test_move.py", "tests/test_keys.py"]
---
# UI portal for team/budget management

## Goal
see what i was thinking is to make a diff UI portal for adding team, user or allocating budgets to diff users instead of doing it manually in litellm , so what your pov on this is it better to make some UI portal for easy managenet or to use litellm only

## Follow-up requests
- LiteLLM stays the source of truth for teams, users, keys and budgets. The portal only calls LiteLLM's API
- see you are not able to understand , what i mean is to create UI which is very user freindly by just clicking on some plus icon we can create a user allocate him some budget , in similar way we can cr
- yes build the prototype
- Connect to LiteLLM
- in which folder did you make changes
- @"~\OneDrive - Ness Digital Engineering\Desktop\AIOffice\budgetFolder/"
- in my system running script is not enabled and uvicorn is not install what to do
- check the error
- i want to how ui portal will track the usage
- later we will decide do we want to add usage screen or not first tell me how sso login work in litellm
- ... and 12 more

## Important files
- `run.bat`
- `README.md`
- `app/main.py`
- `static/app.js`
- `app/importer.py`
- `app/__init__.py`
- `static/index.html`
- `tests/test_importer.py`
- `tests/test_api.py`
- `tests/__init__.py`
- `.env.example`
- `tests/test_move.py`
- `tests/test_keys.py`

## Tools used
Edit x42, mcp__Claude_Browser__browser_batch x30, PowerShell x20, Bash x18, Write x17, mcp__plugin_context7_context7__query-docs x11, Read x7, Grep x7, mcp__terminal__read_terminal x6, Artifact x5

## Where it ended (last reply from Claude)
You need access in three places: **Microsoft Entra ID** for the login, **AWS** for the load balancer, and **LiteLLM** for the portal's own key. In most companies you won't have all of it yourself, so below is exactly what to ask for.

## 1. Microsoft Entra ID (the company's Microsoft login)

| What needs doing | Access needed | Usually held by |
|---|---|---|
| Register an app for the portal and create a client secret | **Application Developer** role, or the tenant setting that lets normal users register apps (often turned off in companies) | You, if allowed; otherwise IT |
| Turn on **"Assignment required"** and assign the admin group to the app | **Cloud Application Administrator** or **Application Administrator**, or being an owner of the app | IT |
| Create the group (e.g. "LLM-Budget-Admins") and add people | **Groups Administrator**, or permission to create security groups | IT |
| Approve the login permissions (`openid`, `email`, `profile`) | Usually none. If your company has turned off users approving apps themselves, an admin must approve it once (**Cloud Application Administrator**) | IT |

**License note:** assigning a **group** to an app needs **Entra ID P1** (included in Microsoft 365 E3/E5, which Ness very likely has). Without it, people have to be assigned one by one.

**What you get back from IT:**
- Tenant ID
- Client ID
- Client secret
- Confirmation that the redirect URL `https://<portal-url>/oauth2/idpresponse` is registered

## 2. AWS (where the load bala

_Offline summary: built without a model. Set up Claude API access for a better note._

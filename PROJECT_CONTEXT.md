# Travel Planner — Handoff

## Project

The Japanese app `旅の余白` is at `/home/s1324118/travel-planner`. It creates personalized Japan travel itineraries with the OpenAI Responses API. The front end is `public/index.html`; `server.py` is the Python server for this Cloud Shell environment; `server.mjs` is the Node alternative.

## Run and preview

- Start from the project folder with `python3 server.py` (port 8080).
- In Cloud Shell, get the current preview URL with `cloudshell get-web-preview-url --port 8080`. The current URL may expire: `https://8080-cs-405077568180-default.cs-asia-east1-duck.cloudshell.dev` (if unavailable, regenerate it).
- The server was running in the previous session. Restart it if port 8080 is no longer serving.

## API setup and security

- The API key is in `.env`, which is excluded by `.gitignore`; never print or expose its contents.
- The key was pasted into chat and should be treated as exposed. Remind the user to revoke it and replace it with a fresh key in `.env` before continued use. Restart `server.py` after changing `.env`.
- The user's project only listed `gpt-6-luna`; `gpt-4o-mini` returned HTTP 403. The configured model is `gpt-6-luna`.

## Last known state

- Python server and OpenAI Responses API integration are working.
- A Kyoto, 2-day sample request returned a valid plan (98,000 yen estimate, 8 items on day one).
- The user wants the app to remain viewable and to pick up from this state in the next session.

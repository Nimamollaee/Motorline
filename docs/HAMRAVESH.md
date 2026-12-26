# Deploy on Hamravesh Darkube

## Prepare the Git source

Use a private GitHub or HamGit repository accessible to your course staff. The repository root must contain Dockerfile. If starting from the source ZIP, extract it, enter the Motorline directory and run the following commands. Replace the illustrative remote with the empty repository you control. Use your Git credential manager or SSH for authentication.

```bash
git init -b main
git add .
git status --short
git commit -m "Build daily car preference voice interviews and spoken tests"
git remote add origin https://github.com/YOUR-ACCOUNT/YOUR-REPOSITORY.git
git push -u origin main
```

Before pushing, check that pass.txt, runtime databases, .env files and private recordings are absent. Only synthetic evaluation data belongs in Git. Give the course staff read access through the repository's collaborator settings.

## Create the app

Before deploying, run the [native audio compatibility check](GEMINI-AUDIO.md) with the intended GapGPT account. If it fails, do not claim a successful Gemini-only deployment.

1. In [Hamravesh Console](https://console.hamravesh.com), select the intended organization and project. In Darkube choose [Git source](https://docs.hamravesh.com/products/darkube/create/git-repo/intro/) (منبع گیت), connect the selected repository, select main and the root Dockerfile.
2. Select a Linux x86-64 plan with one replica and enough memory for the app. A 1 GiB memory allocation is a reasonable starting point. Review plan charges before creating resources. Use the Dockerfile startup command. Keep a single replica and the included single Uvicorn worker.
3. Add a [persistent disk](https://docs.hamravesh.com/products/darkube/manage/disk/) mounted at `/data`. The entry point prepares the directory for UID 10001, then drops root privileges. If the platform enforces a non-root identity, make the disk writable to that identity. Monitor disk usage as WAV files accumulate.
4. Set the [runtime environment variables](https://docs.hamravesh.com/products/darkube/create/git-repo/settings/envs/) below. Enter sensitive values privately in the console. Keep them out of source, CI logs and Docker build arguments.
5. Set the [TCP container port](https://docs.hamravesh.com/products/darkube/create/git-repo/settings/ports/) to 8000 and name it `http`. Set the HTTP health path to `/healthz`. Use a [Darkube subdomain](https://docs.hamravesh.com/products/darkube/create/git-repo/settings/domain-address/) with a valid TLS certificate and HTTPS redirect. The app handles authentication. Applying a second Basic Auth layer to the whole domain would also lock the public review page.
6. Deploy. Confirm that `/healthz` returns the JSON object `{"ok":true}`. Open the HTTPS root, sign in as `operator`, and run the four cases. Read the engine and location shown beside the result. The initial bundled report is offline until a new evaluation completes. After a real run, verify that the report identifies prompt v7 and Gemini via GapGPT.
7. Open the public HTTPS path `/review` in a signed-out browser. Check for Gemini, the Hamravesh label, four playable calls, the SQL row and all outcomes. Confirm that `/api/state` returns HTTP 401 when signed out. Restart the app once and verify that the call history persists.

| Variable | Setting |
| --- | --- |
| GAPGPT_API_KEY | Required secret, entered privately |
| DASHBOARD_PASSWORD | Required independent random password with at least 16 characters, preferably 24 or more |
| MODE | gemini |
| HOSTED | 1 |
| RUN_LOCATION | Hamravesh |
| PORT | 8000 |
| DATA_DIR | /data |
| TZ_NAME | Asia/Tehran |
| DAILY_AT | 10:00 |
| DAILY_SIMULATIONS | 0 for browser recipients only, 1 to seed the four autonomous synthetic callers with recurring API usage |
| GEMINI_MODEL | gemini-2.5-flash, or another supported Gemini model on your account |
| ASR_MODEL | Defaults to GEMINI_MODEL (gemini-2.5-flash). Only Gemini models are accepted; native WAV input must be supported. |

Only the two secrets are mandatory overrides for the provided image. The hosted Dockerfile targets Gemini. Local offline testing uses the Python launcher. The image uses Python 3.12. A Windows laptop running 3.13 can use this same image. To check a local container with both secrets already exported, run the following commands.

```bash
docker build -t motorline .
docker run --rm -p 127.0.0.1:8000:8000 -v motorline-data:/data -e GAPGPT_API_KEY -e DASHBOARD_PASSWORD -e RUN_LOCATION=LocalContainer motorline
```

If the provider returns HTTP 401, verify the runtime key. For 402 check credit. For 400 or 404 check the model IDs and native input_audio support. For network timeouts, verify access to api.gapgpt.ir from the chosen cluster. Failed calls remain visible with no preference write. If VPN constraints prevent the hosted Gemini run, document the actual failure and run Gemini locally as permitted in HW3.

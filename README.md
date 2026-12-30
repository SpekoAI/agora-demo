# Speko × Agora voice assistant

Talk to a voice assistant from your browser. Agora Conversational AI Engine runs
the call, and one Speko API key powers speech recognition, the language model,
and speech synthesis.

The [Python app](app.py) uses [Agora Agents 2.21.0](https://github.com/AgoraIO/agora-agents-python/releases/tag/v2.21.0).
The [browser client](static/call.js) uses Agora Web RTC 4.25.0. No frontend build
or separate TEN installation is required.

## Run locally

You'll need Python 3.11 or newer, a browser with microphone access, an
[Agora project](https://console.agora.io/) with an App Certificate and
Conversational AI Engine enabled, and a [Speko](https://speko.com/) API key.
Live calls can incur charges on both accounts.

```sh
git clone https://github.com/SpekoAI/agora-demo.git
cd agora-demo
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Fill in the three values in `.env`. Keep this file private.

| Variable | Value |
| --- | --- |
| `AGORA_APP_ID` | App ID from your Agora project |
| `AGORA_APP_CERTIFICATE` | App Certificate from the same project |
| `SPEKO_API_KEY` | Speko API key with access to STT, LLM, and TTS |

```sh
python app.py
```

Open [127.0.0.1:5050](http://127.0.0.1:5050), select **Start call**, and allow
microphone access. Wait for the greeting, then ask a question. Try interrupting
the assistant or muting and unmuting your microphone. Select **End call** when
you're done.

## How the call works

1. The server creates a random channel and issues a ten-minute RTC token for
   the browser. The App Certificate and Speko API key stay on the server.
2. The browser joins and publishes its microphone before requesting the agent,
   so it's ready to hear the greeting.
3. The server starts an agent subscribed to that browser's UID. In
   [`build_agent`](app.py), `SpekoSTT` transcribes speech, `SpekoLLM` uses
   automatic model selection, and `SpekoTTS` returns 16 kHz audio.
4. Ending the call stops the agent and releases the microphone. If the browser
   disconnects unexpectedly, the agent has a 30-second channel idle timeout.

The sample uses the US region and English. Edit `app.py` to change the region,
greeting, or system prompt. To continue after the RTC token nears expiry, start
a new call.

**Keep this demo on localhost.** It has no user authentication or usage limits.
Anyone with access to a publicly exposed server could spend your credits.
To share the demo, have each person clone it and configure their own credentials.

## Troubleshooting

- **No greeting** — Check microphone permissions and select **Enable audio playback**
  if your browser blocks autoplay. Confirm your network can reach Agora and jsDelivr.
- **Agent won't start** — Check the project's Conversational AI Engine access,
  the App ID and certificate pairing, and your Speko key. Restart the server
  after changing `.env`.
- **No reply after the greeting** — Check the selected microphone, mute state,
  and available Speko credits.

## Test without credentials

```sh
python -m unittest -v
```

The tests use the installed SDK to build the session configuration and generate
RTC tokens with fake credentials. They mock the Agora start and stop API calls.

"""A loopback-only voice demo with a browser participant and an Agora agent."""

import os
import secrets

from agora_agent import (
    Agent, Agora, Area, SpekoLLM, SpekoSTT, SpekoTTS,
    expires_in_minutes, generate_rtc_token,
)
from dotenv import load_dotenv
from flask import Flask, abort, request
from itsdangerous import BadData, URLSafeTimedSerializer

USER_UID = 100
AGENT_UID = 200
TOKEN_TTL = expires_in_minutes(10)


def build_agent(client, api_key):
    return (
        Agent(client=client, turn_detection={"language": "en-US"})
        .with_stt(SpekoSTT(api_key=api_key))
        .with_llm(SpekoLLM(
            api_key=api_key,
            system_messages=[{
                "role": "system",
                "content": (
                    "You are a friendly voice assistant powered by Speko, on a live "
                    "voice call. You hear the caller and they hear you, so never say "
                    "you are text-based. Keep answers short and conversational, "
                    "in plain sentences without lists or markdown."
                ),
            }],
            greeting_message="Hi! I'm a voice assistant powered by Speko. How can I help?",
            max_tokens=512,
        ))
        .with_tts(SpekoTTS(api_key=api_key, sample_rate=16000))
    )


def create_app(app_id, certificate, api_key):
    app = Flask(__name__)
    app.config.update(TRUSTED_HOSTS=["127.0.0.1", "localhost"], MAX_CONTENT_LENGTH=4096)
    client = Agora(area=Area.US, app_id=app_id, app_certificate=certificate)
    agent = build_agent(client, api_key)
    tickets = URLSafeTimedSerializer(secrets.token_bytes(32))

    @app.before_request
    def local_requests_only():
        if request.method == "POST":
            if request.headers.get("Origin") != request.host_url.rstrip("/"):
                abort(403)
            if not request.is_json:
                abort(415)

    @app.after_request
    def no_cache(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    def read_ticket(kind, max_age):
        body = request.get_json()
        if not isinstance(body, dict) or not isinstance(body.get("ticket"), str):
            abort(400)
        try:
            return tickets.loads(body["ticket"], salt=kind, max_age=max_age)
        except BadData:
            abort(400)

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    @app.post("/join")
    def join():
        channel = "speko-" + secrets.token_hex(12)
        token = generate_rtc_token(
            app_id, certificate, channel, USER_UID, expiry_seconds=TOKEN_TTL
        )
        return {
            "appId": app_id, "channel": channel, "uid": USER_UID,
            "token": token, "ticket": tickets.dumps(channel, salt="start"),
        }

    @app.post("/start")
    def start():
        # Wait for the browser to publish audio so it hears the greeting.
        channel = read_ticket("start", 90)
        session = agent.create_session(
            channel=channel, name=channel, agent_uid=str(AGENT_UID),
            remote_uids=[str(USER_UID)], idle_timeout=30,
            expires_in=TOKEN_TTL, debug=False,
        )
        try:
            agent_id = session.start()
            if not agent_id:
                raise RuntimeError("Missing agent ID")
        except Exception:
            # Provider error bodies may contain request credentials.
            return {"error": "Agora could not start the agent. Check project access and keys."}, 502
        return {"ticket": tickets.dumps(agent_id, salt="stop")}

    @app.post("/stop")
    def stop():
        agent_id = read_ticket("stop", TOKEN_TTL + 60)
        try:
            client.stop_agent(agent_id)
        except Exception:
            return {"error": "Could not confirm that Agora stopped the agent."}, 502
        return "", 204

    return app


if __name__ == "__main__":
    load_dotenv(".env")
    names = ("AGORA_APP_ID", "AGORA_APP_CERTIFICATE", "SPEKO_API_KEY")
    values = [os.getenv(name, "").strip() for name in names]
    missing = [name for name, value in zip(names, values) if not value]
    if missing:
        raise SystemExit("Missing settings in .env or environment: " + ", ".join(missing))
    create_app(*values).run(host="127.0.0.1", port=5050)

const call = document.querySelector("#call");
const mute = document.querySelector("#mute");
const play = document.querySelector("#play");
const statusLine = document.querySelector("#status");
const wave = document.querySelector("#wave");
const bars = Array.from({ length: 29 }, () => wave.appendChild(document.createElement("i")));
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
let current;

function draw(level = 0) {
  bars.forEach((bar, i) => {
    const envelope = Math.sin(Math.PI * i / (bars.length - 1));
    const shape = 0.55 + 0.45 * Math.cos(i * 1.37);
    bar.style.height = (7 + envelope * shape * (64 + 70 * level)) + "px";
  });
}
draw();

async function post(path, body = {}) {
  const response = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body), keepalive: path === "/stop",
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(data.error || "The local server could not complete the request.");
  }
  if (response.status !== 204) return response.json();
}

async function end(message = "Call ended.") {
  const session = current;
  if (!session) return;
  current = null;
  call.disabled = true;
  mute.hidden = play.hidden = true;
  clearInterval(session.meter);
  session.mic?.close();
  session.client.removeAllListeners();
  const stop = session.stop ? post("/stop", session.stop) : Promise.resolve();
  const [result] = await Promise.allSettled([stop, session.client.leave()]);
  statusLine.textContent = result.status === "rejected" ? result.reason.message : message;
  draw();
  call.classList.remove("active");
  call.textContent = "Start call";
  call.disabled = false;
}

async function start() {
  if (!window.AgoraRTC) {
    statusLine.textContent = "Unable to load the Agora Web SDK. Check your connection and reload.";
    return;
  }
  call.disabled = true;
  statusLine.textContent = "Waiting for your microphone…";
  const client = AgoraRTC.createClient({ mode: "rtc", codec: "vp8" });
  const session = current = { client };
  AgoraRTC.onAutoplayFailed = () => { if (current === session) play.hidden = false; };
  client.on("user-published", async (user, type) => {
    if (type !== "audio") return;
    try {
      await client.subscribe(user, type);
      if (current !== session) return;
      session.audio = user.audioTrack;
      session.audio.play();
      statusLine.textContent = "Connected. Say hello!";
    } catch {
      if (current === session) end("Could not play the agent's audio.");
    }
  });
  client.on("user-left", () => end("The agent left the call."));
  client.on("token-privilege-will-expire", () => end("Time limit reached. Start a new call."));
  client.on("connection-state-change", state => {
    if (state === "DISCONNECTED") end("Connection lost. Try again.");
  });
  try {
    session.mic = await AgoraRTC.createMicrophoneAudioTrack();
    statusLine.textContent = "Joining Agora…";
    const room = await post("/join");
    await client.join(room.appId, room.channel, room.token, room.uid);
    await client.publish(session.mic);
    if (current !== session) return;
    statusLine.textContent = "Waiting for the assistant…";
    session.stop = await post("/start", { ticket: room.ticket });
    if (current !== session) {
      await post("/stop", session.stop);
      return;
    }
    session.meter = setInterval(() => {
      if (reduceMotion.matches) return;
      const volume = Math.max(session.mic.getVolumeLevel(), session.audio?.getVolumeLevel() || 0);
      draw(Math.min(volume * 3, 1));
    }, 100);
    mute.hidden = false;
    mute.textContent = "Mute";
    call.classList.add("active");
    call.textContent = "End call";
    call.disabled = false;
  } catch (error) {
    if (current !== session) return;
    const reason = !session.mic ? "Check microphone access and try again."
      : error.code ? "Could not connect to Agora. Check your network and project settings."
      : error.message;
    await end(reason);
  }
}

call.onclick = () => current ? end() : start();
play.onclick = () => {
  play.hidden = true;
  current?.audio?.play();
};
mute.onclick = async () => {
  const mic = current?.mic;
  if (!mic) return;
  mute.disabled = true;
  try {
    await mic.setMuted(!mic.muted);
    mute.textContent = mic.muted ? "Unmute" : "Mute";
  } catch {
    statusLine.textContent = "Could not change microphone state.";
  } finally {
    mute.disabled = false;
  }
};
window.addEventListener("pagehide", () => end());

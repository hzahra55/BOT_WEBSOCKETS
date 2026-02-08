import {
  RTVIClient,
  RTVIClientOptions,
  RTVIEvent,
} from "@pipecat-ai/client-js";
import { WebSocketTransport } from "@pipecat-ai/websocket-transport";

interface AgentInfo {
  name: string;
  personality: string;
}

interface AgentsResponse {
  agents: Record<string, AgentInfo>;
  total_agents: number;
}

class WebsocketClientApp {
  private rtvi: RTVIClient | null = null;
  private connected = false;

  private toggleBtn = document.getElementById("toggle-btn") as HTMLButtonElement;
  private statusSpan = document.getElementById("connection-status")!;
  private debugLog = document.getElementById("debug-log")!;
  private chatMessages = document.getElementById("chat-messages")!;
  private agentSelect = document.getElementById("agent-select") as HTMLSelectElement;
  private botAudio = document.getElementById("bot-audio") as HTMLAudioElement;

  private agents: Record<string, AgentInfo> = {};

  constructor() {
    this.bindUI();
    this.loadAgents(); // auto-load agents
  }

  private bindUI() {
    this.toggleBtn.onclick = () => this.toggle();
    this.agentSelect.onchange = () => {
      this.toggleBtn.disabled = this.agentSelect.value === "";
    };
  }

  private log(msg: string) {
    const div = document.createElement("div");
    div.textContent = `[${new Date().toISOString()}] ${msg}`;
    this.debugLog.appendChild(div);
    this.debugLog.scrollTop = this.debugLog.scrollHeight;
  }

  private updateStatus(status: string) {
    this.statusSpan.textContent = status;
    this.log(`Status: ${status}`);
  }

  private async loadAgents() {
    const res = await fetch("http://localhost:7860/agents");
    const data: AgentsResponse = await res.json();
    this.agents = data.agents;

    this.agentSelect.innerHTML = `<option value="">Select an agent...</option>`;
    Object.entries(this.agents).forEach(([id, a]) => {
      const opt = document.createElement("option");
      opt.value = id;
      opt.textContent = `${a.name} (${a.personality})`;
      this.agentSelect.appendChild(opt);
    });
  }

  private async toggle() {
    this.connected ? await this.disconnect() : await this.connect();
  }

  private async connect() {
    const agentId = this.agentSelect.value;

    const transport = new WebSocketTransport();

    const config: RTVIClientOptions = {
      transport,
      params: {
        baseUrl: "http://localhost:7860",
        endpoints: { connect: `/connect/${agentId}` },
      },
      enableMic: true,
      enableCam: false,
      callbacks: {
        onConnected: () => {
          this.connected = true;
          this.toggleBtn.textContent = "Disconnect";
          this.updateStatus("Connected");
        },
        onDisconnected: () => {
          this.connected = false;
          this.toggleBtn.textContent = "Connect";
          this.updateStatus("Disconnected");
        },
        onBotReady: () => {
          this.log("Bot ready");
          this.attachAudioTracks();
        },
        onUserTranscript: (d) => d.final && this.addChat(d.text, true),
        onBotTranscript: (d) => this.addChat(d.text, false),
      },
    };

    this.rtvi = new RTVIClient(config);
    await this.rtvi.initDevices();
    await this.rtvi.connect();
  }

  private async disconnect() {
    if (this.rtvi) {
      await this.rtvi.disconnect();
      this.rtvi = null;
    }
  }

  private attachAudioTracks() {
    if (!this.rtvi) return;
    this.rtvi.on(RTVIEvent.TrackStarted, (track, participant) => {
      if (!participant?.local && track.kind === "audio") {
        this.botAudio.srcObject = new MediaStream([track]);
      }
    });
  }

  private addChat(text: string, user: boolean) {
    const div = document.createElement("div");
    div.className = `message ${user ? "user" : "bot"}`;
    div.textContent = text;
    this.chatMessages.appendChild(div);
    this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  new WebsocketClientApp();
});

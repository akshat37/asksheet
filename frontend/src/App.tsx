import { useState } from "react";
import { generate } from "./api/ndjson";
import { ConversationTurn, type Turn } from "./components/ConversationTurn";
import { HistoryPanel } from "./components/HistoryPanel";
import { PromptBar } from "./components/PromptBar";
import { RecommendedCharts } from "./components/RecommendedCharts";
import { RelationshipsView } from "./components/RelationshipsView";
import { SettingsTab } from "./components/SettingsTab";
import { SheetProfile } from "./components/SheetProfile";
import { Uploader } from "./components/Uploader";
import { useLlmSettings } from "./hooks/useLlmSettings";
import type { ChartRecommendation, UploadResponse } from "./types";

let turnCounter = 0;
const nextTurnId = () => `turn-${++turnCounter}`;

export default function App() {
  const [session, setSession] = useState<UploadResponse | null>(null);
  const [activeSheet, setActiveSheet] = useState<string>("");
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const { settings: llmSettings, update: updateLlmSettings } = useLlmSettings();

  function onUploaded(res: UploadResponse) {
    setSession(res);
    setActiveSheet(res.profile.active_sheet);
    setPrompt("");
    setTurns([]);
    setHistoryOpen(false);
  }

  function onPickRecommendation(recommendation: ChartRecommendation) {
    setPrompt(recommendation.prompt);
    if (recommendation.sheet) setActiveSheet(recommendation.sheet);
  }

  function updateTurn(id: string, patch: Partial<Turn> | ((t: Turn) => Partial<Turn>)) {
    setTurns((prev) =>
      prev.map((t) => (t.id === id ? { ...t, ...(typeof patch === "function" ? patch(t) : patch) } : t))
    );
  }

  async function onSubmit(promptText: string) {
    if (!session) return;
    const id = nextTurnId();
    setTurns((prev) => [
      ...prev,
      {
        id,
        prompt: promptText,
        busy: true,
        logs: [],
        code: null,
        result: null,
        answer: null,
        insight: null,
        error: null,
      },
    ]);
    setPrompt("");
    setBusy(true);
    try {
      await generate(session.session_id, promptText, activeSheet, llmSettings, (ev) => {
        switch (ev.type) {
          case "log":
            updateTurn(id, (t) => ({ logs: [...t.logs, ev.message] }));
            break;
          case "code":
            updateTurn(id, { code: ev.code });
            break;
          case "result":
            updateTurn(id, { result: ev });
            break;
          case "answer":
            updateTurn(id, { answer: ev.text });
            break;
          case "insight":
            updateTurn(id, { insight: ev.text });
            break;
          case "error":
            updateTurn(id, { error: ev.message });
            break;
          case "done":
            break;
        }
      });
    } catch (e) {
      updateTurn(id, { error: e instanceof Error ? e.message : String(e) });
    } finally {
      updateTurn(id, { busy: false });
      setBusy(false);
    }
  }

  return (
    <div className="app">
      <header>
        <div className="header-row">
          <div>
            <h1>AskSheet</h1>
            <p>Upload a workbook and describe the chart you want — or just ask a question about it.</p>
          </div>
          <div className="header-actions">
            {session && (
              <button
                onClick={() => {
                  setHistoryOpen((v) => !v);
                  setSettingsOpen(false);
                }}
              >
                {historyOpen ? "Hide history" : "History"}
              </button>
            )}
            <button
              onClick={() => {
                setSettingsOpen((v) => !v);
                setHistoryOpen(false);
              }}
            >
              {settingsOpen ? "Hide settings" : "Settings"}
            </button>
          </div>
        </div>
      </header>

      {settingsOpen && (
        <SettingsTab
          settings={llmSettings}
          onChange={updateLlmSettings}
          onClose={() => setSettingsOpen(false)}
        />
      )}

      {historyOpen && session && (
        <HistoryPanel sessionId={session.session_id} onClose={() => setHistoryOpen(false)} />
      )}

      <Uploader onUploaded={onUploaded} />

      {session && (
        <>
          <SheetProfile
            profile={session.profile}
            activeSheet={activeSheet}
            onSelectSheet={setActiveSheet}
          />
          <RelationshipsView relationships={session.profile.relationships} />
          <RecommendedCharts
            recommendations={session.profile.recommended_charts}
            onPick={onPickRecommendation}
          />

          {turns.length > 0 && (
            <div className="conversation">
              {turns.map((t) => (
                <ConversationTurn key={t.id} turn={t} />
              ))}
            </div>
          )}

          <div className="prompt-dock">
            <PromptBar value={prompt} onChange={setPrompt} onSubmit={onSubmit} busy={busy} />
          </div>
        </>
      )}
    </div>
  );
}
